"""Secure generation, protected hashing, and lifecycle coordination for OTPs."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from vora_oiap.domain.identity_challenges import (
    CreatedOtpChallenge,
    OtpChallengePurpose,
    OtpVerificationResult,
    PlaintextOtp,
    ProtectedOtpHash,
)
from vora_oiap.repositories.identity_challenges import IdentityChallengeRepository

_OTP_DOMAIN = b"OIAP identity OTP v1\x00"


class KeyedOtpHasher:
    """HMAC-SHA-256 with domain separation and challenge-specific context."""

    def __init__(self, key: bytes) -> None:
        if len(key) < 32:
            raise ValueError("OTP hashing key must contain at least 32 bytes")
        self._key = key

    def hash_otp(
        self,
        *,
        plaintext_otp: PlaintextOtp,
        challenge_id: UUID,
        tenant_id: UUID,
        user_id: UUID,
        purpose: OtpChallengePurpose,
    ) -> ProtectedOtpHash:
        context = b"\x00".join(
            (
                _OTP_DOMAIN,
                challenge_id.bytes,
                tenant_id.bytes,
                user_id.bytes,
                purpose.value.encode("ascii"),
                plaintext_otp.value.encode("ascii"),
            )
        )
        return ProtectedOtpHash(hmac.digest(self._key, context, hashlib.sha256))


@dataclass(frozen=True, slots=True)
class OtpChallengePolicy:
    otp_length: int = 6
    lifetime: timedelta = timedelta(minutes=10)
    max_attempts: int = 5

    def __post_init__(self) -> None:
        if not 6 <= self.otp_length <= 10:
            raise ValueError("otp_length must be between 6 and 10")
        if self.lifetime <= timedelta(0):
            raise ValueError("lifetime must be positive")
        if self.max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")


class OtpChallengeService:
    """Create and verify challenges without delivery-provider knowledge."""

    def __init__(
        self,
        *,
        repository: IdentityChallengeRepository,
        hasher: KeyedOtpHasher,
        policy: OtpChallengePolicy | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._repository = repository
        self._hasher = hasher
        self._policy = policy or OtpChallengePolicy()
        self._clock = clock or (lambda: datetime.now(UTC))

    def create_challenge(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        purpose: OtpChallengePurpose,
        correlation_id: str,
    ) -> CreatedOtpChallenge:
        now = self._clock()
        challenge_id = uuid4()
        upper_bound = 10**self._policy.otp_length
        plaintext = PlaintextOtp(f"{secrets.randbelow(upper_bound):0{self._policy.otp_length}d}")
        protected_hash = self._hasher.hash_otp(
            plaintext_otp=plaintext,
            challenge_id=challenge_id,
            tenant_id=tenant_id,
            user_id=user_id,
            purpose=purpose,
        )
        challenge = self._repository.create_challenge(
            challenge_id=challenge_id,
            tenant_id=tenant_id,
            user_id=user_id,
            purpose=purpose,
            protected_hash=protected_hash,
            correlation_id=correlation_id,
            created_at=now,
            expires_at=now + self._policy.lifetime,
        )
        return CreatedOtpChallenge(challenge=challenge, plaintext_otp=plaintext)

    def verify_challenge(
        self,
        *,
        challenge_id: UUID,
        tenant_id: UUID,
        user_id: UUID,
        purpose: OtpChallengePurpose,
        plaintext_otp: PlaintextOtp,
    ) -> OtpVerificationResult:
        candidate_hash = self._hasher.hash_otp(
            plaintext_otp=plaintext_otp,
            challenge_id=challenge_id,
            tenant_id=tenant_id,
            user_id=user_id,
            purpose=purpose,
        )
        return self._repository.verify_and_consume(
            challenge_id=challenge_id,
            tenant_id=tenant_id,
            user_id=user_id,
            purpose=purpose,
            candidate_hash=candidate_hash,
            verified_at=self._clock(),
            max_attempts=self._policy.max_attempts,
        )
