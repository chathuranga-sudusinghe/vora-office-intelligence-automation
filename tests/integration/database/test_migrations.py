"""Alembic migration tests against PostgreSQL with pgvector."""

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, inspect, text

from app.core.config import get_settings

EXPECTED_TABLES = {
    "alembic_version",
    "approval_decisions",
    "audit_events",
    "chunks",
    "document_versions",
    "documents",
    "embedding_sets",
    "embeddings",
}


def test_migration_upgrade_and_pgvector_extension(
    postgres_engine: Engine,
    postgres_url: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATABASE_URL", postgres_url)
    get_settings.cache_clear()
    configuration = Config("alembic.ini")
    command.downgrade(configuration, "base")
    command.upgrade(configuration, "head")

    assert EXPECTED_TABLES <= set(inspect(postgres_engine).get_table_names())
    with postgres_engine.connect() as connection:
        extension_version = connection.scalar(
            text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
        )
    assert extension_version is not None

    command.downgrade(configuration, "base")
    assert not (EXPECTED_TABLES - {"alembic_version"}) & set(
        inspect(postgres_engine).get_table_names()
    )
    get_settings.cache_clear()
