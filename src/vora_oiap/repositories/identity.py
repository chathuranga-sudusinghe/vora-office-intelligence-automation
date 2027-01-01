"""Identity and RBAC persistence contracts without database details."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Protocol
from uuid import UUID

from vora_oiap.domain.identity import (
    AccountStatus,
    LocalCredentialRecord,
    Principal,
    RoleAssignment,
    RoleKey,
    UserApprovalDecisionType,
    UserApprovalOutcome,
    UserIdentity,
)


class IdentityRepository(Protocol):
    """Tenant-scoped user, credential, approval, and role operations."""

    def get_user_by_id(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
    ) -> UserIdentity | None: ...

    def get_user_by_normalized_email(
        self,
        *,
        tenant_id: UUID,
        normalized_email: str,
    ) -> UserIdentity | None:
        """Return the user only while the tenant is active."""
        ...

    def get_user_with_roles_permissions(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
    ) -> Principal | None:
        """Return the principal only while the tenant is active."""
        ...

    def create_pending_user(
        self,
        *,
        tenant_id: UUID,
        department_id: UUID | None,
        email: str,
        normalized_email: str,
        display_name: str,
        created_by_user_id: UUID | None,
        created_by_actor_ref: str,
        correlation_id: str,
    ) -> UserIdentity: ...

    def update_account_status(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        status: AccountStatus,
    ) -> UserIdentity: ...

    def increment_authorization_version(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
    ) -> UserIdentity: ...

    def get_local_credential(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        for_update: bool = False,
    ) -> LocalCredentialRecord | None:
        """Return the credential, locked until the transaction ends if requested."""
        ...

    def create_or_update_local_credential(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        password_hash: str,
        must_change_password: bool,
        password_changed_at: datetime | None,
    ) -> LocalCredentialRecord:
        """Persist only an encoded password hash, never a plaintext password."""
        ...

    def record_failed_login(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        attempted_at: datetime,
        lockout_threshold: int,
        lockout_until: datetime,
    ) -> LocalCredentialRecord:
        """Increment atomically and lock when the resulting count reaches threshold.

        When an earlier lock ended by ``attempted_at``, counting restarts at one.
        The caller owns both policy values. Implementations only apply them to
        the row transition and return the resulting credential state.
        """
        ...

    def clear_failed_login_state(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
    ) -> LocalCredentialRecord:
        """Atomically reset the failed count to zero and clear ``locked_until``."""
        ...

    def decide_pending_user(
        self,
        *,
        tenant_id: UUID,
        target_user_id: UUID,
        requester_user_id: UUID,
        approver_user_id: UUID,
        approver_actor_ref: str,
        decision: UserApprovalDecisionType,
        reason: str,
        correlation_id: str,
        approved_role_keys: Sequence[RoleKey],
    ) -> UserApprovalOutcome:
        """Persist one pending-user decision and its effects atomically.

        The implementation must lock and require the target to be pending, then
        persist the terminal decision, retain ``pending`` after approval or
        transition to ``rejected``, and create role assignments only for approval.
        Every write must commit or roll back together. The service remains
        responsible for permission and scope checks, separation of duties, and
        selecting any approved roles.
        """
        ...

    def assign_role(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        role_key: RoleKey,
        assigned_by_user_id: UUID | None,
        assigned_by_actor_ref: str,
        correlation_id: str,
    ) -> RoleAssignment: ...

    def revoke_role(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        role_key: RoleKey,
        revoked_by_user_id: UUID | None,
        revoked_by_actor_ref: str,
        reason: str | None,
        correlation_id: str,
    ) -> RoleAssignment: ...

    def list_active_role_assignments(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
    ) -> Sequence[RoleAssignment]: ...
