"""Unit tests for provider-independent OTP primitives and coordination."""

from __future__ import annotations

import hmac
from datetime import UTC, datetime, timedelta
from uuid import UUID

from vora_oiap.domain.identity_challenges import (
    OtpChallenge,
    OtpChallengePurpose,
    OtpVerificationResult,
    OtpVerificationStatus,
    PlaintextOtp,
    ProtectedOtpHash,
)
from vora_oiap.services.identity_challenges import (
    KeyedOtpHasher,
    OtpChallengePolicy,
    OtpChallengeService,
)

TENANT_ID = UUID("00000000-0000-0000-0000-000000000001")
USER_ID = UUID("00000000-0000-0000-0000-000000000002")
CHALLENGE_ID = UUID("00000000-0000-0000-0000-000000000003")
NOW = datetime(2026, 9, 3, 10, 0, tzinfo=UTC)
KEY = b"unit-test-otp-key-material-32-bytes-minimum"


class RecordingRepository:
    def __init__(self) -> None:
        self.challenge: OtpChallenge | None = None
        self.candidate_hash: ProtectedOtpHash | None = None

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
        self.challenge = OtpChallenge(
            challenge_id=challenge_id,
            tenant_id=tenant_id,
            user_id=user_id,
            purpose=purpose,
            protected_hash=protected_hash,
            failed_attempt_count=0,
            correlation_id=correlation_id,
            created_at=created_at,
            expires_at=expires_at,
        )
        return self.challenge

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
        self.candidate_hash = candidate_hash
        return OtpVerificationResult(OtpVerificationStatus.VERIFIED)


def test_secure_otp_generation_shape_and_safe_representations() -> None:
    repository = RecordingRepository()
    service = OtpChallengeService(
        repository=repository,
        hasher=KeyedOtpHasher(KEY),
        clock=lambda: NOW,
    )

    created = service.create_challenge(
        tenant_id=TENANT_ID,
        user_id=USER_ID,
        purpose=OtpChallengePurpose.ACCOUNT_ACTIVATION,
        correlation_id="unit-create",
    )

    otp = created.plaintext_otp.value
    assert len(otp) == 6
    assert otp.isascii() and otp.isdigit()
    assert created.challenge.protected_hash.digest != otp.encode()
    assert otp not in repr(created)
    assert otp not in repr(created.plaintext_otp)
    assert created.challenge.protected_hash.digest.hex() not in repr(created.challenge)


def test_keyed_hash_verifies_correct_value_and_rejects_wrong_or_wrong_context() -> None:
    hasher = KeyedOtpHasher(KEY)

    def digest(value: str, purpose: OtpChallengePurpose) -> bytes:
        return hasher.hash_otp(
            plaintext_otp=PlaintextOtp(value),
            challenge_id=CHALLENGE_ID,
            tenant_id=TENANT_ID,
            user_id=USER_ID,
            purpose=purpose,
        ).digest

    expected = digest("123456", OtpChallengePurpose.ACCOUNT_ACTIVATION)
    assert hmac.compare_digest(expected, digest("123456", OtpChallengePurpose.ACCOUNT_ACTIVATION))
    assert not hmac.compare_digest(
        expected, digest("654321", OtpChallengePurpose.ACCOUNT_ACTIVATION)
    )
    assert not hmac.compare_digest(
        expected, digest("123456", OtpChallengePurpose.PASSWORD_RECOVERY)
    )


def test_service_passes_context_hash_and_attempt_policy_to_repository() -> None:
    repository = RecordingRepository()
    service = OtpChallengeService(
        repository=repository,
        hasher=KeyedOtpHasher(KEY),
        policy=OtpChallengePolicy(lifetime=timedelta(minutes=3), max_attempts=3),
        clock=lambda: NOW,
    )
    created = service.create_challenge(
        tenant_id=TENANT_ID,
        user_id=USER_ID,
        purpose=OtpChallengePurpose.PASSWORD_RECOVERY,
        correlation_id="unit-verify",
    )

    result = service.verify_challenge(
        challenge_id=created.challenge.challenge_id,
        tenant_id=TENANT_ID,
        user_id=USER_ID,
        purpose=OtpChallengePurpose.PASSWORD_RECOVERY,
        plaintext_otp=created.plaintext_otp,
    )

    assert result.is_verified
    assert repository.candidate_hash is not None
    assert hmac.compare_digest(
        repository.candidate_hash.digest,
        created.challenge.protected_hash.digest,
    )
    assert created.challenge.expires_at == NOW + timedelta(minutes=3)


def test_otp_policy_and_key_fail_closed() -> None:
    for invalid_key in (b"", b"too-short"):
        try:
            KeyedOtpHasher(invalid_key)
        except ValueError as error:
            assert "at least 32 bytes" in str(error)
            if invalid_key:
                assert invalid_key.decode(errors="ignore") not in str(error)
        else:  # pragma: no cover
            raise AssertionError("short key was accepted")

    for policy in (
        {"otp_length": 5},
        {"lifetime": timedelta(0)},
        {"max_attempts": 0},
    ):
        try:
            OtpChallengePolicy(**policy)  # type: ignore[arg-type]
        except ValueError:
            pass
        else:  # pragma: no cover
            raise AssertionError("invalid policy was accepted")
