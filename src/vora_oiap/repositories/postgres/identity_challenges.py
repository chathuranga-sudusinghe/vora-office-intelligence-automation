"""PostgreSQL identity OTP challenge persistence."""

from __future__ import annotations

import hmac
from collections.abc import Mapping
from datetime import datetime
from typing import Any, cast
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import RowMapping
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from vora_oiap.domain.identity_challenges import (
    OtpChallenge,
    OtpChallengePurpose,
    OtpVerificationResult,
    OtpVerificationStatus,
    ProtectedOtpHash,
)


class IdentityChallengeConflictError(ValueError):
    """Raised when challenge state conflicts with persisted constraints."""


_CHALLENGE_SELECT = """
    SELECT id, tenant_id, user_id, purpose, otp_hash, failed_attempt_count,
           correlation_id, created_at, expires_at, consumed_at, superseded_at
    FROM identity_otp_challenges
"""


class PostgresIdentityChallengeRepository:
    """Persist OTP state in the caller-owned transaction."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_current_challenge(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        purpose: OtpChallengePurpose,
    ) -> OtpChallenge | None:
        row = (
            self._session.execute(
                text(
                    f"{_CHALLENGE_SELECT} "
                    "WHERE tenant_id = :tenant_id AND user_id = :user_id "
                    "AND purpose = :purpose AND consumed_at IS NULL "
                    "AND superseded_at IS NULL"
                ),
                {
                    "tenant_id": tenant_id,
                    "user_id": user_id,
                    "purpose": purpose.value,
                },
            )
            .mappings()
            .one_or_none()
        )
        return None if row is None else self._to_challenge(row)

    def create_challenge(
        self,
        *,
        challenge_id: UUID,
        tenant_id: UUID,
        user_id: UUID,
        purpose: OtpChallengePurpose,
        protected_hash: ProtectedOtpHash,
        correlation_id: str,
        created_at: datetime,
        expires_at: datetime,
    ) -> OtpChallenge:
        user_exists = self._session.execute(
            text("SELECT 1 FROM users WHERE tenant_id = :tenant_id AND id = :user_id FOR UPDATE"),
            {"tenant_id": tenant_id, "user_id": user_id},
        ).scalar_one_or_none()
        if user_exists is None:
            raise IdentityChallengeConflictError("Challenge subject is unavailable")

        self._session.execute(
            text(
                """
                UPDATE identity_otp_challenges
                SET superseded_at = :created_at
                WHERE tenant_id = :tenant_id
                  AND user_id = :user_id
                  AND purpose = :purpose
                  AND consumed_at IS NULL
                  AND superseded_at IS NULL
                """
            ),
            {
                "tenant_id": tenant_id,
                "user_id": user_id,
                "purpose": purpose.value,
                "created_at": created_at,
            },
        )
        try:
            row = (
                self._session.execute(
                    text(
                        """
                    INSERT INTO identity_otp_challenges (
                        id, tenant_id, user_id, purpose, otp_hash,
                        correlation_id, created_at, expires_at
                    ) VALUES (
                        :id, :tenant_id, :user_id, :purpose, :otp_hash,
                        :correlation_id, :created_at, :expires_at
                    )
                    RETURNING *
                    """
                    ),
                    {
                        "id": challenge_id,
                        "tenant_id": tenant_id,
                        "user_id": user_id,
                        "purpose": purpose.value,
                        "otp_hash": protected_hash.digest,
                        "correlation_id": correlation_id,
                        "created_at": created_at,
                        "expires_at": expires_at,
                    },
                )
                .mappings()
                .one()
            )
        except IntegrityError:
            raise IdentityChallengeConflictError("Challenge could not be created") from None
        return self._to_challenge(row)

    def verify_and_consume(
        self,
        *,
        challenge_id: UUID,
        tenant_id: UUID,
        user_id: UUID,
        purpose: OtpChallengePurpose,
        candidate_hash: ProtectedOtpHash,
        verified_at: datetime,
        max_attempts: int,
    ) -> OtpVerificationResult:
        if max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        row = (
            self._session.execute(
                text(
                    f"{_CHALLENGE_SELECT} "
                    "WHERE id = :id AND tenant_id = :tenant_id "
                    "AND user_id = :user_id AND purpose = :purpose FOR UPDATE"
                ),
                {
                    "id": challenge_id,
                    "tenant_id": tenant_id,
                    "user_id": user_id,
                    "purpose": purpose.value,
                },
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            return OtpVerificationResult(OtpVerificationStatus.NOT_FOUND)
        challenge = self._to_challenge(row)
        if challenge.consumed_at is not None:
            return OtpVerificationResult(OtpVerificationStatus.CONSUMED)
        if challenge.superseded_at is not None:
            return OtpVerificationResult(OtpVerificationStatus.SUPERSEDED)
        if challenge.expires_at <= verified_at:
            return OtpVerificationResult(OtpVerificationStatus.EXPIRED)
        if challenge.failed_attempt_count >= max_attempts:
            return OtpVerificationResult(
                OtpVerificationStatus.MAX_ATTEMPTS_EXCEEDED,
                challenge.failed_attempt_count,
            )
        if not hmac.compare_digest(challenge.protected_hash.digest, candidate_hash.digest):
            failed_attempt_count = challenge.failed_attempt_count + 1
            self._session.execute(
                text(
                    """
                    UPDATE identity_otp_challenges
                    SET failed_attempt_count = :failed_attempt_count
                    WHERE id = :id
                    """
                ),
                {"id": challenge_id, "failed_attempt_count": failed_attempt_count},
            )
            status = (
                OtpVerificationStatus.MAX_ATTEMPTS_EXCEEDED
                if failed_attempt_count >= max_attempts
                else OtpVerificationStatus.INVALID
            )
            return OtpVerificationResult(status, failed_attempt_count)

        self._session.execute(
            text("UPDATE identity_otp_challenges SET consumed_at = :verified_at WHERE id = :id"),
            {"id": challenge_id, "verified_at": verified_at},
        )
        return OtpVerificationResult(
            OtpVerificationStatus.VERIFIED,
            challenge.failed_attempt_count,
        )

    @staticmethod
    def _to_challenge(row: Mapping[str, Any] | RowMapping) -> OtpChallenge:
        return OtpChallenge(
            challenge_id=cast(UUID, row["id"]),
            tenant_id=cast(UUID, row["tenant_id"]),
            user_id=cast(UUID, row["user_id"]),
            purpose=OtpChallengePurpose(cast(str, row["purpose"])),
            protected_hash=ProtectedOtpHash(bytes(row["otp_hash"])),
            failed_attempt_count=cast(int, row["failed_attempt_count"]),
            correlation_id=cast(str, row["correlation_id"]),
            created_at=cast(datetime, row["created_at"]),
            expires_at=cast(datetime, row["expires_at"]),
            consumed_at=cast(datetime | None, row["consumed_at"]),
            superseded_at=cast(datetime | None, row["superseded_at"]),
        )
