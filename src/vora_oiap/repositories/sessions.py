"""Opaque server-side session persistence contracts without token exposure."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol
from uuid import UUID

from vora_oiap.domain.identity import CsrfTokenHash, SessionRecord, SessionTokenHash


class SessionRepository(Protocol):
    """Persist and revoke sessions using token digests only."""

    def create_session(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        token_hash: SessionTokenHash,
        csrf_token_hash: CsrfTokenHash,
        authorization_version: int,
        expires_at: datetime,
    ) -> SessionRecord: ...

    def get_session_by_token_hash(
        self,
        *,
        token_hash: SessionTokenHash,
    ) -> SessionRecord | None:
        """Resolve a globally unique hash before the caller knows its tenant."""
        ...

    def rotate_csrf_token(
        self,
        *,
        tenant_id: UUID,
        session_id: UUID,
        csrf_token_hash: CsrfTokenHash,
        rotated_at: datetime,
    ) -> SessionRecord | None: ...

    def update_last_seen(
        self,
        *,
        tenant_id: UUID,
        session_id: UUID,
        last_seen_at: datetime,
    ) -> SessionRecord: ...

    def revoke_session(
        self,
        *,
        tenant_id: UUID,
        session_id: UUID,
        revoked_at: datetime,
        reason: str | None,
    ) -> SessionRecord: ...

    def revoke_all_user_sessions(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        revoked_at: datetime,
        reason: str | None,
    ) -> int: ...

    def delete_expired_sessions(
        self,
        *,
        expired_before: datetime,
    ) -> int:
        """Perform an explicitly authorized cross-tenant maintenance cleanup."""
        ...
