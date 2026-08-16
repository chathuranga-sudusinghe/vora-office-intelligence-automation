"""Unit tests for safe database engine behavior."""

from typing import Any, cast

import pytest
from sqlalchemy import Engine
from sqlalchemy.exc import OperationalError

from app.core.config import Settings
from app.core.database import (
    DatabaseUnavailableError,
    create_database_engine,
    verify_database_connection,
)


def test_engine_configuration_hides_password_and_parameters() -> None:
    password = "engine-secret"
    engine = create_database_engine(
        Settings(
            database_url=f"postgresql+psycopg://user:{password}@localhost/oiap"
        )
    )
    try:
        assert password not in repr(engine.url)
        assert engine.hide_parameters is True
    finally:
        engine.dispose()


def test_database_unavailable_error_is_credential_safe() -> None:
    class UnavailableEngine:
        def connect(self) -> Any:
            raise OperationalError(
                "connect",
                {},
                RuntimeError("postgresql+psycopg://user:secret@localhost/oiap"),
            )

    with pytest.raises(DatabaseUnavailableError) as captured:
        verify_database_connection(cast(Engine, UnavailableEngine()))

    assert str(captured.value) == "PostgreSQL is unavailable"
    assert "secret" not in str(captured.value)
