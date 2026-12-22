from uuid import UUID

import pytest

from vora_oiap.domain.authorization import (
    AccessContext,
    FirstLoginAction,
    PermissionDecisionReason,
    can_perform_first_login_action,
    evaluate_permission,
    has_permission,
    is_active_account,
    is_restricted_first_login,
)
from vora_oiap.domain.identity import (
    AccountStatus,
    PermissionKey,
    Principal,
    RoleKey,
    UserIdentity,
)


def make_principal(
    *,
    status: AccountStatus = AccountStatus.ACTIVE,
    roles: frozenset[RoleKey] = frozenset(),
    permissions: frozenset[PermissionKey] = frozenset(),
    must_change_password: bool = False,
) -> Principal:
    identity = UserIdentity(
        user_id=UUID("00000000-0000-0000-0000-000000000010"),
        tenant_id=UUID("00000000-0000-0000-0000-000000000011"),
        tenant_key="tenant-synthetic",
        department_id=None,
        normalized_email="user@example.test",
        display_name="Synthetic User",
        status=status,
        authorization_version=2,
    )
    return Principal(
        identity=identity,
        role_keys=roles,
        permission_keys=permissions,
        must_change_password=must_change_password,
    )


def test_explicit_permission_is_allowed_for_active_unrestricted_principal() -> None:
    context = AccessContext.from_principal(
        make_principal(permissions=frozenset({PermissionKey.HR_CHAT_USE}))
    )

    assert has_permission(context, PermissionKey.HR_CHAT_USE)
    assert evaluate_permission(context, PermissionKey.HR_CHAT_USE).allowed
    assert (
        evaluate_permission(context, PermissionKey.HR_CHAT_USE).reason
        is PermissionDecisionReason.ALLOWED
    )


def test_missing_or_unknown_permission_denies_by_default() -> None:
    context = AccessContext.from_principal(make_principal())

    assert not has_permission(context, PermissionKey.HR_CHAT_USE)
    assert not has_permission(context, "unknown.permission")
    assert not has_permission(context, "")
    assert (
        evaluate_permission(context, PermissionKey.HR_CHAT_USE).reason
        is PermissionDecisionReason.PERMISSION_MISSING
    )


@pytest.mark.parametrize(
    "status",
    [AccountStatus.PENDING, AccountStatus.REJECTED, AccountStatus.DISABLED],
)
def test_inactive_account_denies_even_explicit_permission(
    status: AccountStatus,
) -> None:
    principal = make_principal(
        status=status,
        permissions=frozenset({PermissionKey.HR_CHAT_USE}),
    )
    decision = evaluate_permission(
        AccessContext.from_principal(principal),
        PermissionKey.HR_CHAT_USE,
    )

    assert not is_active_account(principal)
    assert not decision.allowed
    assert decision.reason is PermissionDecisionReason.INACTIVE_ACCOUNT


def test_restricted_first_login_denies_normal_permissions() -> None:
    principal = make_principal(
        permissions=frozenset({PermissionKey.HR_CHAT_USE}),
        must_change_password=True,
    )
    decision = evaluate_permission(
        AccessContext.from_principal(principal),
        PermissionKey.HR_CHAT_USE,
    )

    assert is_restricted_first_login(principal)
    assert not decision.allowed
    assert decision.reason is PermissionDecisionReason.PASSWORD_CHANGE_REQUIRED


@pytest.mark.parametrize("action", list(FirstLoginAction))
def test_restricted_first_login_allows_only_recovery_actions(
    action: FirstLoginAction,
) -> None:
    principal = make_principal(must_change_password=True)

    assert can_perform_first_login_action(principal, action)
    assert not can_perform_first_login_action(principal, "hr_chat.use")


def test_normal_session_does_not_use_restricted_first_login_allowlist() -> None:
    principal = make_principal(must_change_password=False)

    assert not can_perform_first_login_action(
        principal,
        FirstLoginAction.CHANGE_PASSWORD,
    )


def test_system_admin_role_does_not_imply_hr_knowledge_permission() -> None:
    context = AccessContext.from_principal(
        make_principal(roles=frozenset({RoleKey.SYSTEM_ADMIN}))
    )

    assert RoleKey.SYSTEM_ADMIN in context.role_keys
    assert not has_permission(context, PermissionKey.HR_CHAT_USE)
    assert not evaluate_permission(context, PermissionKey.HR_CHAT_USE).allowed
