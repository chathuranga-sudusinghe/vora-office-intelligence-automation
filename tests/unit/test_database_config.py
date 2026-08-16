"""Tests for safe PostgreSQL configuration."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_database_configuration_accepts_psycopg_url() -> None:
    settings = Settings(
        database_url="postgresql+psycopg://user:secret@db.example.test:5432/oiap_test",
        database_pool_size=3,
        database_connect_timeout_seconds=2,
        embedding_dimension=4,
    )

    assert settings.database_pool_size == 3
    assert settings.database_connect_timeout_seconds == 2
    assert settings.embedding_dimension == 4
    assert settings.database_url.get_secret_value().endswith("/oiap_test")


@pytest.mark.parametrize(
    "database_url",
    [
        "sqlite:///oiap.db",
        "postgresql://localhost/oiap",
        "postgresql+psycopg:///oiap",
        "postgresql+psycopg://localhost",
        "postgresql+psycopg://localhost/database/extra",
        "postgresql+psycopg://localhost/oiap#fragment",
    ],
)
def test_invalid_database_configuration_fails(database_url: str) -> None:
    with pytest.raises(ValidationError):
        Settings(database_url=database_url)


def test_database_credentials_are_redacted_from_settings_representation() -> None:
    password = "do-not-display-this-password"
    settings = Settings(
        database_url=f"postgresql+psycopg://user:{password}@localhost/oiap"
    )

    assert password not in repr(settings)
    assert password not in str(settings.model_dump())
