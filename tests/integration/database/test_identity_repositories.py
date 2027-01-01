"""PostgreSQL integration tests for identity and opaque-session repositories."""

from __future__ import annotations

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from time import monotonic, sleep
from uuid import UUID, uuid4

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from vora_oiap.domain.identity import (
    AccountStatus,
    CsrfTokenHash,
    PermissionKey,
    RoleKey,
    SessionTokenHash,
    UserApprovalDecisionType,
)
from vora_oiap.repositories.postgres.identity import (
    IdentityConflictError,
    IdentityRecordNotFoundError,
    InvalidIdentityTransitionError,
    PostgresIdentityRepository,
)
from vora_oiap.repositories.postgres.sessions import (
    PostgresSessionRepository,
    SessionConflictError,
    SessionRecordNotFoundError,
)

SYNTHETIC_TENANT_ID = UUID("8a2a1bd7-c66e-5aae-8ef3-616e351ffd75")


@pytest.fixture()
def repository_session(migrated_engine: Engine) -> Iterator[Session]:
    with Session(migrated_engine, expire_on_commit=False) as session:
        yield session
        session.rollback()


def _create_tenant(session: Session, tenant_key: str) -> UUID:
    tenant_id = uuid4()
    session.execute(
        text(
            """
            INSERT INTO tenants (id, tenant_key, display_name, status)
            VALUES (:id, :tenant_key, :display_name, 'active')
            """
        ),
        {
            "id": tenant_id,
            "tenant_key": tenant_key,
            "display_name": f"Test tenant {tenant_key}",
        },
    )
    return tenant_id


def _create_user(
    repository: PostgresIdentityRepository,
    *,
    tenant_id: UUID = SYNTHETIC_TENANT_ID,
    email: str | None = None,
) -> UUID:
    user_email = email or f"user-{uuid4()}@example.test"
    user = repository.create_pending_user(
        tenant_id=tenant_id,
        department_id=None,
        email=user_email,
        normalized_email=user_email,
        display_name="Synthetic Repository User",
        created_by_user_id=None,
        created_by_actor_ref="system:integration-test",
        correlation_id=f"create-{uuid4()}",
    )
    return user.user_id


def _create_credential(
    repository: PostgresIdentityRepository,
    *,
    user_id: UUID,
) -> None:
    repository.create_or_update_local_credential(
        tenant_id=SYNTHETIC_TENANT_ID,
        user_id=user_id,
        password_hash="encoded-test-password-hash",
        must_change_password=True,
        password_changed_at=None,
    )


def _create_session(
    repository: PostgresSessionRepository,
    *,
    user_id: UUID,
    marker: int,
    authorization_version: int = 1,
):
    return repository.create_session(
        tenant_id=SYNTHETIC_TENANT_ID,
        user_id=user_id,
        token_hash=SessionTokenHash(bytes([marker]) * 32),
        csrf_token_hash=CsrfTokenHash(bytes([marker + 64]) * 32),
        authorization_version=authorization_version,
        expires_at=datetime.now(UTC) + timedelta(hours=1),
    )


def test_tenant_scoped_user_creation_and_lookup(
    repository_session: Session,
) -> None:
    repository = PostgresIdentityRepository(repository_session)
    other_tenant_id = _create_tenant(repository_session, f"tenant-{uuid4().hex[:12]}")
    email = f"tenant-user-{uuid4()}@example.test"
    user_id = _create_user(repository, email=email)

    assert (
        repository.get_user_by_id(
            tenant_id=SYNTHETIC_TENANT_ID,
            user_id=user_id,
        )
        is not None
    )
    assert (
        repository.get_user_by_id(
            tenant_id=other_tenant_id,
            user_id=user_id,
        )
        is None
    )
    assert (
        repository.get_user_by_normalized_email(
            tenant_id=SYNTHETIC_TENANT_ID,
            normalized_email=email,
        )
        is not None
    )
    assert (
        repository.get_user_by_normalized_email(
            tenant_id=other_tenant_id,
            normalized_email=email,
        )
        is None
    )
    assert (
        repository.get_local_credential(
            tenant_id=SYNTHETIC_TENANT_ID,
            user_id=user_id,
        )
        is None
    )

    with pytest.raises(IdentityRecordNotFoundError):
        repository.update_account_status(
            tenant_id=other_tenant_id,
            user_id=user_id,
            status=AccountStatus.ACTIVE,
        )


def test_user_lookup_for_sign_in_and_sessions_requires_an_active_tenant(
    repository_session: Session,
) -> None:
    repository = PostgresIdentityRepository(repository_session)
    email = "same-address@example.test"
    tenants = [_create_tenant(repository_session, f"tenant-{uuid4().hex[:12]}") for _ in range(2)]
    users = [_create_user(repository, tenant_id=tenant, email=email) for tenant in tenants]

    def found() -> list[tuple[bool, bool]]:
        return [
            (
                repository.get_user_by_normalized_email(tenant_id=tenant, normalized_email=email)
                is not None,
                repository.get_user_with_roles_permissions(tenant_id=tenant, user_id=user)
                is not None,
            )
            for tenant, user in zip(tenants, users, strict=True)
        ]

    assert found() == [(True, True), (True, True)]
    repository_session.execute(
        text("UPDATE tenants SET status = 'disabled' WHERE id = :tenant_id"),
        {"tenant_id": tenants[0]},
    )
    assert found() == [(False, False), (True, True)]


def test_account_version_and_credential_authentication_state(
    repository_session: Session,
) -> None:
    repository = PostgresIdentityRepository(repository_session)
    user_id = _create_user(repository)

    active = repository.update_account_status(
        tenant_id=SYNTHETIC_TENANT_ID,
        user_id=user_id,
        status=AccountStatus.ACTIVE,
    )
    assert active.status is AccountStatus.ACTIVE
    incremented = repository.increment_authorization_version(
        tenant_id=SYNTHETIC_TENANT_ID,
        user_id=user_id,
    )
    assert incremented.authorization_version == 2

    _create_credential(repository, user_id=user_id)
    attempted_at = datetime.now(UTC)
    lock_until = attempted_at + timedelta(minutes=15)
    failed_once = repository.record_failed_login(
        tenant_id=SYNTHETIC_TENANT_ID,
        user_id=user_id,
        attempted_at=attempted_at,
        lockout_threshold=2,
        lockout_until=lock_until,
    )
    failed_twice = repository.record_failed_login(
        tenant_id=SYNTHETIC_TENANT_ID,
        user_id=user_id,
        attempted_at=attempted_at,
        lockout_threshold=2,
        lockout_until=lock_until,
    )
    assert failed_once.failed_login_count == 1
    assert failed_once.locked_until is None
    assert failed_twice.failed_login_count == 2
    assert failed_twice.locked_until == lock_until

    extended_lock = lock_until + timedelta(minutes=5)
    failed_after_threshold = repository.record_failed_login(
        tenant_id=SYNTHETIC_TENANT_ID,
        user_id=user_id,
        attempted_at=attempted_at,
        lockout_threshold=2,
        lockout_until=extended_lock,
    )
    assert failed_after_threshold.failed_login_count == 3
    assert failed_after_threshold.locked_until == extended_lock
    preserved_lock = repository.record_failed_login(
        tenant_id=SYNTHETIC_TENANT_ID,
        user_id=user_id,
        attempted_at=attempted_at,
        lockout_threshold=2,
        lockout_until=lock_until,
    )
    assert preserved_lock.failed_login_count == 4
    assert preserved_lock.locked_until == extended_lock

    after_expiry = repository.record_failed_login(
        tenant_id=SYNTHETIC_TENANT_ID,
        user_id=user_id,
        attempted_at=extended_lock,
        lockout_threshold=2,
        lockout_until=extended_lock + timedelta(minutes=15),
    )
    assert after_expiry.failed_login_count == 1
    assert after_expiry.locked_until is None

    cleared = repository.clear_failed_login_state(
        tenant_id=SYNTHETIC_TENANT_ID,
        user_id=user_id,
    )
    assert cleared.failed_login_count == 0
    assert cleared.locked_until is None

    changed_at = datetime.now(UTC)
    updated = repository.create_or_update_local_credential(
        tenant_id=SYNTHETIC_TENANT_ID,
        user_id=user_id,
        password_hash="replacement-encoded-test-hash",
        must_change_password=False,
        password_changed_at=changed_at,
    )
    assert updated.password_hash == "replacement-encoded-test-hash"
    assert updated.password_changed_at == changed_at


def test_concurrent_failed_logins_lock_on_the_resulting_count(
    migrated_engine: Engine,
) -> None:
    with Session(migrated_engine, expire_on_commit=False) as setup_session:
        repository = PostgresIdentityRepository(setup_session)
        user_id = _create_user(repository)
        _create_credential(repository, user_id=user_id)
        setup_session.commit()

    attempted_at = datetime.now(UTC)
    lockout_until = attempted_at + timedelta(minutes=15)
    start = Barrier(2)

    def record_failure() -> tuple[int, datetime | None]:
        with Session(migrated_engine, expire_on_commit=False) as worker_session:
            repository = PostgresIdentityRepository(worker_session)
            start.wait()
            credential = repository.record_failed_login(
                tenant_id=SYNTHETIC_TENANT_ID,
                user_id=user_id,
                attempted_at=attempted_at,
                lockout_threshold=2,
                lockout_until=lockout_until,
            )
            worker_session.commit()
            return credential.failed_login_count, credential.locked_until

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = tuple(executor.submit(record_failure) for _ in range(2))
        transitions = sorted(future.result() for future in results)

    assert [count for count, _ in transitions] == [1, 2]
    assert [locked_until for _, locked_until in transitions] == [None, lockout_until]
    with Session(migrated_engine) as verification_session:
        credential = PostgresIdentityRepository(verification_session).get_local_credential(
            tenant_id=SYNTHETIC_TENANT_ID,
            user_id=user_id,
        )
        assert credential is not None
        assert credential.failed_login_count == 2
        assert credential.locked_until == lockout_until


def test_concurrent_failed_logins_after_lock_expiry_restart_the_count_once(
    migrated_engine: Engine,
) -> None:
    attempted_at = datetime.now(UTC)
    expired_lock = attempted_at - timedelta(minutes=1)
    with Session(migrated_engine, expire_on_commit=False) as setup_session:
        repository = PostgresIdentityRepository(setup_session)
        user_id = _create_user(repository)
        _create_credential(repository, user_id=user_id)
        locked = repository.record_failed_login(
            tenant_id=SYNTHETIC_TENANT_ID,
            user_id=user_id,
            attempted_at=expired_lock - timedelta(minutes=15),
            lockout_threshold=1,
            lockout_until=expired_lock,
        )
        assert locked.locked_until == expired_lock
        setup_session.commit()

    start = Barrier(2)

    def record_failure() -> tuple[int, datetime | None]:
        with Session(migrated_engine, expire_on_commit=False) as worker_session:
            repository = PostgresIdentityRepository(worker_session)
            start.wait()
            credential = repository.record_failed_login(
                tenant_id=SYNTHETIC_TENANT_ID,
                user_id=user_id,
                attempted_at=attempted_at,
                lockout_threshold=5,
                lockout_until=attempted_at + timedelta(minutes=15),
            )
            worker_session.commit()
            return credential.failed_login_count, credential.locked_until

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(record_failure) for _ in range(2)]
        results = sorted((future.result() for future in futures), key=lambda item: item[0])

    assert results == [(1, None), (2, None)]


def test_role_history_and_explicit_principal_permissions(
    repository_session: Session,
) -> None:
    repository = PostgresIdentityRepository(repository_session)
    user_id = _create_user(repository)
    actor_id = _create_user(repository)

    system_assignment = repository.assign_role(
        tenant_id=SYNTHETIC_TENANT_ID,
        user_id=user_id,
        role_key=RoleKey.SYSTEM_ADMIN,
        assigned_by_user_id=actor_id,
        assigned_by_actor_ref="user:integration-actor",
        correlation_id="assign-system-admin",
    )
    principal = repository.get_user_with_roles_permissions(
        tenant_id=SYNTHETIC_TENANT_ID,
        user_id=user_id,
    )
    assert principal is not None
    assert principal.role_keys == frozenset({RoleKey.SYSTEM_ADMIN})
    assert PermissionKey.ROLE_ASSIGN in principal.permission_keys
    assert PermissionKey.HR_CHAT_USE not in principal.permission_keys
    assert PermissionKey.KNOWLEDGE_DOCUMENT_APPROVE not in principal.permission_keys

    repository_session.commit()
    with pytest.raises(IdentityConflictError):
        repository.assign_role(
            tenant_id=SYNTHETIC_TENANT_ID,
            user_id=user_id,
            role_key=RoleKey.SYSTEM_ADMIN,
            assigned_by_user_id=actor_id,
            assigned_by_actor_ref="user:integration-actor",
            correlation_id="duplicate-system-admin",
        )
    repository_session.rollback()

    revoked = repository.revoke_role(
        tenant_id=SYNTHETIC_TENANT_ID,
        user_id=user_id,
        role_key=RoleKey.SYSTEM_ADMIN,
        revoked_by_user_id=actor_id,
        revoked_by_actor_ref="user:integration-actor",
        reason="Synthetic role rotation",
        correlation_id="revoke-system-admin",
    )
    assert revoked.assignment_id == system_assignment.assignment_id
    assert revoked.revoked_at is not None

    replacement = repository.assign_role(
        tenant_id=SYNTHETIC_TENANT_ID,
        user_id=user_id,
        role_key=RoleKey.SYSTEM_ADMIN,
        assigned_by_user_id=actor_id,
        assigned_by_actor_ref="user:integration-actor",
        correlation_id="replace-system-admin",
    )
    active = repository.list_active_role_assignments(
        tenant_id=SYNTHETIC_TENANT_ID,
        user_id=user_id,
    )
    assert active == (replacement,)
    history_count = repository_session.scalar(
        text(
            """
            SELECT count(*)
            FROM user_role_assignments
            WHERE tenant_id = :tenant_id AND user_id = :user_id
            """
        ),
        {"tenant_id": SYNTHETIC_TENANT_ID, "user_id": user_id},
    )
    assert history_count == 2


def test_approved_pending_user_decision_persists_one_atomic_outcome(
    repository_session: Session,
) -> None:
    repository = PostgresIdentityRepository(repository_session)
    target_id = _create_user(repository)
    requester_id = _create_user(repository)
    approver_id = _create_user(repository)

    outcome = repository.decide_pending_user(
        tenant_id=SYNTHETIC_TENANT_ID,
        target_user_id=target_id,
        requester_user_id=requester_id,
        approver_user_id=approver_id,
        approver_actor_ref="user:approver",
        decision=UserApprovalDecisionType.APPROVED,
        reason="Approved by integration test",
        correlation_id="approve-user",
        approved_role_keys=(RoleKey.EMPLOYEE, RoleKey.USER_MANAGER),
    )

    assert outcome.identity.status is AccountStatus.PENDING
    assert {assignment.role_key for assignment in outcome.role_assignments} == {
        RoleKey.EMPLOYEE,
        RoleKey.USER_MANAGER,
    }
    assert outcome.decision.target_user_id == target_id

    with pytest.raises(InvalidIdentityTransitionError):
        repository.decide_pending_user(
            tenant_id=SYNTHETIC_TENANT_ID,
            target_user_id=target_id,
            requester_user_id=requester_id,
            approver_user_id=approver_id,
            approver_actor_ref="user:approver",
            decision=UserApprovalDecisionType.REJECTED,
            reason="Second terminal decision",
            correlation_id="second-user-decision",
            approved_role_keys=(),
        )
    decision_count = repository_session.scalar(
        text("SELECT count(*) FROM user_approval_decisions WHERE target_user_id = :id"),
        {"id": target_id},
    )
    assert decision_count == 1


def test_rejected_user_receives_no_roles(repository_session: Session) -> None:
    repository = PostgresIdentityRepository(repository_session)
    target_id = _create_user(repository)
    requester_id = _create_user(repository)
    approver_id = _create_user(repository)

    outcome = repository.decide_pending_user(
        tenant_id=SYNTHETIC_TENANT_ID,
        target_user_id=target_id,
        requester_user_id=requester_id,
        approver_user_id=approver_id,
        approver_actor_ref="user:approver",
        decision=UserApprovalDecisionType.REJECTED,
        reason="Rejected by integration test",
        correlation_id="reject-user",
        approved_role_keys=(),
    )

    assert outcome.identity.status is AccountStatus.REJECTED
    assert outcome.role_assignments == ()
    assert (
        repository.list_active_role_assignments(
            tenant_id=SYNTHETIC_TENANT_ID,
            user_id=target_id,
        )
        == ()
    )


def test_pending_user_decision_rolls_back_on_cross_tenant_actor(
    repository_session: Session,
) -> None:
    repository = PostgresIdentityRepository(repository_session)
    target_id = _create_user(repository)
    requester_id = _create_user(repository)
    other_tenant_id = _create_tenant(
        repository_session,
        f"tenant-{uuid4().hex[:12]}",
    )
    other_approver_id = _create_user(repository, tenant_id=other_tenant_id)

    with pytest.raises(IdentityConflictError):
        repository.decide_pending_user(
            tenant_id=SYNTHETIC_TENANT_ID,
            target_user_id=target_id,
            requester_user_id=requester_id,
            approver_user_id=other_approver_id,
            approver_actor_ref="user:cross-tenant-approver",
            decision=UserApprovalDecisionType.APPROVED,
            reason="Must roll back",
            correlation_id="cross-tenant-decision",
            approved_role_keys=(RoleKey.EMPLOYEE,),
        )

    target = repository.get_user_by_id(
        tenant_id=SYNTHETIC_TENANT_ID,
        user_id=target_id,
    )
    assert target is not None
    assert target.status is AccountStatus.PENDING
    assert (
        repository.list_active_role_assignments(
            tenant_id=SYNTHETIC_TENANT_ID,
            user_id=target_id,
        )
        == ()
    )
    assert (
        repository_session.scalar(
            text("SELECT count(*) FROM user_approval_decisions WHERE target_user_id = :id"),
            {"id": target_id},
        )
        == 0
    )


def test_session_create_lookup_update_and_idempotent_revoke(
    repository_session: Session,
) -> None:
    identities = PostgresIdentityRepository(repository_session)
    sessions = PostgresSessionRepository(repository_session)
    user_id = _create_user(identities)
    session = _create_session(
        sessions,
        user_id=user_id,
        marker=1,
        authorization_version=7,
    )

    resolved = sessions.get_session_by_token_hash(token_hash=session.token_hash)
    assert resolved is not None
    assert resolved.tenant_id == SYNTHETIC_TENANT_ID
    assert resolved.user_id == user_id
    assert resolved.authorization_version == 7

    last_seen_at = datetime.now(UTC) + timedelta(minutes=5)
    updated = sessions.update_last_seen(
        tenant_id=SYNTHETIC_TENANT_ID,
        session_id=session.session_id,
        last_seen_at=last_seen_at,
    )
    assert updated is not None
    assert updated.last_seen_at == last_seen_at
    assert (
        sessions.update_last_seen(
            tenant_id=SYNTHETIC_TENANT_ID,
            session_id=session.session_id,
            last_seen_at=session.expires_at,
        )
        is None
    )

    rotated_hash = CsrfTokenHash(b"r" * 32)
    rotated = sessions.rotate_csrf_token(
        tenant_id=SYNTHETIC_TENANT_ID,
        session_id=session.session_id,
        csrf_token_hash=rotated_hash,
        rotated_at=datetime.now(UTC),
    )
    assert rotated is not None
    assert rotated.csrf_token_hash == rotated_hash

    other_tenant_id = _create_tenant(repository_session, f"tenant-{uuid4().hex[:12]}")
    assert (
        sessions.update_last_seen(
            tenant_id=other_tenant_id,
            session_id=session.session_id,
            last_seen_at=last_seen_at + timedelta(minutes=1),
        )
        is None
    )
    with pytest.raises(SessionRecordNotFoundError):
        sessions.revoke_session(
            tenant_id=other_tenant_id,
            session_id=session.session_id,
            revoked_at=last_seen_at,
            reason="Wrong tenant",
        )

    revoked_at = datetime.now(UTC) + timedelta(minutes=10)
    revoked = sessions.revoke_session(
        tenant_id=SYNTHETIC_TENANT_ID,
        session_id=session.session_id,
        revoked_at=revoked_at,
        reason="Integration-test logout",
    )
    repeated = sessions.revoke_session(
        tenant_id=SYNTHETIC_TENANT_ID,
        session_id=session.session_id,
        revoked_at=revoked_at + timedelta(minutes=1),
        reason="Ignored repeated reason",
    )
    assert revoked.revoked_at == revoked_at
    assert repeated.revoked_at == revoked_at
    assert repeated.revocation_reason == "Integration-test logout"
    assert (
        sessions.update_last_seen(
            tenant_id=SYNTHETIC_TENANT_ID,
            session_id=session.session_id,
            last_seen_at=last_seen_at + timedelta(minutes=1),
        )
        is None
    )
    assert (
        sessions.rotate_csrf_token(
            tenant_id=SYNTHETIC_TENANT_ID,
            session_id=session.session_id,
            csrf_token_hash=CsrfTokenHash(b"s" * 32),
            rotated_at=revoked_at + timedelta(minutes=2),
        )
        is None
    )


def test_waiting_activity_update_rejects_a_concurrent_revocation(
    migrated_engine: Engine,
) -> None:
    with Session(migrated_engine) as setup_session, setup_session.begin():
        user_id = _create_user(PostgresIdentityRepository(setup_session))
        record = _create_session(
            PostgresSessionRepository(setup_session), user_id=user_id, marker=9
        )
    seen_at = record.created_at + timedelta(minutes=10)

    with (
        ThreadPoolExecutor(max_workers=1) as executor,
        Session(migrated_engine) as activity_session,
        Session(migrated_engine) as revoking_session,
    ):
        activity_session.execute(text("SET LOCAL lock_timeout = '10s'"))
        activity_pid = activity_session.scalar(text("SELECT pg_backend_pid()"))
        PostgresSessionRepository(revoking_session).revoke_session(
            tenant_id=SYNTHETIC_TENANT_ID,
            session_id=record.session_id,
            revoked_at=record.created_at + timedelta(minutes=5),
            reason="Concurrent logout",
        )
        waiting_update = executor.submit(
            PostgresSessionRepository(activity_session).update_last_seen,
            tenant_id=SYNTHETIC_TENANT_ID,
            session_id=record.session_id,
            last_seen_at=seen_at,
        )
        deadline = monotonic() + 5
        blocked = False
        while not blocked and monotonic() < deadline:
            blocked = bool(
                revoking_session.scalar(
                    text("SELECT cardinality(pg_blocking_pids(:pid)) > 0"),
                    {"pid": activity_pid},
                )
            )
            if not blocked:
                sleep(0.02)
        revoking_session.commit()

        assert waiting_update.result(timeout=15) is None
        assert blocked
        activity_session.commit()

    with Session(migrated_engine) as verification_session:
        stored = PostgresSessionRepository(verification_session).get_session_by_token_hash(
            token_hash=record.token_hash
        )
    assert stored is not None
    assert stored.is_revoked
    assert stored.last_seen_at == record.last_seen_at


def test_revoke_all_includes_a_session_created_after_the_revocation_time(
    repository_session: Session,
) -> None:
    sessions = PostgresSessionRepository(repository_session)
    user_id = _create_user(PostgresIdentityRepository(repository_session))
    record = _create_session(sessions, user_id=user_id, marker=10)

    revoked = sessions.revoke_all_user_sessions(
        tenant_id=SYNTHETIC_TENANT_ID,
        user_id=user_id,
        revoked_at=record.created_at - timedelta(seconds=1),
        reason="password_changed",
    )

    assert revoked == 1
    stored = sessions.get_session_by_token_hash(token_hash=record.token_hash)
    assert stored is not None
    assert stored.revoked_at == record.created_at


def test_session_revoke_all_and_expired_cleanup(repository_session: Session) -> None:
    identities = PostgresIdentityRepository(repository_session)
    sessions = PostgresSessionRepository(repository_session)
    user_id = _create_user(identities)
    first = _create_session(sessions, user_id=user_id, marker=2)
    second = _create_session(sessions, user_id=user_id, marker=3)

    revoked_at = datetime.now(UTC) + timedelta(minutes=1)
    assert (
        sessions.revoke_all_user_sessions(
            tenant_id=SYNTHETIC_TENANT_ID,
            user_id=user_id,
            revoked_at=revoked_at,
            reason="Disable test user",
        )
        == 2
    )
    assert (
        sessions.revoke_all_user_sessions(
            tenant_id=SYNTHETIC_TENANT_ID,
            user_id=user_id,
            revoked_at=revoked_at,
            reason="Repeated revoke-all",
        )
        == 0
    )
    assert sessions.get_session_by_token_hash(token_hash=first.token_hash).is_revoked  # type: ignore[union-attr]
    assert sessions.get_session_by_token_hash(token_hash=second.token_hash).is_revoked  # type: ignore[union-attr]

    assert (
        sessions.delete_expired_sessions(expired_before=datetime.now(UTC) + timedelta(hours=2)) == 2
    )
    assert sessions.get_session_by_token_hash(token_hash=first.token_hash) is None


def test_duplicate_session_hash_fails_without_exposing_token(
    repository_session: Session,
) -> None:
    identities = PostgresIdentityRepository(repository_session)
    sessions = PostgresSessionRepository(repository_session)
    user_id = _create_user(identities)
    existing = _create_session(sessions, user_id=user_id, marker=4)
    repository_session.commit()

    with pytest.raises(SessionConflictError, match="Session could not be created"):
        sessions.create_session(
            tenant_id=SYNTHETIC_TENANT_ID,
            user_id=user_id,
            token_hash=existing.token_hash,
            csrf_token_hash=CsrfTokenHash(b"z" * 32),
            authorization_version=1,
            expires_at=datetime.now(UTC) + timedelta(hours=1),
        )
    repository_session.rollback()

    assert sessions.get_session_by_token_hash(token_hash=existing.token_hash) is not None
