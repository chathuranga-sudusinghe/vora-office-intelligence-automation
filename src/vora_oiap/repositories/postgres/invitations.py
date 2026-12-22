"""PostgreSQL invitation activation persistence and atomic completion."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any, cast
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.engine import RowMapping
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from vora_oiap.domain.identity import AccountStatus, UserIdentity
from vora_oiap.domain.invitations import (
    ActivationCompletionResult,
    ActivationContinuation,
    ActivationContinuationPurpose,
    ActivationContinuationStatus,
    ActivationContinuationTokenHash,
    TenantContext,
)


class InvitationActivationConflictError(ValueError):
    """Raised when invitation activation state conflicts with durable state."""

    def __init__(
        self,
        message: str,
        *,
        operation: str | None = None,
        constraint_name: str | None = None,
    ) -> None:
        super().__init__(message)
        self.operation = operation
        self.constraint_name = constraint_name


def _constraint_name(error: IntegrityError) -> str | None:
    diagnostic = getattr(error.orig, "diag", None)
    value = getattr(diagnostic, "constraint_name", None)
    return value if isinstance(value, str) else None


class PostgresInvitationActivationRepository:
    """Persist continuation and activation state in caller-owned transactions."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def resolve_active_tenant(self, *, tenant_key: str) -> TenantContext | None:
        row = (
            self._session.execute(
                text(
                    "SELECT id, tenant_key FROM tenants "
                    "WHERE tenant_key = :tenant_key AND status = :status"
                ),
                {
                    "tenant_key": tenant_key.strip().lower(),
                    "status": AccountStatus.ACTIVE.value,
                },
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            return None
        return TenantContext(
            tenant_id=cast(UUID, row["id"]),
            tenant_key=cast(str, row["tenant_key"]),
        )

    def is_user_approved(self, *, tenant_id: UUID, user_id: UUID) -> bool:
        return bool(
            self._session.execute(
                text(
                    """
                    SELECT EXISTS (
                        SELECT 1 FROM user_approval_decisions
                        WHERE tenant_id = :tenant_id
                          AND target_user_id = :user_id
                          AND decision = :decision
                    )
                    """
                ),
                {
                    "tenant_id": tenant_id,
                    "user_id": user_id,
                    "decision": "approved",
                },
            ).scalar_one()
        )

    def create_continuation(
        self,
        *,
        continuation_id: UUID,
        tenant_id: UUID,
        user_id: UUID,
        challenge_id: UUID,
        token_hash: ActivationContinuationTokenHash,
        correlation_id: str,
        created_at: datetime,
        expires_at: datetime,
    ) -> ActivationContinuation:
        try:
            row = (
                self._session.execute(
                    text(
                        """
                    INSERT INTO activation_continuations (
                        id, tenant_id, user_id, challenge_id, purpose,
                        token_hash, correlation_id, created_at, expires_at
                    ) VALUES (
                        :id, :tenant_id, :user_id, :challenge_id,
                        :purpose, :token_hash, :correlation_id,
                        :created_at, :expires_at
                    )
                    RETURNING *
                    """
                    ),
                    {
                        "id": continuation_id,
                        "tenant_id": tenant_id,
                        "user_id": user_id,
                        "challenge_id": challenge_id,
                        "purpose": ActivationContinuationPurpose.FIRST_PASSWORD_SETUP.value,
                        "token_hash": token_hash.digest,
                        "correlation_id": correlation_id,
                        "created_at": created_at,
                        "expires_at": expires_at,
                    },
                )
                .mappings()
                .one()
            )
        except IntegrityError:
            raise InvitationActivationConflictError(
                "Activation continuation could not be created"
            ) from None
        return self._to_continuation(row)

    def complete_activation(
        self,
        *,
        token_hash: ActivationContinuationTokenHash,
        tenant_id: UUID,
        user_id: UUID,
        password_hash: str,
        completed_at: datetime,
        correlation_id: str,
    ) -> ActivationCompletionResult:
        row = (
            self._session.execute(
                text(
                    """
                SELECT * FROM activation_continuations
                WHERE token_hash = :token_hash
                FOR UPDATE
                """
                ),
                {"token_hash": token_hash.digest},
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            return ActivationCompletionResult(ActivationContinuationStatus.INVALID)
        continuation = self._to_continuation(row)
        if continuation.tenant_id != tenant_id or continuation.user_id != user_id:
            return ActivationCompletionResult(ActivationContinuationStatus.INVALID)
        if continuation.consumed_at is not None:
            return ActivationCompletionResult(ActivationContinuationStatus.USED)
        if continuation.expires_at <= completed_at:
            return ActivationCompletionResult(ActivationContinuationStatus.EXPIRED)

        user_row = (
            self._session.execute(
                text(
                    """
                SELECT u.id, u.tenant_id, t.tenant_key, u.department_id,
                       u.normalized_email, u.display_name, u.status,
                       u.authorization_version
                FROM users AS u JOIN tenants AS t ON t.id = u.tenant_id
                WHERE u.tenant_id = :tenant_id AND u.id = :user_id
                FOR UPDATE OF u
                """
                ),
                {"tenant_id": tenant_id, "user_id": user_id},
            )
            .mappings()
            .one_or_none()
        )
        if user_row is None or user_row["status"] != AccountStatus.PENDING.value:
            return ActivationCompletionResult(ActivationContinuationStatus.INELIGIBLE)
        if not self.is_user_approved(tenant_id=tenant_id, user_id=user_id):
            return ActivationCompletionResult(ActivationContinuationStatus.INELIGIBLE)
        credential_exists = self._session.execute(
            text(
                "SELECT 1 FROM user_credentials WHERE tenant_id = :tenant_id AND user_id = :user_id"
            ),
            {"tenant_id": tenant_id, "user_id": user_id},
        ).scalar_one_or_none()
        if credential_exists is not None:
            return ActivationCompletionResult(ActivationContinuationStatus.CREDENTIAL_EXISTS)

        operation = "create_credential"
        try:
            self._session.execute(
                text(
                    """
                    INSERT INTO user_credentials (
                        id, tenant_id, user_id, password_hash,
                        must_change_password, password_changed_at
                    ) VALUES (
                        :id, :tenant_id, :user_id, :password_hash,
                        false, :completed_at
                    )
                    """
                ),
                {
                    "id": uuid4(),
                    "tenant_id": tenant_id,
                    "user_id": user_id,
                    "password_hash": password_hash,
                    "completed_at": completed_at,
                },
            )
            operation = "activate_user"
            updated = self._session.execute(
                text(
                    """
                    UPDATE users SET status = :active_status,
                                     updated_at = CURRENT_TIMESTAMP
                    WHERE tenant_id = :tenant_id AND id = :user_id
                      AND status = :pending_status
                    RETURNING id
                    """
                ),
                {
                    "tenant_id": tenant_id,
                    "user_id": user_id,
                    "active_status": AccountStatus.ACTIVE.value,
                    "pending_status": AccountStatus.PENDING.value,
                },
            ).scalar_one_or_none()
            if updated is None:
                raise InvitationActivationConflictError("Account is not activatable")
            operation = "consume_continuation"
            self._session.execute(
                text(
                    """
                    UPDATE activation_continuations SET consumed_at = :completed_at
                    WHERE id = :id AND consumed_at IS NULL
                    """
                ),
                {"id": continuation.continuation_id, "completed_at": completed_at},
            )
        except IntegrityError as error:
            raise InvitationActivationConflictError(
                "Account activation could not be completed",
                operation=operation,
                constraint_name=_constraint_name(error),
            ) from None

        identity = self._to_identity({**dict(user_row), "status": "active"})
        self.record_audit(
            actor_ref="activation-continuation",
            action="account.activated",
            target_user_id=user_id,
            correlation_id=correlation_id,
            outcome="succeeded",
        )
        return ActivationCompletionResult(
            ActivationContinuationStatus.VALID,
            identity,
        )

    def record_audit(
        self,
        *,
        actor_ref: str,
        action: str,
        target_user_id: UUID,
        correlation_id: str,
        outcome: str,
    ) -> None:
        self._session.execute(
            text(
                """
                INSERT INTO audit_events (
                    id, actor_ref, action, target_entity_type,
                    target_entity_id, correlation_id, outcome_status
                ) VALUES (
                    :id, :actor_ref, :action, :target_entity_type,
                    :target_user_id, :correlation_id, :outcome
                )
                """
            ),
            {
                "id": uuid4(),
                "actor_ref": actor_ref,
                "action": action,
                "target_entity_type": "user",
                "target_user_id": target_user_id,
                "correlation_id": correlation_id,
                "outcome": outcome,
            },
        )

    @staticmethod
    def _to_continuation(
        row: Mapping[str, Any] | RowMapping,
    ) -> ActivationContinuation:
        return ActivationContinuation(
            continuation_id=cast(UUID, row["id"]),
            tenant_id=cast(UUID, row["tenant_id"]),
            user_id=cast(UUID, row["user_id"]),
            challenge_id=cast(UUID, row["challenge_id"]),
            purpose=ActivationContinuationPurpose(cast(str, row["purpose"])),
            token_hash=ActivationContinuationTokenHash(bytes(row["token_hash"])),
            correlation_id=cast(str, row["correlation_id"]),
            created_at=cast(datetime, row["created_at"]),
            expires_at=cast(datetime, row["expires_at"]),
            consumed_at=cast(datetime | None, row["consumed_at"]),
        )

    @staticmethod
    def _to_identity(row: Mapping[str, Any] | RowMapping) -> UserIdentity:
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
