"""Fixtures for an explicitly configured disposable PostgreSQL database."""

from __future__ import annotations

import os
from collections.abc import Iterator

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import OperationalError

from app.core.config import get_settings


def _test_database_url() -> str:
    value = os.getenv("TEST_DATABASE_URL")
    if not value:
        pytest.skip(
            "TEST_DATABASE_URL is required for real PostgreSQL/pgvector integration tests",
            allow_module_level=True,
        )
    if not value.startswith("postgresql+psycopg://"):
        pytest.fail("TEST_DATABASE_URL must use postgresql+psycopg")
    return value


@pytest.fixture(scope="session")
def postgres_url() -> str:
    return _test_database_url()


@pytest.fixture(scope="session")
def postgres_engine(postgres_url: str) -> Iterator[Engine]:
    engine = create_engine(postgres_url, pool_pre_ping=True, hide_parameters=True)
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except OperationalError as error:
        engine.dispose()
        pytest.fail(f"Configured PostgreSQL test database is unavailable: {type(error).__name__}")
    yield engine
    engine.dispose()


@pytest.fixture()
def migrated_engine(
    postgres_engine: Engine,
    postgres_url: str,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[Engine]:
    monkeypatch.setenv("DATABASE_URL", postgres_url)
    get_settings.cache_clear()
    configuration = Config("alembic.ini")
    command.downgrade(configuration, "base")
    command.upgrade(configuration, "head")
    yield postgres_engine
    command.downgrade(configuration, "base")
    get_settings.cache_clear()
