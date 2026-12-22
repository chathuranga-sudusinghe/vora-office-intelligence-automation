import base64

from vora_oiap.services.tokens import (
    TOKEN_ENTROPY_BYTES,
    SecureOpaqueTokenIssuer,
    hash_csrf_token,
    hash_session_token,
)


def _decoded_token_size(token: str) -> int:
    padding = "=" * (-len(token) % 4)
    return len(base64.urlsafe_b64decode(token + padding))


def test_secure_tokens_are_independent_and_have_256_bits_of_randomness() -> None:
    first = SecureOpaqueTokenIssuer().issue_tokens()
    second = SecureOpaqueTokenIssuer().issue_tokens()

    assert TOKEN_ENTROPY_BYTES == 32
    assert _decoded_token_size(first.session_token) == TOKEN_ENTROPY_BYTES
    assert _decoded_token_size(first.csrf_token) == TOKEN_ENTROPY_BYTES
    assert first.session_token != first.csrf_token
    assert first.session_token != second.session_token
    assert first.csrf_token != second.csrf_token


def test_issued_token_hashes_match_raw_values_without_containing_them() -> None:
    tokens = SecureOpaqueTokenIssuer().issue_tokens()

    assert tokens.session_token_hash == hash_session_token(tokens.session_token)
    assert tokens.csrf_token_hash == hash_csrf_token(tokens.csrf_token)
    assert tokens.session_token.encode() != tokens.session_token_hash.digest
    assert tokens.csrf_token.encode() != tokens.csrf_token_hash.digest
