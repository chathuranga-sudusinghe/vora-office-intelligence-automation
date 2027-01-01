"""PostgreSQL implementation of opaque server-side session persistence."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any, cast
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.engine import CursorResult, RowMapping
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from vora_oiap.domain.identity import CsrfTokenHash, SessionRecord, SessionTokenHash


class SessionRecordNotFoundError(LookupError):
    """Raised when a tenant-scoped session record is unavailable."""


class SessionConflictError(ValueError):
    """Raised when session state conflicts with persisted constraints."""


_SESSION_SELECT = """
    SELECT
        id,
        tenant_id,
        user_id,
        token_hash,
        csrf_token_hash,
        authorization_version,
        created_at,
        expires_at,
        last_seen_at,
        revoked_at,
        revocation_reason
    FROM auth_sessions
"""


class PostgresSessionRepository:
    """Persist only opaque-token digests in a caller-owned transaction."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create_session(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        token_hash: SessionTokenHash,
        csrf_token_hash: CsrfTokenHash,
        authorization_version: int,
        expires_at: datetime,
    ) -> SessionRecord:
        session_id = uuid4()
        try:
            row = (
                self._session.execute(
                    text(
                        """
                    INSERT INTO auth_sessions (
                        id,
                        tenant_id,
                        user_id,
                        token_hash,
                        csrf_token_hash,
                        authorization_version,
                        expires_at
                    )
                    VALUES (
                        :id,
                        :tenant_id,
                        :user_id,
                        :token_hash,
                        :csrf_token_hash,
                        :authorization_version,
                        :expires_at
                    )
                    RETURNING *
                    """
                    ),
                    {
                        "id": session_id,
                        "tenant_id": tenant_id,
                        "user_id": user_id,
                        "token_hash": token_hash.digest,
                        "csrf_token_hash": csrf_token_hash.digest,
                        "authorization_version": authorization_version,
                        "expires_at": expires_at,
                    },
                )
                .mappings()
                .one()
            )
        except IntegrityError:
            raise SessionConflictError("Session could not be created") from None
        return self._to_session_record(row)

    def get_session_by_token_hash(
        self,
        *,
        token_hash: SessionTokenHash,
        for_update: bool = False,
    ) -> SessionRecord | None:
        row_lock = " FOR UPDATE" if for_update else ""
        row = (
            self._session.execute(
                text(f"{_SESSION_SELECT} WHERE token_hash = :token_hash{row_lock}"),
                {"token_hash": token_hash.digest},
            )
            .mappings()
            .one_or_none()
        )
        return None if row is None else self._to_session_record(row)

    def rotate_csrf_token(
        self,
        *,
        tenant_id: UUID,
        session_id: UUID,
        csrf_token_hash: CsrfTokenHash,
        rotated_at: datetime,
    ) -> SessionRecord | None:
        """Atomically replace the digest only while the session remains usable."""
        try:
            row = (
                self._session.execute(
                    text(
                        """
                    UPDATE auth_sessions
                    SET csrf_token_hash = :csrf_token_hash
                    WHERE tenant_id = :tenant_id
                      AND id = :session_id
                      AND revoked_at IS NULL
                      AND expires_at > :rotated_at
                    RETURNING *
                    """
                    ),
                    {
                        "tenant_id": tenant_id,
                        "session_id": session_id,
                        "csrf_token_hash": csrf_token_hash.digest,
                        "rotated_at": rotated_at,
                    },
                )
                .mappings()
                .one_or_none()
            )
        except IntegrityError:
            raise SessionConflictError("Session CSRF token could not be rotated") from None
        return None if row is None else self._to_session_record(row)

    def update_last_seen(
        self,
        *,
        tenant_id: UUID,
        session_id: UUID,
        last_seen_at: datetime,
    ) -> SessionRecord | None:
        """Record activity only while the session remains usable."""
        try:
            row = (
                self._session.execute(
                    text(
                        """
                    UPDATE auth_sessions
                    SET last_seen_at = :last_seen_at
                    WHERE tenant_id = :tenant_id
                      AND id = :session_id
                      AND revoked_at IS NULL
                      AND expires_at > :last_seen_at
                    RETURNING *
                    """
                    ),
                    {
                        "tenant_id": tenant_id,
                        "session_id": session_id,
                        "last_seen_at": last_seen_at,
                    },
                )
                .mappings()
                .one_or_none()
            )
        except IntegrityError:
            raise SessionConflictError("Session activity could not be updated") from None
        return None if row is None else self._to_session_record(row)

    def revoke_session(
        self,
        *,
        tenant_id: UUID,
        session_id: UUID,
        revoked_at: datetime,
        reason: str | None,
    ) -> SessionRecord:
        try:
            row = (
                self._session.execute(
                    text(
                        """
                    UPDATE auth_sessions
                    SET revoked_at = COALESCE(revoked_at, :revoked_at),
                        revocation_reason = CASE
                            WHEN revoked_at IS NULL THEN :reason
                            ELSE revocation_reason
                        END
                    WHERE tenant_id = :tenant_id AND id = :session_id
                    RETURNING *
                    """
                    ),
                    {
                        "tenant_id": tenant_id,
                        "session_id": session_id,
                        "revoked_at": revoked_at,
                        "reason": reason,
                    },
                )
                .mappings()
                .one_or_none()
            )
        except IntegrityError:
            raise SessionConflictError("Session could not be revoked") from None
        if row is None:
            raise SessionRecordNotFoundError("Session record is unavailable")
        return self._to_session_record(row)

    def revoke_all_user_sessions(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        revoked_at: datetime,
        reason: str | None,
    ) -> int:
        # An overlapping sign-in can create a session after the caller took its time.
        try:
            result = cast(
                CursorResult[Any],
                self._session.execute(
                    text(
                        """
                        UPDATE auth_sessions
                        SET revoked_at = GREATEST(:revoked_at, created_at),
                            revocation_reason = :reason
                        WHERE tenant_id = :tenant_id
                          AND user_id = :user_id
                          AND revoked_at IS NULL
                        """
                    ),
                    {
                        "tenant_id": tenant_id,
                        "user_id": user_id,
                        "revoked_at": revoked_at,
                        "reason": reason,
                    },
                ),
            )
        except IntegrityError:
            raise SessionConflictError("User sessions could not be revoked") from None
        return result.rowcount

    def delete_expired_sessions(
        self,
        *,
        expired_before: datetime,
    ) -> int:
        result = cast(
            CursorResult[Any],
            self._session.execute(
                text("DELETE FROM auth_sessions WHERE expires_at <= :expired_before"),
                {"expired_before": expired_before},
            ),
        )
        return result.rowcount

    @staticmethod
    def _to_session_record(
        row: Mapping[str, Any] | RowMapping,
    ) -> SessionRecord:
        return SessionRecord(
            session_id=cast(UUID, row["id"]),
            tenant_id=cast(UUID, row["tenant_id"]),
            user_id=cast(UUID, row["user_id"]),
            token_hash=SessionTokenHash(bytes(row["token_hash"])),
            csrf_token_hash=CsrfTokenHash(bytes(row["csrf_token_hash"])),
            authorization_version=cast(int, row["authorization_version"]),
            created_at=cast(datetime, row["created_at"]),
            expires_at=cast(datetime, row["expires_at"]),
            last_seen_at=cast(datetime, row["last_seen_at"]),
            revoked_at=cast(datetime | None, row["revoked_at"]),
            revocation_reason=cast(str | None, row["revocation_reason"]),
        )
