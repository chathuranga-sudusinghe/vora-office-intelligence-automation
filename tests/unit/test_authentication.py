from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest

from vora_oiap.domain.authorization import (
    AccessContext,
    FirstLoginAction,
    can_perform_first_login_action,
    evaluate_permission,
)
from vora_oiap.domain.identity import (
    AccountStatus,
    CsrfTokenHash,
    LocalCredentialRecord,
    PermissionKey,
    Principal,
    RoleKey,
    SessionRecord,
    SessionTokenHash,
    UserIdentity,
)
from vora_oiap.services.authentication import (
    GENERIC_AUTHENTICATION_FAILURE_MESSAGE,
    AuthenticatedSession,
    AuthenticationFailure,
    AuthenticationPolicy,
    AuthenticationService,
    InvalidSessionError,
)
from vora_oiap.services.passwords import PasswordVerification
from vora_oiap.services.tokens import (
    IssuedOpaqueTokens,
    hash_csrf_token,
    hash_session_token,
)

NOW = datetime(2026, 8, 29, 10, 0, tzinfo=UTC)
TENANT_ID = UUID("00000000-0000-0000-0000-000000000101")
USER_ID = UUID("00000000-0000-0000-0000-000000000102")
EMAIL = "user@example.test"


class FakePasswordHasher:
    def __init__(self) -> None:
        self.verify_calls: list[tuple[str, str]] = []
        self.rehash_hashes: set[str] = set()

    def hash_password(self, plaintext_password: str) -> str:
        return f"encoded::{plaintext_password}"

    def verify_password(
        self,
        *,
        password_hash: str,
        plaintext_password: str,
    ) -> PasswordVerification:
        self.verify_calls.append((password_hash, plaintext_password))
        return PasswordVerification(
            is_valid=password_hash == self.hash_password(plaintext_password),
            needs_rehash=password_hash in self.rehash_hashes,
        )


class FakeTokenIssuer:
    def __init__(self) -> None:
        self.issue_count = 0

    def issue_tokens(self) -> IssuedOpaqueTokens:
        self.issue_count += 1
        session_token = f"raw-session-token-{self.issue_count}"
        csrf_token = f"raw-csrf-token-{self.issue_count}"
        return IssuedOpaqueTokens(
            session_token=session_token,
            csrf_token=csrf_token,
            session_token_hash=hash_session_token(session_token),
            csrf_token_hash=hash_csrf_token(csrf_token),
        )


class FakeIdentityRepository:
    def __init__(
        self,
        *,
        status: AccountStatus = AccountStatus.ACTIVE,
        has_credential: bool = True,
        must_change_password: bool = False,
        failed_login_count: int = 0,
        locked_until: datetime | None = None,
        roles: frozenset[RoleKey] = frozenset({RoleKey.EMPLOYEE}),
        permissions: frozenset[PermissionKey] = frozenset(
            {PermissionKey.PROFILE_READ_OWN, PermissionKey.HR_CHAT_USE}
        ),
    ) -> None:
        self.user = UserIdentity(
            user_id=USER_ID,
            tenant_id=TENANT_ID,
            tenant_key="tenant-synthetic",
            department_id=None,
            normalized_email=EMAIL,
            display_name="Synthetic User",
            status=status,
            authorization_version=1,
        )
        self.credential = (
            LocalCredentialRecord(
                credential_id=uuid4(),
                tenant_id=TENANT_ID,
                user_id=USER_ID,
                password_hash="encoded::correct-password",
                must_change_password=must_change_password,
                password_changed_at=None if must_change_password else NOW - timedelta(days=1),
                failed_login_count=failed_login_count,
                locked_until=locked_until,
                created_at=NOW - timedelta(days=2),
                updated_at=NOW - timedelta(days=1),
            )
            if has_credential
            else None
        )
        self.roles = roles
        self.permissions = permissions
        self.failed_login_requests: list[tuple[int, datetime]] = []
        self.clear_failure_calls = 0
        self.locked_credential_reads = 0
        self.persisted_hashes: list[str] = []

    def get_user_by_normalized_email(
        self,
        *,
        tenant_id: UUID,
        normalized_email: str,
    ) -> UserIdentity | None:
        if tenant_id == TENANT_ID and normalized_email == EMAIL:
            return self.user
        return None

    def get_local_credential(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        for_update: bool = False,
    ) -> LocalCredentialRecord | None:
        if for_update:
            self.locked_credential_reads += 1
        if tenant_id == TENANT_ID and user_id == USER_ID:
            return self.credential
        return None

    def get_user_with_roles_permissions(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
    ) -> Principal | None:
        if tenant_id != TENANT_ID or user_id != USER_ID:
            return None
        return Principal(
            identity=self.user,
            role_keys=self.roles,
            permission_keys=self.permissions,
            must_change_password=(
                False if self.credential is None else self.credential.must_change_password
            ),
        )

    def record_failed_login(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        attempted_at: datetime,
        lockout_threshold: int,
        lockout_until: datetime,
    ) -> LocalCredentialRecord:
        assert tenant_id == TENANT_ID
        assert user_id == USER_ID
        assert self.credential is not None
        self.failed_login_requests.append((lockout_threshold, lockout_until))
        resulting_count = self.credential.failed_login_count + 1
        resulting_lock = self.credential.locked_until
        if resulting_lock is not None and resulting_lock <= attempted_at:
            resulting_count, resulting_lock = 1, None
        if resulting_count >= lockout_threshold:
            resulting_lock = max(
                lockout_until,
                resulting_lock or lockout_until,
            )
        self.credential = replace(
            self.credential,
            failed_login_count=resulting_count,
            locked_until=resulting_lock,
            updated_at=NOW,
        )
        return self.credential

    def clear_failed_login_state(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
    ) -> LocalCredentialRecord:
        assert tenant_id == TENANT_ID
        assert user_id == USER_ID
        assert self.credential is not None
        self.clear_failure_calls += 1
        self.credential = replace(
            self.credential,
            failed_login_count=0,
            locked_until=None,
            updated_at=NOW,
        )
        return self.credential

    def create_or_update_local_credential(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        password_hash: str,
        must_change_password: bool,
        password_changed_at: datetime | None,
    ) -> LocalCredentialRecord:
        assert tenant_id == TENANT_ID
        assert user_id == USER_ID
        assert self.credential is not None
        self.persisted_hashes.append(password_hash)
        self.credential = replace(
            self.credential,
            password_hash=password_hash,
            must_change_password=must_change_password,
            password_changed_at=password_changed_at,
            updated_at=NOW,
        )
        return self.credential

    def increment_authorization_version(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
    ) -> UserIdentity:
        assert tenant_id == TENANT_ID
        assert user_id == USER_ID
        self.user = replace(
            self.user,
            authorization_version=self.user.authorization_version + 1,
        )
        return self.user


class FakeSessionRepository:
    def __init__(self) -> None:
        self.sessions: dict[bytes, SessionRecord] = {}
        self.created_hash_arguments: list[tuple[SessionTokenHash, CsrfTokenHash]] = []
        self.rotated_hash_arguments: list[CsrfTokenHash] = []
        self.last_seen_updates = 0
        self.revoke_all_calls = 0
        self.locked_session_reads = 0

    def create_session(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        token_hash: SessionTokenHash,
        csrf_token_hash: CsrfTokenHash,
        authorization_version: int,
        expires_at: datetime,
    ) -> SessionRecord:
        self.created_hash_arguments.append((token_hash, csrf_token_hash))
        session = SessionRecord(
            session_id=uuid4(),
            tenant_id=tenant_id,
            user_id=user_id,
            token_hash=token_hash,
            csrf_token_hash=csrf_token_hash,
            authorization_version=authorization_version,
            created_at=NOW,
            expires_at=expires_at,
            last_seen_at=NOW,
        )
        self.sessions[token_hash.digest] = session
        return session

    def get_session_by_token_hash(
        self,
        *,
        token_hash: SessionTokenHash,
        for_update: bool = False,
    ) -> SessionRecord | None:
        if for_update:
            self.locked_session_reads += 1
        return self.sessions.get(token_hash.digest)

    def rotate_csrf_token(
        self,
        *,
        tenant_id: UUID,
        session_id: UUID,
        csrf_token_hash: CsrfTokenHash,
        rotated_at: datetime,
    ) -> SessionRecord | None:
        session = self._find(tenant_id=tenant_id, session_id=session_id)
        if not session.is_active(rotated_at):
            return None
        updated = replace(session, csrf_token_hash=csrf_token_hash)
        self.sessions[updated.token_hash.digest] = updated
        self.rotated_hash_arguments.append(csrf_token_hash)
        return updated

    def update_last_seen(
        self,
        *,
        tenant_id: UUID,
        session_id: UUID,
        last_seen_at: datetime,
    ) -> SessionRecord | None:
        session = self._find(tenant_id=tenant_id, session_id=session_id)
        if not session.is_active(last_seen_at):
            return None
        updated = replace(session, last_seen_at=last_seen_at)
        self.sessions[updated.token_hash.digest] = updated
        self.last_seen_updates += 1
        return updated

    def revoke_session(
        self,
        *,
        tenant_id: UUID,
        session_id: UUID,
        revoked_at: datetime,
        reason: str | None,
    ) -> SessionRecord:
        session = self._find(tenant_id=tenant_id, session_id=session_id)
        if session.revoked_at is None:
            session = replace(
                session,
                revoked_at=revoked_at,
                revocation_reason=reason,
            )
            self.sessions[session.token_hash.digest] = session
        return session

    def revoke_all_user_sessions(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        revoked_at: datetime,
        reason: str | None,
    ) -> int:
        count = 0
        for digest, session in tuple(self.sessions.items()):
            if (
                session.tenant_id == tenant_id
                and session.user_id == user_id
                and session.revoked_at is None
            ):
                self.sessions[digest] = replace(
                    session,
                    revoked_at=revoked_at,
                    revocation_reason=reason,
                )
                count += 1
        self.revoke_all_calls += 1
        return count

    def _find(self, *, tenant_id: UUID, session_id: UUID) -> SessionRecord:
        for session in self.sessions.values():
            if session.tenant_id == tenant_id and session.session_id == session_id:
                return session
        raise AssertionError("test session not found")


def _policy(*, last_seen_minutes: int | None = 5) -> AuthenticationPolicy:
    return AuthenticationPolicy(
        session_absolute_ttl=timedelta(hours=8),
        last_seen_update_interval=(
            None if last_seen_minutes is None else timedelta(minutes=last_seen_minutes)
        ),
        failed_login_threshold=3,
        lockout_duration=timedelta(minutes=10),
    )


def _service(
    identities: FakeIdentityRepository,
    sessions: FakeSessionRepository,
    *,
    hasher: FakePasswordHasher | None = None,
    policy: AuthenticationPolicy | None = None,
) -> tuple[AuthenticationService, FakePasswordHasher, FakeTokenIssuer]:
    selected_hasher = hasher or FakePasswordHasher()
    issuer = FakeTokenIssuer()
    service = AuthenticationService(
        identities=identities,  # type: ignore[arg-type]
        sessions=sessions,  # type: ignore[arg-type]
        password_hasher=selected_hasher,
        token_issuer=issuer,
        policy=policy or _policy(),
    )
    return service, selected_hasher, issuer


def _login(
    service: AuthenticationService,
    *,
    password: str = "correct-password",
) -> AuthenticationFailure | AuthenticatedSession:
    return service.authenticate(
        tenant_id=TENANT_ID,
        normalized_email=EMAIL,
        plaintext_password=password,
        now=NOW,
    )


def test_valid_login_clears_failures_and_persists_only_token_hashes() -> None:
    identities = FakeIdentityRepository(failed_login_count=2)
    sessions = FakeSessionRepository()
    service, _, _ = _service(identities, sessions)

    result = _login(service)

    assert isinstance(result, AuthenticatedSession)
    assert result.session.authorization_version == 1
    assert result.session.expires_at == NOW + timedelta(hours=8)
    assert identities.clear_failure_calls == 1
    assert identities.credential is not None
    assert identities.credential.failed_login_count == 0
    token_hash, csrf_hash = sessions.created_hash_arguments[0]
    assert isinstance(token_hash, SessionTokenHash)
    assert isinstance(csrf_hash, CsrfTokenHash)
    assert token_hash == hash_session_token(result.session_token)
    assert csrf_hash == hash_csrf_token(result.csrf_token)
    assert result.session_token.encode() not in sessions.sessions
    assert result.csrf_token.encode() not in sessions.sessions


def test_wrong_password_increments_failures_with_generic_result() -> None:
    identities = FakeIdentityRepository()
    sessions = FakeSessionRepository()
    service, _, issuer = _service(identities, sessions)

    result = _login(service, password="wrong-password")

    assert result == AuthenticationFailure(GENERIC_AUTHENTICATION_FAILURE_MESSAGE)
    assert identities.credential is not None
    assert identities.credential.failed_login_count == 1
    assert identities.failed_login_requests == [(3, NOW + timedelta(minutes=10))]
    assert identities.credential.locked_until is None
    assert issuer.issue_count == 0


def test_failed_login_at_threshold_applies_service_calculated_lock() -> None:
    identities = FakeIdentityRepository(failed_login_count=2)
    service, _, _ = _service(identities, FakeSessionRepository())

    assert isinstance(_login(service, password="wrong-password"), AuthenticationFailure)
    assert identities.failed_login_requests == [(3, NOW + timedelta(minutes=10))]
    assert identities.credential is not None
    assert identities.credential.failed_login_count == 3
    assert identities.credential.locked_until == NOW + timedelta(minutes=10)


@pytest.mark.parametrize(
    "status",
    [AccountStatus.PENDING, AccountStatus.REJECTED, AccountStatus.DISABLED],
)
def test_inactive_accounts_return_the_same_generic_login_failure(
    status: AccountStatus,
) -> None:
    identities = FakeIdentityRepository(status=status)
    service, hasher, _ = _service(identities, FakeSessionRepository())

    result = _login(service)

    assert result == AuthenticationFailure()
    assert hasher.verify_calls[-1][0] != identities.credential.password_hash  # type: ignore[union-attr]


def test_unknown_email_missing_credential_and_locked_user_are_generic() -> None:
    unknown = FakeIdentityRepository()
    unknown_service, _, _ = _service(unknown, FakeSessionRepository())
    unknown_result = unknown_service.authenticate(
        tenant_id=TENANT_ID,
        normalized_email="unknown@example.test",
        plaintext_password="any-password",
        now=NOW,
    )
    missing = FakeIdentityRepository(has_credential=False)
    missing_service, _, _ = _service(missing, FakeSessionRepository())
    locked = FakeIdentityRepository(locked_until=NOW + timedelta(minutes=5))
    locked_service, _, _ = _service(locked, FakeSessionRepository())

    assert unknown_result == AuthenticationFailure()
    assert _login(missing_service) == AuthenticationFailure()
    assert _login(locked_service) == AuthenticationFailure()
    assert missing.failed_login_requests == []
    assert locked.failed_login_requests == []


def test_attempt_while_locked_preserves_count_and_existing_lock() -> None:
    existing_lock = NOW + timedelta(minutes=5)
    identities = FakeIdentityRepository(
        failed_login_count=3,
        locked_until=existing_lock,
    )
    service, _, _ = _service(identities, FakeSessionRepository())

    assert _login(service, password="wrong-password") == AuthenticationFailure()
    assert identities.credential is not None
    assert identities.credential.failed_login_count == 3
    assert identities.credential.locked_until == existing_lock
    assert identities.failed_login_requests == []


def test_failed_attempt_after_lock_expiry_restarts_the_count() -> None:
    identities = FakeIdentityRepository(
        failed_login_count=3,
        locked_until=NOW - timedelta(seconds=1),
    )
    service, _, _ = _service(identities, FakeSessionRepository())

    assert _login(service, password="wrong-password") == AuthenticationFailure()
    assert identities.credential is not None
    assert identities.credential.failed_login_count == 1
    assert identities.credential.locked_until is None
    assert identities.failed_login_requests == [(3, NOW + timedelta(minutes=10))]


def test_successful_login_rehashes_an_outdated_password_hash() -> None:
    identities = FakeIdentityRepository()
    sessions = FakeSessionRepository()
    hasher = FakePasswordHasher()
    hasher.rehash_hashes.add("encoded::correct-password")
    service, _, _ = _service(identities, sessions, hasher=hasher)

    assert isinstance(_login(service), AuthenticatedSession)
    assert identities.persisted_hashes == ["encoded::correct-password"]


@pytest.mark.parametrize("changed_step", ["verify_password", "clear_failed_login_state"])
@pytest.mark.parametrize(
    "account_change",
    [{"status": AccountStatus.DISABLED}, {"authorization_version": 2}],
    ids=["disabled", "version_changed"],
)
def test_account_change_during_login_raises_without_creating_a_session(
    monkeypatch: pytest.MonkeyPatch,
    changed_step: str,
    account_change: dict[str, Any],
) -> None:
    identities = FakeIdentityRepository()
    sessions = FakeSessionRepository()
    service, hasher, issuer = _service(identities, sessions)
    target = hasher if changed_step == "verify_password" else identities
    original = getattr(target, changed_step)

    def change_account_then_continue(**kwargs: Any) -> Any:
        identities.user = replace(identities.user, **account_change)
        return original(**kwargs)

    monkeypatch.setattr(target, changed_step, change_account_then_continue)

    with pytest.raises(InvalidSessionError):
        _login(service)
    assert sessions.sessions == {}
    assert issuer.issue_count == 0


@pytest.mark.parametrize("operation", ["login", "change_password"])
@pytest.mark.parametrize(
    "credential_change",
    [
        {"password_hash": "encoded::other-password"},
        {"locked_until": NOW + timedelta(minutes=10)},
    ],
    ids=["password_changed", "locked"],
)
def test_credential_change_during_verification_raises_without_writes(
    monkeypatch: pytest.MonkeyPatch,
    operation: str,
    credential_change: dict[str, Any],
) -> None:
    identities = FakeIdentityRepository()
    sessions = FakeSessionRepository()
    hasher = FakePasswordHasher()
    service, _, issuer = _service(identities, sessions, hasher=hasher)
    login = _login(service)
    assert isinstance(login, AuthenticatedSession)
    hasher.rehash_hashes.add("encoded::correct-password")
    sessions_before = dict(sessions.sessions)
    clear_calls_before = identities.clear_failure_calls
    locked_reads_before = identities.locked_credential_reads
    verify = hasher.verify_password

    def verify_then_change_credential(**kwargs: Any) -> PasswordVerification:
        result = verify(**kwargs)
        assert identities.credential is not None
        identities.credential = replace(identities.credential, **credential_change)
        return result

    monkeypatch.setattr(hasher, "verify_password", verify_then_change_credential)

    with pytest.raises(InvalidSessionError):
        if operation == "login":
            _login(service)
        else:
            service.change_password(
                raw_session_token=login.session_token,
                current_password="correct-password",
                new_password="new-password",
                now=NOW,
            )
    assert identities.locked_credential_reads == locked_reads_before + 1
    assert identities.persisted_hashes == []
    assert identities.clear_failure_calls == clear_calls_before
    assert sessions.sessions == sessions_before
    assert sessions.revoke_all_calls == 0
    assert issuer.issue_count == 1


def test_logout_during_password_change_raises_without_a_new_session(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sessions = FakeSessionRepository()
    service, hasher, issuer = _service(FakeIdentityRepository(), sessions)
    login = _login(service)
    assert isinstance(login, AuthenticatedSession)
    verify = hasher.verify_password

    def verify_then_log_out(**kwargs: Any) -> PasswordVerification:
        service.logout(raw_session_token=login.session_token, now=NOW)
        return verify(**kwargs)

    monkeypatch.setattr(hasher, "verify_password", verify_then_log_out)

    with pytest.raises(InvalidSessionError):
        service.change_password(
            raw_session_token=login.session_token,
            current_password="correct-password",
            new_password="new-password",
            now=NOW,
        )
    assert sessions.locked_session_reads == 1
    assert sessions.revoke_all_calls == 0
    assert len(sessions.sessions) == 1
    assert issuer.issue_count == 1


def test_session_revoked_before_the_activity_update_is_invalid(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sessions = FakeSessionRepository()
    service, _, _ = _service(FakeIdentityRepository(), sessions)
    login = _login(service)
    assert isinstance(login, AuthenticatedSession)
    update = sessions.update_last_seen
    later = NOW + timedelta(minutes=5)

    def revoke_then_update(**kwargs: Any) -> SessionRecord | None:
        sessions.revoke_all_user_sessions(
            tenant_id=TENANT_ID,
            user_id=USER_ID,
            revoked_at=later,
            reason="test",
        )
        return update(**kwargs)

    monkeypatch.setattr(sessions, "update_last_seen", revoke_then_update)

    with pytest.raises(InvalidSessionError):
        service.resolve_current_principal(raw_session_token=login.session_token, now=later)
    assert sessions.last_seen_updates == 0


def test_principal_resolution_uses_current_roles_permissions_and_throttles_last_seen() -> None:
    identities = FakeIdentityRepository(
        roles=frozenset({RoleKey.SYSTEM_ADMIN}),
        permissions=frozenset({PermissionKey.ROLE_ASSIGN}),
    )
    sessions = FakeSessionRepository()
    service, _, _ = _service(identities, sessions)
    login = _login(service)
    assert isinstance(login, AuthenticatedSession)

    before_threshold = service.resolve_current_principal(
        raw_session_token=login.session_token,
        now=NOW + timedelta(minutes=4),
    )
    after_threshold = service.resolve_current_principal(
        raw_session_token=login.session_token,
        now=NOW + timedelta(minutes=5),
    )

    assert before_threshold.principal.role_keys == frozenset({RoleKey.SYSTEM_ADMIN})
    assert before_threshold.principal.permission_keys == frozenset({PermissionKey.ROLE_ASSIGN})
    assert PermissionKey.HR_CHAT_USE not in before_threshold.principal.permission_keys
    assert sessions.last_seen_updates == 1
    assert after_threshold.session.last_seen_at == NOW + timedelta(minutes=5)


@pytest.mark.parametrize("state", ["missing", "expired", "revoked", "inactive", "stale"])
def test_invalid_session_states_use_one_safe_error(state: str) -> None:
    identities = FakeIdentityRepository()
    sessions = FakeSessionRepository()
    service, _, _ = _service(identities, sessions)
    login = _login(service)
    assert isinstance(login, AuthenticatedSession)
    token_hash = hash_session_token(login.session_token).digest

    if state == "missing":
        sessions.sessions.clear()
    elif state == "expired":
        sessions.sessions[token_hash] = replace(
            login.session,
            created_at=NOW - timedelta(hours=2),
            expires_at=NOW - timedelta(hours=1),
        )
    elif state == "revoked":
        sessions.sessions[token_hash] = replace(
            login.session,
            revoked_at=NOW,
            revocation_reason="test",
        )
    elif state == "inactive":
        identities.user = replace(identities.user, status=AccountStatus.DISABLED)
    else:
        identities.user = replace(identities.user, authorization_version=2)

    with pytest.raises(InvalidSessionError, match="authenticated session is invalid"):
        service.resolve_current_principal(
            raw_session_token=login.session_token,
            now=NOW,
        )


def test_lock_keeps_the_current_session_but_blocks_login_and_password_change() -> None:
    identities = FakeIdentityRepository()
    sessions = FakeSessionRepository()
    service, _, _ = _service(identities, sessions)
    login = _login(service)
    assert isinstance(login, AuthenticatedSession)
    assert identities.credential is not None
    identities.credential = replace(
        identities.credential,
        locked_until=NOW + timedelta(minutes=5),
    )

    resolved = service.resolve_current_principal(
        raw_session_token=login.session_token,
        now=NOW,
    )
    assert resolved.principal.user_id == USER_ID
    assert _login(service) == AuthenticationFailure()
    assert (
        service.change_password(
            raw_session_token=login.session_token,
            current_password="correct-password",
            new_password="new-password",
            now=NOW,
        )
        == AuthenticationFailure()
    )
    assert identities.persisted_hashes == []
    assert sessions.revoke_all_calls == 0


def test_first_login_principal_remains_restricted_to_approved_actions() -> None:
    identities = FakeIdentityRepository(must_change_password=True)
    service, _, _ = _service(identities, FakeSessionRepository())
    result = _login(service)
    assert isinstance(result, AuthenticatedSession)

    context = AccessContext.from_principal(result.principal)
    assert not evaluate_permission(context, PermissionKey.HR_CHAT_USE).allowed
    assert can_perform_first_login_action(
        result.principal,
        FirstLoginAction.READ_CURRENT_SESSION,
    )
    assert can_perform_first_login_action(
        result.principal,
        FirstLoginAction.CHANGE_PASSWORD,
    )
    assert can_perform_first_login_action(result.principal, FirstLoginAction.LOGOUT)


def test_password_change_rotates_authorization_and_session_state() -> None:
    identities = FakeIdentityRepository(
        must_change_password=True,
        failed_login_count=2,
    )
    sessions = FakeSessionRepository()
    service, _, issuer = _service(identities, sessions)
    old_login = _login(service)
    assert isinstance(old_login, AuthenticatedSession)

    changed = service.change_password(
        raw_session_token=old_login.session_token,
        current_password="correct-password",
        new_password="new-password",
        now=NOW + timedelta(minutes=1),
    )

    assert isinstance(changed, AuthenticatedSession)
    assert changed.session_token != old_login.session_token
    assert changed.csrf_token != old_login.csrf_token
    assert changed.session.authorization_version == 2
    assert changed.principal.authorization_version == 2
    assert not changed.principal.must_change_password
    assert identities.credential is not None
    assert identities.credential.password_hash == "encoded::new-password"
    assert not identities.credential.must_change_password
    assert identities.credential.password_changed_at == NOW + timedelta(minutes=1)
    assert identities.credential.failed_login_count == 0
    assert sessions.revoke_all_calls == 1
    assert issuer.issue_count == 2

    with pytest.raises(InvalidSessionError):
        service.resolve_current_principal(
            raw_session_token=old_login.session_token,
            now=NOW + timedelta(minutes=2),
        )
    assert (
        service.resolve_current_principal(
            raw_session_token=changed.session_token,
            now=NOW + timedelta(minutes=2),
        ).principal.authorization_version
        == 2
    )


def test_wrong_current_password_returns_generic_failure_and_increments_counter() -> None:
    identities = FakeIdentityRepository(must_change_password=True)
    sessions = FakeSessionRepository()
    service, _, _ = _service(identities, sessions)
    login = _login(service)
    assert isinstance(login, AuthenticatedSession)

    result = service.change_password(
        raw_session_token=login.session_token,
        current_password="wrong-password",
        new_password="new-password",
        now=NOW + timedelta(minutes=1),
    )

    assert result == AuthenticationFailure()
    assert identities.credential is not None
    assert identities.credential.failed_login_count == 1
    assert identities.persisted_hashes == []
    assert sessions.revoke_all_calls == 0


def test_password_change_raises_when_the_account_is_disabled_during_the_change(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    identities = FakeIdentityRepository()
    service, _, _ = _service(identities, FakeSessionRepository())
    login = _login(service)
    assert isinstance(login, AuthenticatedSession)
    increment = identities.increment_authorization_version

    def disable_then_increment(*, tenant_id: UUID, user_id: UUID) -> UserIdentity:
        identities.user = replace(identities.user, status=AccountStatus.DISABLED)
        return increment(tenant_id=tenant_id, user_id=user_id)

    monkeypatch.setattr(identities, "increment_authorization_version", disable_then_increment)

    with pytest.raises(InvalidSessionError):
        service.change_password(
            raw_session_token=login.session_token,
            current_password="correct-password",
            new_password="new-password",
            now=NOW,
        )


def test_logout_is_idempotent_and_unknown_tokens_are_indistinguishable() -> None:
    identities = FakeIdentityRepository()
    sessions = FakeSessionRepository()
    service, _, _ = _service(identities, sessions)
    login = _login(service)
    assert isinstance(login, AuthenticatedSession)

    assert service.logout(raw_session_token=login.session_token, now=NOW) is None
    assert service.logout(raw_session_token=login.session_token, now=NOW) is None
    assert service.logout(raw_session_token="unknown-token", now=NOW) is None
    stored = sessions.get_session_by_token_hash(token_hash=hash_session_token(login.session_token))
    assert stored is not None
    assert stored.is_revoked


def test_csrf_rotation_passes_only_a_hash_to_the_repository() -> None:
    identities = FakeIdentityRepository()
    sessions = FakeSessionRepository()
    service, _, issuer = _service(identities, sessions)
    login = _login(service)
    assert isinstance(login, AuthenticatedSession)

    rotated = service.rotate_csrf_token(
        raw_session_token=login.session_token,
        now=NOW + timedelta(minutes=1),
    )

    assert issuer.issue_count == 2
    assert rotated.csrf_token == "raw-csrf-token-2"
    assert sessions.rotated_hash_arguments == [hash_csrf_token(rotated.csrf_token)]
    assert rotated.csrf_token.encode() != sessions.rotated_hash_arguments[0].digest
    assert rotated.session.csrf_token_hash == hash_csrf_token(rotated.csrf_token)
