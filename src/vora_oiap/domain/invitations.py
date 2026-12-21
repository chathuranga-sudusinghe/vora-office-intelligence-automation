"""Provider-independent invitation and activation application values."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from vora_oiap.domain.identity import UserApprovalOutcome, UserIdentity
from vora_oiap.domain.identity_challenges import CreatedOtpChallenge


class ActivationContinuationPurpose(StrEnum):
    FIRST_PASSWORD_SETUP = "first_password_setup"


class ActivationContinuationStatus(StrEnum):
    VALID = "valid"
    INVALID = "invalid"
    EXPIRED = "expired"
    USED = "used"
    INELIGIBLE = "ineligible"
    CREDENTIAL_EXISTS = "credential_exists"


@dataclass(frozen=True, slots=True)
class ActivationContinuationTokenHash:
    digest: bytes = field(repr=False)

    def __post_init__(self) -> None:
        if not isinstance(self.digest, bytes):
            raise TypeError("activation continuation hash must be bytes")
        if len(self.digest) != 32:
            raise ValueError("activation continuation hash must be exactly 32 bytes")


@dataclass(frozen=True, slots=True)
class ActivationContinuation:
    continuation_id: UUID
    tenant_id: UUID
    user_id: UUID
    challenge_id: UUID
    purpose: ActivationContinuationPurpose
    token_hash: ActivationContinuationTokenHash = field(repr=False)
    correlation_id: str
    created_at: datetime
    expires_at: datetime
    consumed_at: datetime | None = None

    def __post_init__(self) -> None:
        for field_name, value in (
            ("created_at", self.created_at),
            ("expires_at", self.expires_at),
        ):
            if value.tzinfo is None or value.utcoffset() is None:
                raise ValueError(f"{field_name} must be timezone-aware")
        if self.expires_at <= self.created_at:
            raise ValueError("expires_at must follow created_at")
        if self.consumed_at is not None:
            if self.consumed_at.tzinfo is None or self.consumed_at.utcoffset() is None:
                raise ValueError("consumed_at must be timezone-aware")
            if self.consumed_at < self.created_at:
                raise ValueError("consumed_at must not precede created_at")
        if not self.correlation_id.strip():
            raise ValueError("correlation_id must not be blank")


@dataclass(frozen=True, slots=True)
class IssuedActivationContinuation:
    raw_token: str = field(repr=False)
    continuation: ActivationContinuation


@dataclass(frozen=True, slots=True)
class ActivationDeliveryPayload:
    tenant_key: str
    registered_email: str
    activation_path: str
    expires_at: datetime
    challenge: CreatedOtpChallenge = field(repr=False)


@dataclass(frozen=True, slots=True)
class InvitationResult:
    identity: UserIdentity


@dataclass(frozen=True, slots=True)
class ApprovedInvitation:
    approval: UserApprovalOutcome
    delivery: ActivationDeliveryPayload


@dataclass(frozen=True, slots=True)
class ActivatedAccount:
    identity: UserIdentity


@dataclass(frozen=True, slots=True)
class TenantContext:
    tenant_id: UUID
    tenant_key: str


@dataclass(frozen=True, slots=True)
class ActivationCompletionResult:
    status: ActivationContinuationStatus
    identity: UserIdentity | None = None
