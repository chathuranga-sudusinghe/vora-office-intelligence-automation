from vora_oiap.services.passwords import Argon2idPasswordHasher


def test_argon2id_password_hashing_and_safe_verification() -> None:
    hasher = Argon2idPasswordHasher()
    password_hash = hasher.hash_password("synthetic-test-password")

    assert password_hash.startswith("$argon2id$")
    assert hasher.verify_password(
        password_hash=password_hash,
        plaintext_password="synthetic-test-password",
    ).is_valid
    assert not hasher.verify_password(
        password_hash=password_hash,
        plaintext_password="incorrect-password",
    ).is_valid
    assert "synthetic-test-password" not in password_hash


def test_invalid_password_hash_returns_safe_failure() -> None:
    result = Argon2idPasswordHasher().verify_password(
        password_hash="not-an-argon2-hash",
        plaintext_password="synthetic-test-password",
    )

    assert not result.is_valid
    assert not result.needs_rehash
