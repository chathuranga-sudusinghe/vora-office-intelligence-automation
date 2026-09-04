"""Provider-independent identity OTP challenge records and outcomes."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from uuid import UUID


class OtpChallengePurpose(StrEnum):
    ACCOUNT_ACTIVATION = "account_activation"
    PASSWORD_RECOVERY = "password_recovery"


class OtpVerificationStatus(StrEnum):
    VERIFIED = "verified"
    INVALID = "invalid"
    EXPIRED = "expired"
    CONSUMED = "consumed"
    SUPERSEDED = "superseded"
    MAX_ATTEMPTS_EXCEEDED = "max_attempts_exceeded"
    NOT_FOUND = "not_found"


def _require_aware(value: datetime, field_name: str) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{field_name} must be timezone-aware")


@dataclass(frozen=True, slots=True)
class ProtectedOtpHash:
    """A keyed digest; its representation never exposes digest bytes."""

    digest: bytes = field(repr=False)

    def __post_init__(self) -> None:
        if not isinstance(self.digest, bytes):
            raise TypeError("protected OTP hash must be bytes")
        if len(self.digest) != 32:
            raise ValueError("protected OTP hash must be exactly 32 bytes")


@dataclass(frozen=True, slots=True)
class PlaintextOtp:
    """Transient OTP value deliberately redacted from repr/debug output."""

    value: str = field(repr=False)

    def __post_init__(self) -> None:
        if not self.value.isascii() or not self.value.isdigit():
            raise ValueError("OTP must contain only ASCII digits")

    def __repr__(self) -> str:
        return "PlaintextOtp(value=<redacted>)"


@dataclass(frozen=True, slots=True)
class OtpChallenge:
    challenge_id: UUID
    tenant_id: UUID
    user_id: UUID
    purpose: OtpChallengePurpose
    protected_hash: ProtectedOtpHash = field(repr=False)
    failed_attempt_count: int
    correlation_id: str
    created_at: datetime
    expires_at: datetime
    consumed_at: datetime | None = None
    superseded_at: datetime | None = None

    def __post_init__(self) -> None:
        _require_aware(self.created_at, "created_at")
        _require_aware(self.expires_at, "expires_at")
        if self.consumed_at is not None:
            _require_aware(self.consumed_at, "consumed_at")
        if self.superseded_at is not None:
            _require_aware(self.superseded_at, "superseded_at")
        if self.expires_at <= self.created_at:
            raise ValueError("expires_at must follow created_at")
        if self.failed_attempt_count < 0:
            raise ValueError("failed_attempt_count must not be negative")
        if not self.correlation_id.strip():
            raise ValueError("correlation_id must not be blank")
        if self.consumed_at is not None and self.superseded_at is not None:
            raise ValueError("challenge cannot be consumed and superseded")


@dataclass(frozen=True, slots=True)
class CreatedOtpChallenge:
    challenge: OtpChallenge
    plaintext_otp: PlaintextOtp = field(repr=False)


@dataclass(frozen=True, slots=True)
class OtpVerificationResult:
    status: OtpVerificationStatus
    failed_attempt_count: int | None = None

    @property
    def is_verified(self) -> bool:
        return self.status is OtpVerificationStatus.VERIFIED
