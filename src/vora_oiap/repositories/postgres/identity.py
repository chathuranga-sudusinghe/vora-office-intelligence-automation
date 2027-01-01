"""PostgreSQL implementation of tenant-scoped identity and RBAC persistence."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any, cast
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.engine import CursorResult, RowMapping
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from vora_oiap.domain.identity import (
    AccountStatus,
    LocalCredentialRecord,
    PermissionKey,
    Principal,
    RoleAssignment,
    RoleKey,
    UserApprovalDecision,
    UserApprovalDecisionType,
    UserApprovalOutcome,
    UserIdentity,
)


class IdentityRecordNotFoundError(LookupError):
    """Raised when a tenant-scoped identity record is unavailable."""


class IdentityConflictError(ValueError):
    """Raised when an identity write conflicts with persisted state."""


class InvalidIdentityTransitionError(ValueError):
    """Raised when an identity lifecycle precondition is not satisfied."""


_USER_SELECT = """
    SELECT
        u.id,
        u.tenant_id,
        t.tenant_key,
        u.department_id,
        u.normalized_email,
        u.display_name,
        u.status,
        u.authorization_version
    FROM users AS u
    JOIN tenants AS t ON t.id = u.tenant_id
"""

_CREDENTIAL_SELECT = """
    SELECT
        id,
        tenant_id,
        user_id,
        password_hash,
        must_change_password,
        password_changed_at,
        failed_login_count,
        locked_until,
        created_at,
        updated_at
    FROM user_credentials
"""

_ASSIGNMENT_SELECT = """
    SELECT
        ura.id,
        ura.tenant_id,
        ura.user_id,
        ura.role_id,
        r.role_key,
        ura.assigned_by_user_id,
        ura.assigned_by_actor_ref,
        ura.assignment_correlation_id,
        ura.assigned_at,
        ura.revoked_at,
        ura.revoked_by_user_id,
        ura.revoked_by_actor_ref,
        ura.revocation_reason,
        ura.revocation_correlation_id
    FROM user_role_assignments AS ura
    JOIN roles AS r ON r.id = ura.role_id
"""


class PostgresIdentityRepository:
    """Persist identities without committing the caller-owned transaction."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_user_by_id(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
    ) -> UserIdentity | None:
        row = (
            self._session.execute(
                text(f"{_USER_SELECT} WHERE u.tenant_id = :tenant_id AND u.id = :user_id"),
                {"tenant_id": tenant_id, "user_id": user_id},
            )
            .mappings()
            .one_or_none()
        )
        return None if row is None else self._to_user_identity(row)

    def get_user_by_normalized_email(
        self,
        *,
        tenant_id: UUID,
        normalized_email: str,
    ) -> UserIdentity | None:
        row = (
            self._session.execute(
                text(
                    f"{_USER_SELECT} "
                    "WHERE u.tenant_id = :tenant_id "
                    "AND u.normalized_email = :normalized_email "
                    "AND t.status = 'active'"
                ),
                {"tenant_id": tenant_id, "normalized_email": normalized_email},
            )
            .mappings()
            .one_or_none()
        )
        return None if row is None else self._to_user_identity(row)

    def get_user_with_roles_permissions(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
    ) -> Principal | None:
        row = (
            self._session.execute(
                text(
                    """
                SELECT
                    u.id,
                    u.tenant_id,
                    t.tenant_key,
                    u.department_id,
                    u.normalized_email,
                    u.display_name,
                    u.status,
                    u.authorization_version,
                    uc.must_change_password
                FROM users AS u
                JOIN tenants AS t ON t.id = u.tenant_id
                LEFT JOIN user_credentials AS uc
                    ON uc.tenant_id = u.tenant_id AND uc.user_id = u.id
                WHERE u.tenant_id = :tenant_id
                  AND u.id = :user_id
                  AND t.status = 'active'
                """
                ),
                {"tenant_id": tenant_id, "user_id": user_id},
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            return None

        role_rows = (
            self._session.execute(
                text(
                    """
                SELECT r.role_key
                FROM user_role_assignments AS ura
                JOIN roles AS r ON r.id = ura.role_id
                WHERE ura.tenant_id = :tenant_id
                  AND ura.user_id = :user_id
                  AND ura.revoked_at IS NULL
                ORDER BY r.role_key
                """
                ),
                {"tenant_id": tenant_id, "user_id": user_id},
            )
            .scalars()
            .all()
        )
        permission_rows = (
            self._session.execute(
                text(
                    """
                SELECT DISTINCT p.permission_key
                FROM user_role_assignments AS ura
                JOIN role_permissions AS rp ON rp.role_id = ura.role_id
                JOIN permissions AS p ON p.id = rp.permission_id
                WHERE ura.tenant_id = :tenant_id
                  AND ura.user_id = :user_id
                  AND ura.revoked_at IS NULL
                ORDER BY p.permission_key
                """
                ),
                {"tenant_id": tenant_id, "user_id": user_id},
            )
            .scalars()
            .all()
        )

        return Principal(
            identity=self._to_user_identity(row),
            role_keys=frozenset(RoleKey(cast(str, value)) for value in role_rows),
            permission_keys=frozenset(PermissionKey(cast(str, value)) for value in permission_rows),
            must_change_password=bool(row["must_change_password"]),
        )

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
    ) -> UserIdentity:
        user_id = uuid4()
        try:
            self._session.execute(
                text(
                    """
                    INSERT INTO users (
                        id,
                        tenant_id,
                        department_id,
                        email,
                        normalized_email,
                        display_name,
                        status,
                        created_by_user_id,
                        created_by_actor_ref,
                        creation_correlation_id
                    )
                    VALUES (
                        :id,
                        :tenant_id,
                        :department_id,
                        :email,
                        :normalized_email,
                        :display_name,
                        'pending',
                        :created_by_user_id,
                        :created_by_actor_ref,
                        :correlation_id
                    )
                    """
                ),
                {
                    "id": user_id,
                    "tenant_id": tenant_id,
                    "department_id": department_id,
                    "email": email,
                    "normalized_email": normalized_email,
                    "display_name": display_name,
                    "created_by_user_id": created_by_user_id,
                    "created_by_actor_ref": created_by_actor_ref,
                    "correlation_id": correlation_id,
                },
            )
        except IntegrityError:
            raise IdentityConflictError("Pending user could not be created") from None

        user = self.get_user_by_id(tenant_id=tenant_id, user_id=user_id)
        if user is None:  # pragma: no cover - defensive against database anomalies
            raise IdentityRecordNotFoundError("Identity record is unavailable")
        return user

    def update_account_status(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        status: AccountStatus,
    ) -> UserIdentity:
        result = cast(
            CursorResult[Any],
            self._session.execute(
                text(
                    """
                    UPDATE users
                    SET status = :status, updated_at = CURRENT_TIMESTAMP
                    WHERE tenant_id = :tenant_id AND id = :user_id
                    """
                ),
                {"tenant_id": tenant_id, "user_id": user_id, "status": status.value},
            ),
        )
        if result.rowcount != 1:
            raise IdentityRecordNotFoundError("Identity record is unavailable")
        return self._require_user(tenant_id=tenant_id, user_id=user_id)

    def increment_authorization_version(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
    ) -> UserIdentity:
        result = cast(
            CursorResult[Any],
            self._session.execute(
                text(
                    """
                    UPDATE users
                    SET authorization_version = authorization_version + 1,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE tenant_id = :tenant_id AND id = :user_id
                    """
                ),
                {"tenant_id": tenant_id, "user_id": user_id},
            ),
        )
        if result.rowcount != 1:
            raise IdentityRecordNotFoundError("Identity record is unavailable")
        return self._require_user(tenant_id=tenant_id, user_id=user_id)

    def get_local_credential(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        for_update: bool = False,
    ) -> LocalCredentialRecord | None:
        row_lock = " FOR UPDATE" if for_update else ""
        row = (
            self._session.execute(
                text(
                    f"{_CREDENTIAL_SELECT} "
                    f"WHERE tenant_id = :tenant_id AND user_id = :user_id{row_lock}"
                ),
                {"tenant_id": tenant_id, "user_id": user_id},
            )
            .mappings()
            .one_or_none()
        )
        return None if row is None else self._to_credential_record(row)

    def create_or_update_local_credential(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        password_hash: str,
        must_change_password: bool,
        password_changed_at: datetime | None,
    ) -> LocalCredentialRecord:
        self._require_user(tenant_id=tenant_id, user_id=user_id)
        existing = self.get_local_credential(tenant_id=tenant_id, user_id=user_id)
        try:
            if existing is None:
                self._session.execute(
                    text(
                        """
                        INSERT INTO user_credentials (
                            id,
                            tenant_id,
                            user_id,
                            password_hash,
                            must_change_password,
                            password_changed_at
                        )
                        VALUES (
                            :id,
                            :tenant_id,
                            :user_id,
                            :password_hash,
                            :must_change_password,
                            :password_changed_at
                        )
                        """
                    ),
                    {
                        "id": uuid4(),
                        "tenant_id": tenant_id,
                        "user_id": user_id,
                        "password_hash": password_hash,
                        "must_change_password": must_change_password,
                        "password_changed_at": password_changed_at,
                    },
                )
            else:
                self._session.execute(
                    text(
                        """
                        UPDATE user_credentials
                        SET password_hash = :password_hash,
                            must_change_password = :must_change_password,
                            password_changed_at = :password_changed_at,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE tenant_id = :tenant_id AND user_id = :user_id
                        """
                    ),
                    {
                        "tenant_id": tenant_id,
                        "user_id": user_id,
                        "password_hash": password_hash,
                        "must_change_password": must_change_password,
                        "password_changed_at": password_changed_at,
                    },
                )
        except IntegrityError:
            raise IdentityConflictError("Credential state could not be persisted") from None

        return self._require_credential(tenant_id=tenant_id, user_id=user_id)

    def record_failed_login(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        attempted_at: datetime,
        lockout_threshold: int,
        lockout_until: datetime,
    ) -> LocalCredentialRecord:
        if lockout_threshold < 1:
            raise ValueError("lockout_threshold must be at least 1")
        row = (
            self._session.execute(
                text(
                    """
                UPDATE user_credentials
                SET failed_login_count = CASE
                        WHEN locked_until <= :attempted_at THEN 1
                        ELSE failed_login_count + 1
                    END,
                    locked_until = CASE
                        WHEN CASE
                            WHEN locked_until <= :attempted_at THEN 1
                            ELSE failed_login_count + 1
                        END >= :lockout_threshold
                        THEN GREATEST(
                            COALESCE(locked_until, :lockout_until),
                            :lockout_until
                        )
                        WHEN locked_until <= :attempted_at THEN NULL
                        ELSE locked_until
                    END,
                    updated_at = CURRENT_TIMESTAMP
                WHERE tenant_id = :tenant_id AND user_id = :user_id
                RETURNING
                    id,
                    tenant_id,
                    user_id,
                    password_hash,
                    must_change_password,
                    password_changed_at,
                    failed_login_count,
                    locked_until,
                    created_at,
                    updated_at
                """
                ),
                {
                    "tenant_id": tenant_id,
                    "user_id": user_id,
                    "attempted_at": attempted_at,
                    "lockout_threshold": lockout_threshold,
                    "lockout_until": lockout_until,
                },
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            raise IdentityRecordNotFoundError("Credential record is unavailable")
        return self._to_credential_record(row)

    def clear_failed_login_state(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
    ) -> LocalCredentialRecord:
        result = cast(
            CursorResult[Any],
            self._session.execute(
                text(
                    """
                    UPDATE user_credentials
                    SET failed_login_count = 0,
                        locked_until = NULL,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE tenant_id = :tenant_id AND user_id = :user_id
                    """
                ),
                {"tenant_id": tenant_id, "user_id": user_id},
            ),
        )
        if result.rowcount != 1:
            raise IdentityRecordNotFoundError("Credential record is unavailable")
        return self._require_credential(tenant_id=tenant_id, user_id=user_id)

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
        role_keys = tuple(approved_role_keys)
        if len(set(role_keys)) != len(role_keys):
            raise IdentityConflictError("Approved roles must be unique")
        if decision is UserApprovalDecisionType.REJECTED and role_keys:
            raise InvalidIdentityTransitionError("Rejected users cannot receive role assignments")

        try:
            with self._session.begin_nested():
                target_row = (
                    self._session.execute(
                        text(
                            f"{_USER_SELECT} "
                            "WHERE u.tenant_id = :tenant_id AND u.id = :user_id "
                            "FOR UPDATE OF u"
                        ),
                        {"tenant_id": tenant_id, "user_id": target_user_id},
                    )
                    .mappings()
                    .one_or_none()
                )
                if target_row is None:
                    raise IdentityRecordNotFoundError("Identity record is unavailable")
                if target_row["status"] != AccountStatus.PENDING.value:
                    raise InvalidIdentityTransitionError(
                        "Only a pending user can receive a terminal decision"
                    )
                decision_exists = self._session.execute(
                    text(
                        """
                        SELECT 1 FROM user_approval_decisions
                        WHERE tenant_id = :tenant_id
                          AND target_user_id = :target_user_id
                        """
                    ),
                    {
                        "tenant_id": tenant_id,
                        "target_user_id": target_user_id,
                    },
                ).scalar_one_or_none()
                if decision_exists is not None:
                    raise InvalidIdentityTransitionError(
                        "User has already received a terminal decision"
                    )

                decision_row = (
                    self._session.execute(
                        text(
                            """
                        INSERT INTO user_approval_decisions (
                            id,
                            tenant_id,
                            target_user_id,
                            requester_user_id,
                            approver_user_id,
                            decision,
                            reason,
                            correlation_id
                        )
                        VALUES (
                            :id,
                            :tenant_id,
                            :target_user_id,
                            :requester_user_id,
                            :approver_user_id,
                            :decision,
                            :reason,
                            :correlation_id
                        )
                        RETURNING *
                        """
                        ),
                        {
                            "id": uuid4(),
                            "tenant_id": tenant_id,
                            "target_user_id": target_user_id,
                            "requester_user_id": requester_user_id,
                            "approver_user_id": approver_user_id,
                            "decision": decision.value,
                            "reason": reason,
                            "correlation_id": correlation_id,
                        },
                    )
                    .mappings()
                    .one()
                )

                new_status = (
                    AccountStatus.PENDING
                    if decision is UserApprovalDecisionType.APPROVED
                    else AccountStatus.REJECTED
                )
                self._session.execute(
                    text(
                        """
                        UPDATE users
                        SET status = :status, updated_at = CURRENT_TIMESTAMP
                        WHERE tenant_id = :tenant_id AND id = :user_id
                        """
                    ),
                    {
                        "status": new_status.value,
                        "tenant_id": tenant_id,
                        "user_id": target_user_id,
                    },
                )

                assignments = tuple(
                    self._insert_role_assignment(
                        tenant_id=tenant_id,
                        user_id=target_user_id,
                        role_key=role_key,
                        assigned_by_user_id=approver_user_id,
                        assigned_by_actor_ref=approver_actor_ref,
                        correlation_id=correlation_id,
                    )
                    for role_key in role_keys
                )
                identity = self._require_user(
                    tenant_id=tenant_id,
                    user_id=target_user_id,
                )
                outcome = UserApprovalOutcome(
                    identity=identity,
                    decision=self._to_approval_decision(decision_row),
                    role_assignments=assignments,
                )
        except IntegrityError:
            raise IdentityConflictError("Pending user decision could not be persisted") from None

        return outcome

    def assign_role(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        role_key: RoleKey,
        assigned_by_user_id: UUID | None,
        assigned_by_actor_ref: str,
        correlation_id: str,
    ) -> RoleAssignment:
        self._require_user(tenant_id=tenant_id, user_id=user_id)
        try:
            return self._insert_role_assignment(
                tenant_id=tenant_id,
                user_id=user_id,
                role_key=role_key,
                assigned_by_user_id=assigned_by_user_id,
                assigned_by_actor_ref=assigned_by_actor_ref,
                correlation_id=correlation_id,
            )
        except IntegrityError:
            raise IdentityConflictError("Role assignment could not be persisted") from None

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
    ) -> RoleAssignment:
        row = (
            self._session.execute(
                text(
                    f"{_ASSIGNMENT_SELECT} "
                    "WHERE ura.tenant_id = :tenant_id "
                    "AND ura.user_id = :user_id "
                    "AND r.role_key = :role_key "
                    "AND ura.revoked_at IS NULL "
                    "FOR UPDATE OF ura"
                ),
                {
                    "tenant_id": tenant_id,
                    "user_id": user_id,
                    "role_key": role_key.value,
                },
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            raise IdentityRecordNotFoundError("Active role assignment is unavailable")

        try:
            self._session.execute(
                text(
                    """
                    UPDATE user_role_assignments
                    SET revoked_at = CURRENT_TIMESTAMP,
                        revoked_by_user_id = :revoked_by_user_id,
                        revoked_by_actor_ref = :revoked_by_actor_ref,
                        revocation_reason = :reason,
                        revocation_correlation_id = :correlation_id
                    WHERE tenant_id = :tenant_id AND id = :assignment_id
                    """
                ),
                {
                    "revoked_by_user_id": revoked_by_user_id,
                    "revoked_by_actor_ref": revoked_by_actor_ref,
                    "reason": reason,
                    "correlation_id": correlation_id,
                    "tenant_id": tenant_id,
                    "assignment_id": cast(UUID, row["id"]),
                },
            )
        except IntegrityError:
            raise IdentityConflictError("Role revocation could not be persisted") from None
        return self._require_assignment(
            tenant_id=tenant_id,
            assignment_id=cast(UUID, row["id"]),
        )

    def list_active_role_assignments(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
    ) -> tuple[RoleAssignment, ...]:
        rows = (
            self._session.execute(
                text(
                    f"{_ASSIGNMENT_SELECT} "
                    "WHERE ura.tenant_id = :tenant_id "
                    "AND ura.user_id = :user_id "
                    "AND ura.revoked_at IS NULL "
                    "ORDER BY ura.assigned_at, ura.id"
                ),
                {"tenant_id": tenant_id, "user_id": user_id},
            )
            .mappings()
            .all()
        )
        return tuple(self._to_role_assignment(row) for row in rows)

    def _insert_role_assignment(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        role_key: RoleKey,
        assigned_by_user_id: UUID | None,
        assigned_by_actor_ref: str,
        correlation_id: str,
    ) -> RoleAssignment:
        role_id = self._session.scalar(
            text("SELECT id FROM roles WHERE role_key = :role_key"),
            {"role_key": role_key.value},
        )
        if role_id is None:
            raise IdentityRecordNotFoundError("Role is unavailable")

        assignment_id = uuid4()
        self._session.execute(
            text(
                """
                INSERT INTO user_role_assignments (
                    id,
                    tenant_id,
                    user_id,
                    role_id,
                    assigned_by_user_id,
                    assigned_by_actor_ref,
                    assignment_correlation_id
                )
                VALUES (
                    :id,
                    :tenant_id,
                    :user_id,
                    :role_id,
                    :assigned_by_user_id,
                    :assigned_by_actor_ref,
                    :correlation_id
                )
                """
            ),
            {
                "id": assignment_id,
                "tenant_id": tenant_id,
                "user_id": user_id,
                "role_id": cast(UUID, role_id),
                "assigned_by_user_id": assigned_by_user_id,
                "assigned_by_actor_ref": assigned_by_actor_ref,
                "correlation_id": correlation_id,
            },
        )
        return self._require_assignment(
            tenant_id=tenant_id,
            assignment_id=assignment_id,
        )

    def _require_user(self, *, tenant_id: UUID, user_id: UUID) -> UserIdentity:
        user = self.get_user_by_id(tenant_id=tenant_id, user_id=user_id)
        if user is None:
            raise IdentityRecordNotFoundError("Identity record is unavailable")
        return user

    def _require_credential(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
    ) -> LocalCredentialRecord:
        credential = self.get_local_credential(tenant_id=tenant_id, user_id=user_id)
        if credential is None:
            raise IdentityRecordNotFoundError("Credential record is unavailable")
        return credential

    def _require_assignment(
        self,
        *,
        tenant_id: UUID,
        assignment_id: UUID,
    ) -> RoleAssignment:
        row = (
            self._session.execute(
                text(
                    f"{_ASSIGNMENT_SELECT} "
                    "WHERE ura.tenant_id = :tenant_id AND ura.id = :assignment_id"
                ),
                {"tenant_id": tenant_id, "assignment_id": assignment_id},
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            raise IdentityRecordNotFoundError("Role assignment is unavailable")
        return self._to_role_assignment(row)

    @staticmethod
    def _to_user_identity(row: Mapping[str, Any] | RowMapping) -> UserIdentity:
        return UserIdentity(
            user_id=cast(UUID, row["id"]),
            tenant_id=cast(UUID, row["tenant_id"]),
            tenant_key=cast(str, row["tenant_key"]),
            department_id=cast(UUID | None, row["department_id"]),
            normalized_email=cast(str, row["normalized_email"]),
            display_name=cast(str, row["display_name"]),
            status=AccountStatus(cast(str, row["status"])),
            authorization_version=cast(int, row["authorization_version"]),
        )

    @staticmethod
    def _to_credential_record(
        row: Mapping[str, Any] | RowMapping,
    ) -> LocalCredentialRecord:
        return LocalCredentialRecord(
            credential_id=cast(UUID, row["id"]),
            tenant_id=cast(UUID, row["tenant_id"]),
            user_id=cast(UUID, row["user_id"]),
            password_hash=cast(str, row["password_hash"]),
            must_change_password=cast(bool, row["must_change_password"]),
            password_changed_at=cast(datetime | None, row["password_changed_at"]),
            failed_login_count=cast(int, row["failed_login_count"]),
            locked_until=cast(datetime | None, row["locked_until"]),
            created_at=cast(datetime, row["created_at"]),
            updated_at=cast(datetime, row["updated_at"]),
        )

    @staticmethod
    def _to_role_assignment(
        row: Mapping[str, Any] | RowMapping,
    ) -> RoleAssignment:
        return RoleAssignment(
            assignment_id=cast(UUID, row["id"]),
            tenant_id=cast(UUID, row["tenant_id"]),
            user_id=cast(UUID, row["user_id"]),
            role_id=cast(UUID, row["role_id"]),
            role_key=RoleKey(cast(str, row["role_key"])),
            assigned_by_user_id=cast(UUID | None, row["assigned_by_user_id"]),
            assigned_by_actor_ref=cast(str, row["assigned_by_actor_ref"]),
            assignment_correlation_id=cast(str, row["assignment_correlation_id"]),
            assigned_at=cast(datetime, row["assigned_at"]),
            revoked_at=cast(datetime | None, row["revoked_at"]),
            revoked_by_user_id=cast(UUID | None, row["revoked_by_user_id"]),
            revoked_by_actor_ref=cast(str | None, row["revoked_by_actor_ref"]),
            revocation_reason=cast(str | None, row["revocation_reason"]),
            revocation_correlation_id=cast(str | None, row["revocation_correlation_id"]),
        )

    @staticmethod
    def _to_approval_decision(
        row: Mapping[str, Any] | RowMapping,
    ) -> UserApprovalDecision:
        return UserApprovalDecision(
            decision_id=cast(UUID, row["id"]),
            tenant_id=cast(UUID, row["tenant_id"]),
            target_user_id=cast(UUID, row["target_user_id"]),
            requester_user_id=cast(UUID, row["requester_user_id"]),
            approver_user_id=cast(UUID, row["approver_user_id"]),
            decision=UserApprovalDecisionType(cast(str, row["decision"])),
            reason=cast(str, row["reason"]),
            correlation_id=cast(str, row["correlation_id"]),
            decided_at=cast(datetime, row["decided_at"]),
        )
