"""Secure opaque session and CSRF token generation and hashing."""

from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from typing import Protocol

from vora_oiap.domain.identity import CsrfTokenHash, SessionTokenHash

TOKEN_ENTROPY_BYTES = 32


@dataclass(frozen=True, slots=True)
class IssuedOpaqueTokens:
    """Short-lived raw tokens paired with their persistence-safe digests."""

    session_token: str
    csrf_token: str
    session_token_hash: SessionTokenHash
    csrf_token_hash: CsrfTokenHash


class OpaqueTokenIssuer(Protocol):
    """Issue cryptographically independent session and CSRF token pairs."""

    def issue_tokens(self) -> IssuedOpaqueTokens: ...


def hash_session_token(raw_token: str) -> SessionTokenHash:
    """Hash a raw opaque session token for lookup and persistence."""
    return SessionTokenHash(hashlib.sha256(raw_token.encode("utf-8")).digest())


def hash_csrf_token(raw_token: str) -> CsrfTokenHash:
    """Hash a raw CSRF token for persistence and later validation."""
    return CsrfTokenHash(hashlib.sha256(raw_token.encode("utf-8")).digest())


class SecureOpaqueTokenIssuer:
    """Generate independent tokens with 256 bits of randomness each."""

    def issue_tokens(self) -> IssuedOpaqueTokens:
        session_token = secrets.token_urlsafe(TOKEN_ENTROPY_BYTES)
        csrf_token = secrets.token_urlsafe(TOKEN_ENTROPY_BYTES)
        return IssuedOpaqueTokens(
            session_token=session_token,
            csrf_token=csrf_token,
            session_token_hash=hash_session_token(session_token),
            csrf_token_hash=hash_csrf_token(csrf_token),
        )


def temporary_untested(value: int) -> int:
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    value += 1
    return value
