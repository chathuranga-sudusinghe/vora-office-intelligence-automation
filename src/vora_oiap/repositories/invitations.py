"""Persistence contract for invitation activation continuation state."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol
from uuid import UUID

from vora_oiap.domain.invitations import (
    ActivationCompletionResult,
    ActivationContinuation,
    ActivationContinuationTokenHash,
    TenantContext,
)


class InvitationActivationRepository(Protocol):
    def resolve_active_tenant(self, *, tenant_key: str) -> TenantContext | None: ...

    def is_user_approved(self, *, tenant_id: UUID, user_id: UUID) -> bool: ...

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
    ) -> ActivationContinuation: ...

    def complete_activation(
        self,
        *,
        token_hash: ActivationContinuationTokenHash,
        tenant_id: UUID,
        user_id: UUID,
        password_hash: str,
        completed_at: datetime,
        correlation_id: str,
    ) -> ActivationCompletionResult: ...

    def record_audit(
        self,
        *,
        actor_ref: str,
        action: str,
        target_user_id: UUID,
        correlation_id: str,
        outcome: str,
    ) -> None: ...
