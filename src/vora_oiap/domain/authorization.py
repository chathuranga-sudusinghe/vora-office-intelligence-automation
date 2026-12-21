"""Deterministic, framework-independent identity authorization helpers."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from vora_oiap.domain.identity import (
    AccountStatus,
    PermissionKey,
    Principal,
    RoleKey,
)


class PermissionDecisionReason(StrEnum):
    """Stable reasons for an explicit permission decision."""

    ALLOWED = "allowed"
    INACTIVE_ACCOUNT = "inactive_account"
    PASSWORD_CHANGE_REQUIRED = "password_change_required"
    PERMISSION_MISSING = "permission_missing"


class FirstLoginAction(StrEnum):
    """Actions allowed while an active user must change their password."""

    READ_CURRENT_SESSION = "session.read_current"
    CHANGE_PASSWORD = "password.change"
    LOGOUT = "session.logout"


@dataclass(frozen=True, slots=True)
class AccessContext:
    """Server-derived identity context used by authorization services."""

    user_id: UUID
    tenant_id: UUID
    tenant_key: str
    department_id: UUID | None
    role_keys: frozenset[RoleKey]
    permission_keys: frozenset[PermissionKey]
    account_status: AccountStatus
    must_change_password: bool
    authorization_version: int

    @classmethod
    def from_principal(cls, principal: Principal) -> AccessContext:
        return cls(
            user_id=principal.user_id,
            tenant_id=principal.tenant_id,
            tenant_key=principal.tenant_key,
            department_id=principal.department_id,
            role_keys=principal.role_keys,
            permission_keys=principal.permission_keys,
            account_status=principal.status,
            must_change_password=principal.must_change_password,
            authorization_version=principal.authorization_version,
        )


@dataclass(frozen=True, slots=True)
class PermissionDecision:
    """One deterministic allow or deny result with a stable reason."""

    allowed: bool
    reason: PermissionDecisionReason


def is_active_account(principal: Principal) -> bool:
    """Return whether the principal has the only normally usable account state."""
    return principal.status is AccountStatus.ACTIVE


def is_restricted_first_login(principal: Principal) -> bool:
    """Return whether normal capabilities are blocked pending password change."""
    return is_active_account(principal) and principal.must_change_password


def has_permission(context: AccessContext, permission: PermissionKey | str) -> bool:
    """Check explicit permission membership without inferring grants from roles."""
    if not str(permission).strip():
        return False
    return permission in context.permission_keys


def evaluate_permission(
    context: AccessContext,
    permission: PermissionKey | str,
) -> PermissionDecision:
    """Evaluate normal application access, denying on every unmet condition."""
    if context.account_status is not AccountStatus.ACTIVE:
        return PermissionDecision(False, PermissionDecisionReason.INACTIVE_ACCOUNT)
    if context.must_change_password:
        return PermissionDecision(
            False,
            PermissionDecisionReason.PASSWORD_CHANGE_REQUIRED,
        )
    if not has_permission(context, permission):
        return PermissionDecision(False, PermissionDecisionReason.PERMISSION_MISSING)
    return PermissionDecision(True, PermissionDecisionReason.ALLOWED)


def can_perform_first_login_action(
    principal: Principal,
    action: FirstLoginAction | str,
) -> bool:
    """Allow only the three ADR-approved actions during restricted first login."""
    if not is_restricted_first_login(principal):
        return False
    return action in frozenset(FirstLoginAction)
