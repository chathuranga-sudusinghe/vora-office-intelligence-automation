from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from vora_oiap.domain.identity import (
    AccountStatus,
    CsrfTokenHash,
    LocalCredentialRecord,
    PermissionKey,
    Principal,
    RoleAssignment,
    RoleKey,
    SessionRecord,
    SessionTokenHash,
    UserApprovalDecision,
    UserApprovalDecisionType,
    UserApprovalOutcome,
    UserIdentity,
)

TENANT_ID = UUID("00000000-0000-0000-0000-000000000001")
USER_ID = UUID("00000000-0000-0000-0000-000000000002")
OTHER_USER_ID = UUID("00000000-0000-0000-0000-000000000003")
THIRD_USER_ID = UUID("00000000-0000-0000-0000-000000000004")
NOW = datetime(2026, 8, 28, 10, 0, tzinfo=UTC)


def make_identity(status: AccountStatus = AccountStatus.ACTIVE) -> UserIdentity:
    return UserIdentity(
        user_id=USER_ID,
        tenant_id=TENANT_ID,
        tenant_key="tenant-synthetic",
        department_id=None,
        normalized_email="user@example.test",
        display_name="Synthetic User",
        status=status,
        authorization_version=1,
    )


def test_account_status_contains_only_durable_states() -> None:
    assert {status.value for status in AccountStatus} == {
        "pending",
        "active",
        "rejected",
        "disabled",
    }
    assert "locked" not in AccountStatus._value2member_map_


@pytest.mark.parametrize(
    "status, expected",
    [
        (AccountStatus.PENDING, False),
        (AccountStatus.ACTIVE, True),
        (AccountStatus.REJECTED, False),
        (AccountStatus.DISABLED, False),
    ],
)
def test_only_active_user_identity_is_active(
    status: AccountStatus,
    expected: bool,
) -> None:
    assert make_identity(status).is_active is expected


def test_principal_exposes_identity_and_explicit_authorization_state() -> None:
    principal = Principal(
        identity=make_identity(),
        role_keys=frozenset({RoleKey.EMPLOYEE}),
        permission_keys=frozenset(
            {PermissionKey.PROFILE_READ_OWN, PermissionKey.HR_CHAT_USE}
        ),
        must_change_password=False,
    )

    assert principal.user_id == USER_ID
    assert principal.tenant_id == TENANT_ID
    assert principal.tenant_key == "tenant-synthetic"
    assert principal.department_id is None
    assert principal.status is AccountStatus.ACTIVE
    assert principal.authorization_version == 1
    assert principal.role_keys == frozenset({RoleKey.EMPLOYEE})
    assert principal.permission_keys == frozenset(
        {PermissionKey.PROFILE_READ_OWN, PermissionKey.HR_CHAT_USE}
    )


def test_temporary_lock_and_password_change_are_credential_state() -> None:
    credential = LocalCredentialRecord(
        credential_id=OTHER_USER_ID,
        tenant_id=TENANT_ID,
        user_id=USER_ID,
        password_hash="encoded-password-hash",
        must_change_password=True,
        password_changed_at=None,
        failed_login_count=3,
        locked_until=NOW + timedelta(minutes=15),
        created_at=NOW,
        updated_at=NOW,
    )

    assert credential.is_locked(NOW)
    assert credential.must_change_password
    assert "must_change_password" not in {role.value for role in RoleKey}


def test_session_hash_value_objects_accept_only_sha256_sized_bytes() -> None:
    assert SessionTokenHash(b"s" * 32).digest == b"s" * 32
    assert CsrfTokenHash(b"c" * 32).digest == b"c" * 32

    with pytest.raises(TypeError, match="must be bytes"):
        SessionTokenHash("raw-session-token")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="exactly 32 bytes"):
        CsrfTokenHash(b"too-short")


def test_session_record_reports_expiration_and_revocation() -> None:
    session = SessionRecord(
        session_id=OTHER_USER_ID,
        tenant_id=TENANT_ID,
        user_id=USER_ID,
        token_hash=SessionTokenHash(b"s" * 32),
        csrf_token_hash=CsrfTokenHash(b"c" * 32),
        authorization_version=1,
        created_at=NOW,
        expires_at=NOW + timedelta(hours=8),
        last_seen_at=NOW,
    )

    assert session.is_active(NOW + timedelta(hours=1))
    assert session.is_expired(NOW + timedelta(hours=8))
    assert not session.is_revoked


def test_identity_timestamps_must_be_timezone_aware() -> None:
    with pytest.raises(ValueError, match="created_at must be timezone-aware"):
        SessionRecord(
            session_id=OTHER_USER_ID,
            tenant_id=TENANT_ID,
            user_id=USER_ID,
            token_hash=SessionTokenHash(b"s" * 32),
            csrf_token_hash=CsrfTokenHash(b"c" * 32),
            authorization_version=1,
            created_at=datetime(2026, 8, 28, 10, 0),
            expires_at=NOW + timedelta(hours=8),
            last_seen_at=NOW,
        )


def test_user_approval_decision_rejects_self_approval() -> None:
    with pytest.raises(ValueError, match="target user cannot approve"):
        UserApprovalDecision(
            decision_id=UUID("00000000-0000-0000-0000-000000000005"),
            tenant_id=TENANT_ID,
            target_user_id=USER_ID,
            requester_user_id=OTHER_USER_ID,
            approver_user_id=USER_ID,
            decision=UserApprovalDecisionType.APPROVED,
            reason="Approved by a different actor.",
            correlation_id="correlation-1",
            decided_at=NOW,
        )

    decision = UserApprovalDecision(
        decision_id=UUID("00000000-0000-0000-0000-000000000006"),
        tenant_id=TENANT_ID,
        target_user_id=USER_ID,
        requester_user_id=OTHER_USER_ID,
        approver_user_id=THIRD_USER_ID,
        decision=UserApprovalDecisionType.REJECTED,
        reason="Insufficient request details.",
        correlation_id="correlation-2",
        decided_at=NOW,
    )
    assert decision.decision is UserApprovalDecisionType.REJECTED


def test_user_approval_outcome_requires_consistent_atomic_records() -> None:
    decision = UserApprovalDecision(
        decision_id=UUID("00000000-0000-0000-0000-000000000007"),
        tenant_id=TENANT_ID,
        target_user_id=USER_ID,
        requester_user_id=OTHER_USER_ID,
        approver_user_id=THIRD_USER_ID,
        decision=UserApprovalDecisionType.APPROVED,
        reason="Approved for synthetic testing.",
        correlation_id="correlation-3",
        decided_at=NOW,
    )
    assignment = RoleAssignment(
        assignment_id=UUID("00000000-0000-0000-0000-000000000008"),
        tenant_id=TENANT_ID,
        user_id=USER_ID,
        role_id=UUID("00000000-0000-0000-0000-000000000009"),
        role_key=RoleKey.EMPLOYEE,
        assigned_by_user_id=THIRD_USER_ID,
        assigned_by_actor_ref="synthetic-approver",
        assignment_correlation_id="correlation-3",
        assigned_at=NOW,
    )

    outcome = UserApprovalOutcome(
        identity=make_identity(AccountStatus.PENDING),
        decision=decision,
        role_assignments=(assignment,),
    )

    assert outcome.identity.status is AccountStatus.PENDING
    assert outcome.role_assignments == (assignment,)

    with pytest.raises(ValueError, match="approved user must remain pending"):
        UserApprovalOutcome(
            identity=make_identity(AccountStatus.ACTIVE),
            decision=decision,
            role_assignments=(),
        )


def test_rejected_approval_outcome_cannot_contain_roles() -> None:
    decision = UserApprovalDecision(
        decision_id=UUID("00000000-0000-0000-0000-000000000012"),
        tenant_id=TENANT_ID,
        target_user_id=USER_ID,
        requester_user_id=OTHER_USER_ID,
        approver_user_id=THIRD_USER_ID,
        decision=UserApprovalDecisionType.REJECTED,
        reason="Rejected for synthetic testing.",
        correlation_id="correlation-4",
        decided_at=NOW,
    )
    assignment = RoleAssignment(
        assignment_id=UUID("00000000-0000-0000-0000-000000000013"),
        tenant_id=TENANT_ID,
        user_id=USER_ID,
        role_id=UUID("00000000-0000-0000-0000-000000000014"),
        role_key=RoleKey.EMPLOYEE,
        assigned_by_user_id=THIRD_USER_ID,
        assigned_by_actor_ref="synthetic-approver",
        assignment_correlation_id="correlation-4",
        assigned_at=NOW,
    )

    with pytest.raises(ValueError, match="rejected user cannot receive"):
        UserApprovalOutcome(
            identity=make_identity(AccountStatus.REJECTED),
            decision=decision,
            role_assignments=(assignment,),
        )
