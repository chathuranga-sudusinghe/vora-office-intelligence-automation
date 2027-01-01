from inspect import signature
from typing import get_type_hints

from vora_oiap.domain.identity import (
    CsrfTokenHash,
    LocalCredentialRecord,
    SessionRecord,
    SessionTokenHash,
    UserApprovalOutcome,
)
from vora_oiap.repositories.identity import IdentityRepository
from vora_oiap.repositories.sessions import SessionRepository


def test_repository_contracts_are_importable_protocols() -> None:
    assert IdentityRepository._is_protocol
    assert SessionRepository._is_protocol


def test_identity_operations_keep_tenant_scope_explicit() -> None:
    tenant_scoped_methods = {
        "get_user_by_id",
        "get_user_by_normalized_email",
        "get_user_with_roles_permissions",
        "create_pending_user",
        "update_account_status",
        "increment_authorization_version",
        "get_local_credential",
        "create_or_update_local_credential",
        "record_failed_login",
        "clear_failed_login_state",
        "decide_pending_user",
        "assign_role",
        "revoke_role",
        "list_active_role_assignments",
    }

    for method_name in tenant_scoped_methods:
        method = getattr(IdentityRepository, method_name)
        assert "tenant_id" in signature(method).parameters


def test_credential_authentication_state_operations_are_explicit() -> None:
    failed_login = signature(IdentityRepository.record_failed_login).parameters
    clear_state = signature(IdentityRepository.clear_failed_login_state).parameters
    failed_hints = get_type_hints(IdentityRepository.record_failed_login)
    clear_hints = get_type_hints(IdentityRepository.clear_failed_login_state)

    assert {
        "tenant_id",
        "user_id",
        "attempted_at",
        "lockout_threshold",
        "lockout_until",
    } <= set(failed_login)
    assert "failed_login_count" not in failed_login
    assert "locked_until" not in failed_login
    assert {"tenant_id", "user_id"} <= set(clear_state)
    assert failed_hints["return"] is LocalCredentialRecord
    assert clear_hints["return"] is LocalCredentialRecord


def test_row_locks_are_explicit_and_off_by_default() -> None:
    for method in (
        IdentityRepository.get_local_credential,
        SessionRepository.get_session_by_token_hash,
    ):
        assert signature(method).parameters["for_update"].default is False


def test_pending_user_decision_has_one_explicit_atomic_boundary() -> None:
    parameters = signature(IdentityRepository.decide_pending_user).parameters
    hints = get_type_hints(IdentityRepository.decide_pending_user)

    assert {
        "tenant_id",
        "target_user_id",
        "requester_user_id",
        "approver_user_id",
        "approver_actor_ref",
        "decision",
        "reason",
        "correlation_id",
        "approved_role_keys",
    } <= set(parameters)
    assert hints["return"] is UserApprovalOutcome
    assert not hasattr(IdentityRepository, "record_user_approval_decision")


def test_session_repository_boundary_uses_hash_value_objects() -> None:
    create_hints = get_type_hints(SessionRepository.create_session)
    lookup_hints = get_type_hints(SessionRepository.get_session_by_token_hash)
    rotate_hints = get_type_hints(SessionRepository.rotate_csrf_token)

    assert create_hints["token_hash"] is SessionTokenHash
    assert create_hints["csrf_token_hash"] is CsrfTokenHash
    assert lookup_hints["token_hash"] is SessionTokenHash
    assert rotate_hints["csrf_token_hash"] is CsrfTokenHash
    activity_hints = get_type_hints(SessionRepository.update_last_seen)
    assert activity_hints["return"] == SessionRecord | None
    assert "raw_token" not in signature(SessionRepository.rotate_csrf_token).parameters
    assert "raw_token" not in signature(SessionRepository.create_session).parameters
    assert "raw_token" not in signature(SessionRepository.get_session_by_token_hash).parameters


def test_session_mutations_are_tenant_scoped() -> None:
    for method_name in (
        "create_session",
        "rotate_csrf_token",
        "update_last_seen",
        "revoke_session",
        "revoke_all_user_sessions",
    ):
        assert "tenant_id" in signature(getattr(SessionRepository, method_name)).parameters

    assert "tenant_id" not in signature(SessionRepository.get_session_by_token_hash).parameters
    assert "expired_before" in signature(SessionRepository.delete_expired_sessions).parameters
