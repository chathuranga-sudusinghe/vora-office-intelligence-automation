"""PostgreSQL integration tests for invitation and account activation."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from vora_oiap.domain.identity import AccountStatus, PermissionKey, Principal, RoleKey
from vora_oiap.domain.identity_challenges import PlaintextOtp
from vora_oiap.repositories.postgres.identity import (
    IdentityConflictError,
    PostgresIdentityRepository,
)
from vora_oiap.repositories.postgres.identity_challenges import (
    PostgresIdentityChallengeRepository,
)
from vora_oiap.repositories.postgres.invitations import (
    PostgresInvitationActivationRepository,
)
from vora_oiap.services.identity_challenges import KeyedOtpHasher, OtpChallengeService
from vora_oiap.services.invitations import (
    BoundedPasswordPolicy,
    InvitationActivationError,
    InvitationActivationService,
)
from vora_oiap.services.passwords import Argon2idPasswordHasher

TENANT_ID = UUID("8a2a1bd7-c66e-5aae-8ef3-616e351ffd75")
OTP_KEY = b"invitation-integration-test-key-material-32-bytes"


def _principal(
    identities: PostgresIdentityRepository,
    *,
    permissions: frozenset[PermissionKey],
) -> Principal:
    email = f"actor-{uuid4()}@example.test"
    user = identities.create_pending_user(
        tenant_id=TENANT_ID,
        department_id=None,
        email=email,
        normalized_email=email,
        display_name="Invitation Actor",
        created_by_user_id=None,
        created_by_actor_ref="system:integration-test",
        correlation_id=f"actor-{uuid4()}",
    )
    active = identities.update_account_status(
        tenant_id=TENANT_ID,
        user_id=user.user_id,
        status=AccountStatus.ACTIVE,
    )
    return Principal(
        identity=active,
        role_keys=frozenset({RoleKey.SYSTEM_ADMIN}),
        permission_keys=permissions,
        must_change_password=False,
    )


def _service(session: Session, *, now: datetime) -> InvitationActivationService:
    identities = PostgresIdentityRepository(session)
    challenge_repository = PostgresIdentityChallengeRepository(session)
    return InvitationActivationService(
        identities=identities,
        challenge_repository=challenge_repository,
        challenges=OtpChallengeService(
            repository=challenge_repository,
            hasher=KeyedOtpHasher(OTP_KEY),
            clock=lambda: now,
        ),
        activations=PostgresInvitationActivationRepository(session),
        password_hasher=Argon2idPasswordHasher(),
        password_policy=BoundedPasswordPolicy(min_length=12, max_length=128),
        clock=lambda: now,
    )


def _approved_invitation(
    session: Session,
    *,
    now: datetime,
) -> tuple[InvitationActivationService, str, str]:
    identities = PostgresIdentityRepository(session)
    requester = _principal(
        identities,
        permissions=frozenset({PermissionKey.USER_CREATE}),
    )
    approver = _principal(
        identities,
        permissions=frozenset({PermissionKey.USER_APPROVE, PermissionKey.ROLE_ASSIGN}),
    )
    service = _service(session, now=now)
    email = f"invite-{uuid4()}@example.test"
    invitation = service.invite_user(
        actor=requester,
        department_id=None,
        email=email.upper(),
        display_name="Invited Employee",
        correlation_id="invitation-create",
    )
    assert invitation.identity.status is AccountStatus.PENDING
    assert (
        identities.get_local_credential(
            tenant_id=TENANT_ID,
            user_id=invitation.identity.user_id,
        )
        is None
    )
    approved = service.approve_and_issue_activation(
        actor=approver,
        target_user_id=invitation.identity.user_id,
        requester_user_id=requester.user_id,
        approved_role_keys=(RoleKey.EMPLOYEE,),
        reason="Approved integration invitation",
        correlation_id="invitation-approve",
    )
    assert approved.approval.identity.status is AccountStatus.PENDING
    return service, email, approved.delivery.challenge.plaintext_otp.value


def test_invitation_activation_creates_normal_credential_without_session(
    migrated_engine: Engine,
) -> None:
    now = datetime.now(UTC)
    with Session(migrated_engine, expire_on_commit=False) as session:
        service, email, otp = _approved_invitation(session, now=now)
        continuation = service.verify_activation_otp(
            tenant_key="tenant-synthetic",
            registered_email=email,
            plaintext_otp=PlaintextOtp(otp),
            correlation_id="activation-verify",
        )
        assert continuation.continuation.expires_at == now + timedelta(minutes=10)
        assert continuation.raw_token not in repr(continuation)
        activated = service.complete_first_password(
            tenant_key="tenant-synthetic",
            registered_email=email,
            raw_continuation_token=continuation.raw_token,
            plaintext_password="chosen-first-password",
            correlation_id="activation-complete",
        )
        credential = PostgresIdentityRepository(session).get_local_credential(
            tenant_id=TENANT_ID,
            user_id=activated.identity.user_id,
        )
        assert activated.identity.status is AccountStatus.ACTIVE
        assert credential is not None
        assert credential.password_hash.startswith("$argon2id$")
        assert "chosen-first-password" not in credential.password_hash
        assert credential.must_change_password is False
        assert (
            session.scalar(
                text("SELECT count(*) FROM auth_sessions WHERE user_id = :user_id"),
                {"user_id": activated.identity.user_id},
            )
            == 0
        )
        assert (
            session.scalar(
                text(
                    "SELECT count(*) FROM user_role_assignments "
                    "WHERE user_id = :user_id AND revoked_at IS NULL"
                ),
                {"user_id": activated.identity.user_id},
            )
            == 1
        )
        with pytest.raises(InvitationActivationError, match="activation failed"):
            service.complete_first_password(
                tenant_key="tenant-synthetic",
                registered_email=email,
                raw_continuation_token=continuation.raw_token,
                plaintext_password="another-valid-password",
                correlation_id="activation-repeat",
            )


def test_invitation_authorization_self_approval_and_tenant_email_scope(
    migrated_engine: Engine,
) -> None:
    now = datetime.now(UTC)
    with Session(migrated_engine) as session:
        identities = PostgresIdentityRepository(session)
        unauthorized = _principal(identities, permissions=frozenset())
        service = _service(session, now=now)
        with pytest.raises(InvitationActivationError, match="not authorized"):
            service.invite_user(
                actor=unauthorized,
                department_id=None,
                email="denied@example.test",
                display_name="Denied",
                correlation_id="denied",
            )

        manager = _principal(
            identities,
            permissions=frozenset(
                {PermissionKey.USER_CREATE, PermissionKey.USER_APPROVE, PermissionKey.ROLE_ASSIGN}
            ),
        )
        invited = service.invite_user(
            actor=manager,
            department_id=None,
            email="scoped@example.test",
            display_name="Scoped",
            correlation_id="scoped",
        )
        with pytest.raises(InvitationActivationError, match="separate approver"):
            service.approve_and_issue_activation(
                actor=manager,
                target_user_id=invited.identity.user_id,
                requester_user_id=manager.user_id,
                approved_role_keys=(RoleKey.EMPLOYEE,),
                reason="Invalid self approval",
                correlation_id="self-approval",
            )
        with pytest.raises(IdentityConflictError):
            service.invite_user(
                actor=manager,
                department_id=None,
                email="SCOPED@example.test",
                display_name="Duplicate",
                correlation_id="duplicate",
            )


@pytest.mark.parametrize("wrong_field", ["tenant", "email", "otp"])
def test_activation_verification_fails_closed_for_wrong_context(
    migrated_engine: Engine,
    wrong_field: str,
) -> None:
    now = datetime.now(UTC)
    with Session(migrated_engine) as session:
        service, email, otp = _approved_invitation(session, now=now)
        with pytest.raises(InvitationActivationError, match="verification failed"):
            service.verify_activation_otp(
                tenant_key="unknown" if wrong_field == "tenant" else "tenant-synthetic",
                registered_email=("unknown@example.test" if wrong_field == "email" else email),
                plaintext_otp=PlaintextOtp(
                    "000000"
                    if wrong_field == "otp" and otp != "000000"
                    else ("999999" if wrong_field == "otp" else otp)
                ),
                correlation_id="wrong-context",
            )


def test_expired_challenge_cannot_issue_continuation(
    migrated_engine: Engine,
) -> None:
    now = datetime.now(UTC)
    with Session(migrated_engine) as session:
        _, email, otp = _approved_invitation(session, now=now)
        expired_service = _service(session, now=now + timedelta(minutes=11))
        with pytest.raises(InvitationActivationError, match="verification failed"):
            expired_service.verify_activation_otp(
                tenant_key="tenant-synthetic",
                registered_email=email,
                plaintext_otp=PlaintextOtp(otp),
                correlation_id="expired",
            )


def test_invalid_expired_and_rolled_back_continuation_fail_closed(
    migrated_engine: Engine,
) -> None:
    now = datetime.now(UTC)
    with Session(migrated_engine, expire_on_commit=False) as setup:
        service, email, otp = _approved_invitation(setup, now=now)
        continuation = service.verify_activation_otp(
            tenant_key="tenant-synthetic",
            registered_email=email,
            plaintext_otp=PlaintextOtp(otp),
            correlation_id="continuation-verify",
        )
        setup.commit()

    with Session(migrated_engine) as invalid_session:
        with pytest.raises(InvitationActivationError, match="activation failed"):
            _service(invalid_session, now=now).complete_first_password(
                tenant_key="tenant-synthetic",
                registered_email=email,
                raw_continuation_token="invalid-continuation-token",
                plaintext_password="valid-first-password",
                correlation_id="invalid-continuation",
            )

    with Session(migrated_engine) as expired_session:
        with pytest.raises(InvitationActivationError, match="activation failed"):
            _service(
                expired_session,
                now=continuation.continuation.expires_at,
            ).complete_first_password(
                tenant_key="tenant-synthetic",
                registered_email=email,
                raw_continuation_token=continuation.raw_token,
                plaintext_password="valid-first-password",
                correlation_id="expired-continuation",
            )

    with Session(migrated_engine) as rollback_session:
        activated_user_id = (
            _service(rollback_session, now=now)
            .complete_first_password(
                tenant_key="tenant-synthetic",
                registered_email=email,
                raw_continuation_token=continuation.raw_token,
                plaintext_password="valid-first-password",
                correlation_id="rolled-back-completion",
            )
            .identity.user_id
        )
        rollback_session.rollback()

    with Session(migrated_engine) as verification:
        identity = PostgresIdentityRepository(verification).get_user_by_id(
            tenant_id=TENANT_ID,
            user_id=activated_user_id,
        )
        assert identity is not None and identity.status is AccountStatus.PENDING
        assert (
            PostgresIdentityRepository(verification).get_local_credential(
                tenant_id=TENANT_ID,
                user_id=activated_user_id,
            )
            is None
        )
        assert (
            verification.scalar(
                text("SELECT consumed_at IS NULL FROM activation_continuations WHERE id = :id"),
                {"id": continuation.continuation.continuation_id},
            )
            is True
        )


def test_concurrent_completion_is_single_use(migrated_engine: Engine) -> None:
    now = datetime.now(UTC)
    with Session(migrated_engine, expire_on_commit=False) as setup:
        service, email, otp = _approved_invitation(setup, now=now)
        continuation = service.verify_activation_otp(
            tenant_key="tenant-synthetic",
            registered_email=email,
            plaintext_otp=PlaintextOtp(otp),
            correlation_id="concurrent-verify",
        )
        setup.commit()

    barrier = Barrier(2)

    def complete() -> bool:
        with Session(migrated_engine) as worker:
            barrier.wait()
            try:
                _service(worker, now=now).complete_first_password(
                    tenant_key="tenant-synthetic",
                    registered_email=email,
                    raw_continuation_token=continuation.raw_token,
                    plaintext_password="concurrent-password",
                    correlation_id="concurrent-complete",
                )
            except InvitationActivationError:
                worker.rollback()
                return False
            worker.commit()
            return True

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = (executor.submit(complete), executor.submit(complete))
        results = [future.result() for future in futures]
    assert sorted(results) == [False, True]
    with Session(migrated_engine) as verification:
        assert (
            verification.scalar(
                text("SELECT count(*) FROM user_credentials WHERE password_hash IS NOT NULL")
            )
            >= 1
        )
