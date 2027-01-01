"""Framework-independent authentication and opaque-session orchestration."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from vora_oiap.core.config import Settings
from vora_oiap.domain.identity import (
    AccountStatus,
    LocalCredentialRecord,
    Principal,
    SessionRecord,
)
from vora_oiap.repositories.identity import IdentityRepository
from vora_oiap.repositories.sessions import SessionRepository
from vora_oiap.services.passwords import PasswordHasher
from vora_oiap.services.tokens import OpaqueTokenIssuer, hash_session_token

GENERIC_AUTHENTICATION_FAILURE_MESSAGE = "Authentication failed."
INVALID_SESSION_MESSAGE = "The authenticated session is invalid."
_DUMMY_PASSWORD_INPUT = "oiap-noncredential-timing-input"


class InvalidSessionError(RuntimeError):
    """Safe externally uniform failure for unusable session state."""

    def __init__(self) -> None:
        super().__init__(INVALID_SESSION_MESSAGE)


@dataclass(frozen=True, slots=True)
class AuthenticationPolicy:
    """Validated authentication timing and lockout policy."""

    session_absolute_ttl: timedelta
    last_seen_update_interval: timedelta | None
    failed_login_threshold: int
    lockout_duration: timedelta

    def __post_init__(self) -> None:
        if self.session_absolute_ttl <= timedelta(0):
            raise ValueError("session_absolute_ttl must be positive")
        if (
            self.last_seen_update_interval is not None
            and self.last_seen_update_interval < timedelta(0)
        ):
            raise ValueError("last_seen_update_interval must not be negative")
        if self.failed_login_threshold < 1:
            raise ValueError("failed_login_threshold must be at least 1")
        if self.lockout_duration <= timedelta(0):
            raise ValueError("lockout_duration must be positive")

    @classmethod
    def from_settings(cls, settings: Settings) -> AuthenticationPolicy:
        interval_seconds = settings.session_last_seen_update_interval_seconds
        return cls(
            session_absolute_ttl=timedelta(seconds=settings.session_absolute_ttl_seconds),
            last_seen_update_interval=(
                None if interval_seconds is None else timedelta(seconds=interval_seconds)
            ),
            failed_login_threshold=settings.failed_login_threshold,
            lockout_duration=timedelta(seconds=settings.lockout_duration_seconds),
        )


@dataclass(frozen=True, slots=True)
class AuthenticationFailure:
    """One deliberately generic authentication failure result."""

    message: str = GENERIC_AUTHENTICATION_FAILURE_MESSAGE


@dataclass(frozen=True, slots=True)
class AuthenticatedSession:
    """Raw browser-bound tokens and server-resolved authenticated state."""

    session_token: str
    csrf_token: str
    principal: Principal
    session: SessionRecord


type AuthenticationResult = AuthenticationFailure | AuthenticatedSession


@dataclass(frozen=True, slots=True)
class ResolvedPrincipal:
    """Current principal and the validated server-side session metadata."""

    principal: Principal
    session: SessionRecord


@dataclass(frozen=True, slots=True)
class RotatedCsrfToken:
    """Fresh raw CSRF token and its atomically updated session record."""

    csrf_token: str
    session: SessionRecord


class AuthenticationService:
    """Orchestrate local credentials and opaque sessions without HTTP concerns.

    State-changing operations expect both repositories to share the same
    caller-owned transaction. The service never commits or rolls back it.
    """

    def __init__(
        self,
        *,
        identities: IdentityRepository,
        sessions: SessionRepository,
        password_hasher: PasswordHasher,
        token_issuer: OpaqueTokenIssuer,
        policy: AuthenticationPolicy,
        dummy_password_hash: str | None = None,
    ) -> None:
        self._identities = identities
        self._sessions = sessions
        self._password_hasher = password_hasher
        self._token_issuer = token_issuer
        self._policy = policy
        self._dummy_password_hash = dummy_password_hash or password_hasher.hash_password(
            _DUMMY_PASSWORD_INPUT
        )

    def authenticate(
        self,
        *,
        tenant_id: UUID,
        normalized_email: str,
        plaintext_password: str,
        now: datetime,
    ) -> AuthenticationResult:
        """Authenticate one tenant-scoped local user with a uniform failure result.

        Raises ``InvalidSessionError`` when the account or credential changes during
        sign-in. The caller must then roll back and return the same generic failure.
        """
        self._require_aware(now)
        user = self._identities.get_user_by_normalized_email(
            tenant_id=tenant_id,
            normalized_email=normalized_email.strip().lower(),
        )
        if user is None or user.status is not AccountStatus.ACTIVE:
            return self._generic_failure(plaintext_password)

        credential = self._identities.get_local_credential(
            tenant_id=tenant_id,
            user_id=user.user_id,
        )
        if credential is None or credential.is_locked(now):
            return self._generic_failure(plaintext_password)

        verification = self._password_hasher.verify_password(
            password_hash=credential.password_hash,
            plaintext_password=plaintext_password,
        )
        if not verification.is_valid:
            self._record_failed_login(
                tenant_id=credential.tenant_id,
                user_id=credential.user_id,
                now=now,
            )
            return AuthenticationFailure()

        rehashed = (
            self._password_hasher.hash_password(plaintext_password)
            if verification.needs_rehash
            else None
        )
        self._lock_verified_credential(credential=credential, now=now)
        if rehashed is not None:
            self._identities.create_or_update_local_credential(
                tenant_id=tenant_id,
                user_id=user.user_id,
                password_hash=rehashed,
                must_change_password=credential.must_change_password,
                password_changed_at=credential.password_changed_at,
            )
        self._identities.clear_failed_login_state(
            tenant_id=tenant_id,
            user_id=user.user_id,
        )

        principal = self._identities.get_user_with_roles_permissions(
            tenant_id=tenant_id,
            user_id=user.user_id,
        )
        if (
            principal is None
            or principal.status is not AccountStatus.ACTIVE
            or principal.authorization_version != user.authorization_version
        ):
            # The account changed during sign-in. Raise instead of returning a
            # failure, which the caller commits.
            raise InvalidSessionError
        return self._create_authenticated_session(principal=principal, now=now)

    def resolve_current_principal(
        self,
        *,
        raw_session_token: str,
        now: datetime,
    ) -> ResolvedPrincipal:
        """Resolve all trusted identity state from one raw opaque token.

        A temporary credential lock does not end an existing session (ADR-003).
        """
        self._require_aware(now)
        session, principal = self._resolve_session_and_principal(
            raw_session_token=raw_session_token,
            now=now,
        )
        interval = self._policy.last_seen_update_interval
        if interval is not None and now - session.last_seen_at >= interval:
            updated = self._sessions.update_last_seen(
                tenant_id=session.tenant_id,
                session_id=session.session_id,
                last_seen_at=now,
            )
            if updated is None:
                raise InvalidSessionError
            session = updated
        return ResolvedPrincipal(principal=principal, session=session)

    def rotate_csrf_token(
        self,
        *,
        raw_session_token: str,
        now: datetime,
    ) -> RotatedCsrfToken:
        """Rotate CSRF state for a currently valid opaque session."""
        self._require_aware(now)
        session, _ = self._resolve_session_and_principal(
            raw_session_token=raw_session_token,
            now=now,
        )
        issued = self._token_issuer.issue_tokens()
        rotated = self._sessions.rotate_csrf_token(
            tenant_id=session.tenant_id,
            session_id=session.session_id,
            csrf_token_hash=issued.csrf_token_hash,
            rotated_at=now,
        )
        if rotated is None:
            raise InvalidSessionError
        return RotatedCsrfToken(csrf_token=issued.csrf_token, session=rotated)

    def logout(self, *, raw_session_token: str, now: datetime) -> None:
        """Idempotently revoke a known session without disclosing its existence."""
        self._require_aware(now)
        session = self._sessions.get_session_by_token_hash(
            token_hash=hash_session_token(raw_session_token)
        )
        if session is None:
            return
        self._sessions.revoke_session(
            tenant_id=session.tenant_id,
            session_id=session.session_id,
            revoked_at=now,
            reason="logout",
        )

    def change_password(
        self,
        *,
        raw_session_token: str,
        current_password: str,
        new_password: str,
        now: datetime,
    ) -> AuthenticationResult:
        """Change a local password, revoke old sessions, and rotate the session.

        Raises ``InvalidSessionError`` when the account, credential or session changes
        during the operation. The caller must then roll back and return the generic
        failure.
        """
        self._require_aware(now)
        try:
            session, _ = self._resolve_session_and_principal(
                raw_session_token=raw_session_token,
                now=now,
            )
        except InvalidSessionError:
            return self._generic_failure(current_password)

        credential = self._identities.get_local_credential(
            tenant_id=session.tenant_id,
            user_id=session.user_id,
        )
        if credential is None or credential.is_locked(now):
            return self._generic_failure(current_password)

        verification = self._password_hasher.verify_password(
            password_hash=credential.password_hash,
            plaintext_password=current_password,
        )
        if not verification.is_valid:
            self._record_failed_login(
                tenant_id=credential.tenant_id,
                user_id=credential.user_id,
                now=now,
            )
            return AuthenticationFailure()

        new_hash = self._password_hasher.hash_password(new_password)
        self._lock_verified_credential(credential=credential, now=now)
        self._identities.create_or_update_local_credential(
            tenant_id=session.tenant_id,
            user_id=session.user_id,
            password_hash=new_hash,
            must_change_password=False,
            password_changed_at=now,
        )
        self._identities.clear_failed_login_state(
            tenant_id=session.tenant_id,
            user_id=session.user_id,
        )
        self._identities.increment_authorization_version(
            tenant_id=session.tenant_id,
            user_id=session.user_id,
        )
        # A logout can end the session while the passwords are being hashed.
        current_session = self._sessions.get_session_by_token_hash(
            token_hash=session.token_hash,
            for_update=True,
        )
        if current_session is None or not current_session.is_active(now):
            raise InvalidSessionError
        self._sessions.revoke_all_user_sessions(
            tenant_id=session.tenant_id,
            user_id=session.user_id,
            revoked_at=now,
            reason="password_changed",
        )

        refreshed = self._identities.get_user_with_roles_permissions(
            tenant_id=session.tenant_id,
            user_id=session.user_id,
        )
        if refreshed is None or refreshed.status is not AccountStatus.ACTIVE:
            # Raise instead of returning a failure, which the caller commits.
            raise InvalidSessionError
        return self._create_authenticated_session(principal=refreshed, now=now)

    def _resolve_session_and_principal(
        self,
        *,
        raw_session_token: str,
        now: datetime,
    ) -> tuple[SessionRecord, Principal]:
        session = self._sessions.get_session_by_token_hash(
            token_hash=hash_session_token(raw_session_token)
        )
        if session is None or not session.is_active(now):
            raise InvalidSessionError

        principal = self._identities.get_user_with_roles_permissions(
            tenant_id=session.tenant_id,
            user_id=session.user_id,
        )
        if (
            principal is None
            or principal.status is not AccountStatus.ACTIVE
            or principal.authorization_version != session.authorization_version
        ):
            raise InvalidSessionError
        return session, principal

    def _lock_verified_credential(
        self,
        *,
        credential: LocalCredentialRecord,
        now: datetime,
    ) -> None:
        """Lock the credential and require the state that was just verified.

        Password hashing is slow, so it runs before this lock. The lock then holds
        the verified state until the caller's transaction ends.
        """
        current = self._identities.get_local_credential(
            tenant_id=credential.tenant_id,
            user_id=credential.user_id,
            for_update=True,
        )
        if (
            current is None
            or current.password_hash != credential.password_hash
            or current.is_locked(now)
        ):
            raise InvalidSessionError

    def _record_failed_login(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        now: datetime,
    ) -> None:
        self._identities.record_failed_login(
            tenant_id=tenant_id,
            user_id=user_id,
            attempted_at=now,
            lockout_threshold=self._policy.failed_login_threshold,
            lockout_until=now + self._policy.lockout_duration,
        )

    def _generic_failure(self, plaintext_password: str) -> AuthenticationFailure:
        self._password_hasher.verify_password(
            password_hash=self._dummy_password_hash,
            plaintext_password=plaintext_password,
        )
        return AuthenticationFailure()

    def _create_authenticated_session(
        self,
        *,
        principal: Principal,
        now: datetime,
    ) -> AuthenticatedSession:
        tokens = self._token_issuer.issue_tokens()
        session = self._sessions.create_session(
            tenant_id=principal.tenant_id,
            user_id=principal.user_id,
            token_hash=tokens.session_token_hash,
            csrf_token_hash=tokens.csrf_token_hash,
            authorization_version=principal.authorization_version,
            expires_at=now + self._policy.session_absolute_ttl,
        )
        return AuthenticatedSession(
            session_token=tokens.session_token,
            csrf_token=tokens.csrf_token,
            principal=principal,
            session=session,
        )

    @staticmethod
    def _require_aware(value: datetime) -> None:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("authentication timestamps must be timezone-aware")
