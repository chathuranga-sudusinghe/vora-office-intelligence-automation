"""Unit tests for invitation activation security primitives and policy."""

from datetime import timedelta

import pytest

from vora_oiap.services.invitations import (
    BoundedPasswordPolicy,
    InvitationActivationError,
    InvitationActivationPolicy,
    hash_activation_continuation,
)


def test_continuation_hash_is_stable_non_plaintext_and_context_specific() -> None:
    raw_token = "synthetic-high-entropy-continuation-token"
    token_hash = hash_activation_continuation(raw_token)

    assert len(token_hash.digest) == 32
    assert token_hash.digest != raw_token.encode()
    assert token_hash == hash_activation_continuation(raw_token)
    assert token_hash != hash_activation_continuation(f"{raw_token}-other")
    assert raw_token not in repr(token_hash)


def test_password_policy_rejects_out_of_bounds_without_echoing_password() -> None:
    policy = BoundedPasswordPolicy(min_length=8, max_length=20)
    secret = "short"

    with pytest.raises(InvitationActivationError) as captured:
        policy.validate(secret)

    assert secret not in str(captured.value)
    policy.validate("valid-password")


def test_continuation_policy_requires_positive_short_lived_window() -> None:
    assert InvitationActivationPolicy().continuation_lifetime == timedelta(minutes=10)
    with pytest.raises(ValueError, match="must be positive"):
        InvitationActivationPolicy(continuation_lifetime=timedelta(0))
