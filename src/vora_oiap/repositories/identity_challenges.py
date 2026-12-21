"""Persistence contract for tenant-scoped identity OTP challenges."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol
from uuid import UUID

from vora_oiap.domain.identity_challenges import (
    OtpChallenge,
    OtpChallengePurpose,
    OtpVerificationResult,
    ProtectedOtpHash,
)


class IdentityChallengeRepository(Protocol):
    def get_current_challenge(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        purpose: OtpChallengePurpose,
    ) -> OtpChallenge | None: ...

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
        """Lock the user, supersede its current same-purpose challenge, and create one."""
        ...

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
        """Lock, validate, and consume once, or atomically record a failed attempt."""
        ...
