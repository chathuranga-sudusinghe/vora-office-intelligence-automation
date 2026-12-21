"""Password hashing boundary with an Argon2id implementation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from argon2 import PasswordHasher as Argon2Hasher
from argon2.exceptions import InvalidHashError, VerificationError
from argon2.low_level import Type


@dataclass(frozen=True, slots=True)
class PasswordVerification:
    """Safe password verification result without hash or failure detail."""

    is_valid: bool
    needs_rehash: bool = False


class PasswordHasher(Protocol):
    """Replaceable password hashing boundary used by authentication services."""

    def hash_password(self, plaintext_password: str) -> str: ...

    def verify_password(
        self,
        *,
        password_hash: str,
        plaintext_password: str,
    ) -> PasswordVerification: ...


class Argon2idPasswordHasher:
    """Hash and verify passwords using argon2-cffi's Argon2id defaults."""

    def __init__(self) -> None:
        self._hasher = Argon2Hasher(type=Type.ID)

    def hash_password(self, plaintext_password: str) -> str:
        return self._hasher.hash(plaintext_password)

    def verify_password(
        self,
        *,
        password_hash: str,
        plaintext_password: str,
    ) -> PasswordVerification:
        try:
            self._hasher.verify(password_hash, plaintext_password)
        except (InvalidHashError, VerificationError):
            return PasswordVerification(is_valid=False)
        return PasswordVerification(
            is_valid=True,
            needs_rehash=self._hasher.check_needs_rehash(password_hash),
        )
