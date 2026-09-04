"""Framework-independent identity, credential, role, and session records."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID


class AccountStatus(StrEnum):
    """Durable user account states persisted by the identity foundation."""

    PENDING = "pending"
    ACTIVE = "active"
    REJECTED = "rejected"
    DISABLED = "disabled"


class RoleKey(StrEnum):
    """Stable initial role keys seeded by migration 0002."""

    EMPLOYEE = "employee"
    USER_MANAGER = "user_manager"
    KNOWLEDGE_CONTRIBUTOR = "knowledge_contributor"
    KNOWLEDGE_APPROVER = "knowledge_approver"
    SYSTEM_ADMIN = "system_admin"


class PermissionKey(StrEnum):
    """Stable initial permission keys seeded by migration 0002."""

    PROFILE_READ_OWN = "profile.read_own"
    HR_CHAT_USE = "hr_chat.use"
    USER_CREATE = "user.create"
    USER_READ = "user.read"
    USER_UPDATE = "user.update"
    USER_APPROVE = "user.approve"
    USER_DISABLE = "user.disable"
    ROLE_ASSIGN = "role.assign"
    KNOWLEDGE_DOCUMENT_SUBMIT = "knowledge.document.submit"
    KNOWLEDGE_DOCUMENT_REVIEW = "knowledge.document.review"
    KNOWLEDGE_DOCUMENT_APPROVE = "knowledge.document.approve"


class UserApprovalDecisionType(StrEnum):
    """Terminal user approval decisions persisted by migration 0002."""

    APPROVED = "approved"
    REJECTED = "rejected"


def _require_nonblank(value: str, field_name: str) -> None:
    if not value.strip():
        raise ValueError(f"{field_name} must not be blank")


def _require_aware(value: datetime, field_name: str) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{field_name} must be timezone-aware")


@dataclass(frozen=True, slots=True)
class SessionTokenHash:
    """A SHA-256 digest of an opaque session token, never the raw token."""

    digest: bytes

    def __post_init__(self) -> None:
        if not isinstance(self.digest, bytes):
            raise TypeError("session token hash must be bytes")
        if len(self.digest) != 32:
            raise ValueError("session token hash must be exactly 32 bytes")


@dataclass(frozen=True, slots=True)
class CsrfTokenHash:
    """A SHA-256 digest of a CSRF token bound to a server-side session."""

    digest: bytes

    def __post_init__(self) -> None:
        if not isinstance(self.digest, bytes):
            raise TypeError("CSRF token hash must be bytes")
        if len(self.digest) != 32:
            raise ValueError("CSRF token hash must be exactly 32 bytes")


@dataclass(frozen=True, slots=True)
class UserIdentity:
    """One tenant-scoped user identity without credential material."""

    user_id: UUID
    tenant_id: UUID
    tenant_key: str
    department_id: UUID | None
    normalized_email: str
    display_name: str
    status: AccountStatus
    authorization_version: int

    def __post_init__(self) -> None:
        _require_nonblank(self.tenant_key, "tenant_key")
        _require_nonblank(self.normalized_email, "normalized_email")
        _require_nonblank(self.display_name, "display_name")
        if self.normalized_email != self.normalized_email.strip().lower():
            raise ValueError("normalized_email must be trimmed and lowercase")
        if self.authorization_version < 1:
            raise ValueError("authorization_version must be at least 1")

    @property
    def is_active(self) -> bool:
        """Return whether the durable account state permits authentication."""
        return self.status is AccountStatus.ACTIVE


@dataclass(frozen=True, slots=True)
class LocalCredentialRecord:
    """Local credential state containing only an encoded password hash."""

    credential_id: UUID
    tenant_id: UUID
    user_id: UUID
    password_hash: str
    must_change_password: bool
    password_changed_at: datetime | None
    failed_login_count: int
    locked_until: datetime | None
    created_at: datetime
    updated_at: datetime

    def __post_init__(self) -> None:
        _require_nonblank(self.password_hash, "password_hash")
        _require_aware(self.created_at, "created_at")
        _require_aware(self.updated_at, "updated_at")
        if self.password_changed_at is not None:
            _require_aware(self.password_changed_at, "password_changed_at")
        if self.locked_until is not None:
            _require_aware(self.locked_until, "locked_until")
        if self.failed_login_count < 0:
            raise ValueError("failed_login_count must not be negative")
        if not self.must_change_password and self.password_changed_at is None:
            raise ValueError(
                "password_changed_at is required when must_change_password is false"
            )
        if self.updated_at < self.created_at:
            raise ValueError("updated_at must not precede created_at")

    def is_locked(self, at: datetime) -> bool:
        """Return whether the temporary credential lock is active at ``at``."""
        _require_aware(at, "at")
        return self.locked_until is not None and self.locked_until > at


@dataclass(frozen=True, slots=True)
class Principal:
    """Server-resolved authenticated identity and explicit authorization state."""

    identity: UserIdentity
    role_keys: frozenset[RoleKey]
    permission_keys: frozenset[PermissionKey]
    must_change_password: bool

    def __post_init__(self) -> None:
        object.__setattr__(self, "role_keys", frozenset(self.role_keys))
        object.__setattr__(self, "permission_keys", frozenset(self.permission_keys))

    @property
    def user_id(self) -> UUID:
        return self.identity.user_id

    @property
    def tenant_id(self) -> UUID:
        return self.identity.tenant_id

    @property
    def tenant_key(self) -> str:
        return self.identity.tenant_key

    @property
    def department_id(self) -> UUID | None:
        return self.identity.department_id

    @property
    def status(self) -> AccountStatus:
        return self.identity.status

    @property
    def authorization_version(self) -> int:
        return self.identity.authorization_version


@dataclass(frozen=True, slots=True)
class RoleAssignment:
    """One immutable current or historical tenant-scoped role assignment."""

    assignment_id: UUID
    tenant_id: UUID
    user_id: UUID
    role_id: UUID
    role_key: RoleKey
    assigned_by_user_id: UUID | None
    assigned_by_actor_ref: str
    assignment_correlation_id: str
    assigned_at: datetime
    revoked_at: datetime | None = None
    revoked_by_user_id: UUID | None = None
    revoked_by_actor_ref: str | None = None
    revocation_reason: str | None = None
    revocation_correlation_id: str | None = None

    def __post_init__(self) -> None:
        _require_nonblank(self.assigned_by_actor_ref, "assigned_by_actor_ref")
        _require_nonblank(
            self.assignment_correlation_id, "assignment_correlation_id"
        )
        _require_aware(self.assigned_at, "assigned_at")
        revocation_fields = (
            self.revoked_by_user_id,
            self.revoked_by_actor_ref,
            self.revocation_reason,
            self.revocation_correlation_id,
        )
        if self.revoked_at is None:
            if any(value is not None for value in revocation_fields):
                raise ValueError("revocation metadata requires revoked_at")
            return

        _require_aware(self.revoked_at, "revoked_at")
        if self.revoked_at < self.assigned_at:
            raise ValueError("revoked_at must not precede assigned_at")
        if self.revoked_by_actor_ref is None:
            raise ValueError("revoked_by_actor_ref is required for revocation")
        if self.revocation_correlation_id is None:
            raise ValueError("revocation_correlation_id is required for revocation")
        _require_nonblank(self.revoked_by_actor_ref, "revoked_by_actor_ref")
        _require_nonblank(
            self.revocation_correlation_id, "revocation_correlation_id"
        )
        if self.revocation_reason is not None:
            _require_nonblank(self.revocation_reason, "revocation_reason")

    @property
    def is_active(self) -> bool:
        return self.revoked_at is None


@dataclass(frozen=True, slots=True)
class SessionRecord:
    """Opaque server-side session state containing token digests only."""

    session_id: UUID
    tenant_id: UUID
    user_id: UUID
    token_hash: SessionTokenHash
    csrf_token_hash: CsrfTokenHash
    authorization_version: int
    created_at: datetime
    expires_at: datetime
    last_seen_at: datetime
    revoked_at: datetime | None = None
    revocation_reason: str | None = None

    def __post_init__(self) -> None:
        _require_aware(self.created_at, "created_at")
        _require_aware(self.expires_at, "expires_at")
        _require_aware(self.last_seen_at, "last_seen_at")
        if self.revoked_at is not None:
            _require_aware(self.revoked_at, "revoked_at")
        if self.authorization_version < 1:
            raise ValueError("authorization_version must be at least 1")
        if self.expires_at <= self.created_at:
            raise ValueError("expires_at must be later than created_at")
        if self.last_seen_at < self.created_at:
            raise ValueError("last_seen_at must not precede created_at")
        if self.revoked_at is not None and self.revoked_at < self.created_at:
            raise ValueError("revoked_at must not precede created_at")
        if self.revocation_reason is not None:
            if self.revoked_at is None:
                raise ValueError("revocation_reason requires revoked_at")
            _require_nonblank(self.revocation_reason, "revocation_reason")

    @property
    def is_revoked(self) -> bool:
        return self.revoked_at is not None

    def is_expired(self, at: datetime) -> bool:
        _require_aware(at, "at")
        return self.expires_at <= at

    def is_active(self, at: datetime) -> bool:
        return not self.is_revoked and not self.is_expired(at)


@dataclass(frozen=True, slots=True)
class UserApprovalDecision:
    """A terminal, auditable user approval or rejection decision."""

    decision_id: UUID
    tenant_id: UUID
    target_user_id: UUID
    requester_user_id: UUID
    approver_user_id: UUID
    decision: UserApprovalDecisionType
    reason: str
    correlation_id: str
    decided_at: datetime

    def __post_init__(self) -> None:
        _require_nonblank(self.reason, "reason")
        _require_nonblank(self.correlation_id, "correlation_id")
        _require_aware(self.decided_at, "decided_at")
        if self.requester_user_id == self.approver_user_id:
            raise ValueError("requester and approver must be different users")
        if self.target_user_id == self.approver_user_id:
            raise ValueError("target user cannot approve their own account")


@dataclass(frozen=True, slots=True)
class UserApprovalOutcome:
    """Consistent records produced by one atomic pending-user decision."""

    identity: UserIdentity
    decision: UserApprovalDecision
    role_assignments: tuple[RoleAssignment, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "role_assignments", tuple(self.role_assignments))
        if self.identity.tenant_id != self.decision.tenant_id:
            raise ValueError("approval outcome records must share a tenant")
        if self.identity.user_id != self.decision.target_user_id:
            raise ValueError("approval outcome must describe the target user")

        if self.decision.decision is UserApprovalDecisionType.APPROVED:
            if self.identity.status is not AccountStatus.PENDING:
                raise ValueError("an approved user must remain pending activation")
        elif self.identity.status is not AccountStatus.REJECTED:
            raise ValueError("a rejected user must have rejected status")

        for assignment in self.role_assignments:
            if (
                assignment.tenant_id != self.identity.tenant_id
                or assignment.user_id != self.identity.user_id
            ):
                raise ValueError("approval role assignments must target the user")
            if not assignment.is_active:
                raise ValueError("approval role assignments must be active")

        if (
            self.decision.decision is UserApprovalDecisionType.REJECTED
            and self.role_assignments
        ):
            raise ValueError("a rejected user cannot receive role assignments")
