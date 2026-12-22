"""Read-only PostgreSQL validation for production demo maintenance commands."""

from __future__ import annotations

from collections.abc import Collection
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session


class PostgresProductionDemoValidationRepository:
    """Validate exact deployment state without performing maintenance writes."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def schema_matches(
        self,
        *,
        required_revision: str,
        required_tables: Collection[str],
    ) -> bool:
        revisions = (
            self._session.execute(text("SELECT version_num FROM alembic_version")).scalars().all()
        )
        if revisions != [required_revision]:
            return False
        existing_tables = set(
            self._session.execute(
                text(
                    """
                    SELECT table_name FROM information_schema.tables
                    WHERE table_schema = current_schema()
                      AND table_name = ANY(:required_tables)
                    """
                ),
                {"required_tables": sorted(required_tables)},
            ).scalars()
        )
        return existing_tables == set(required_tables)

    def tenant_matches(
        self,
        *,
        tenant_id: UUID,
        tenant_key: str,
        display_name: str,
    ) -> bool:
        rows = (
            self._session.execute(
                text(
                    """
                SELECT id, tenant_key, display_name, status
                FROM tenants
                WHERE id = :tenant_id OR tenant_key = :tenant_key
                """
                ),
                {"tenant_id": tenant_id, "tenant_key": tenant_key},
            )
            .mappings()
            .all()
        )
        return len(rows) == 1 and dict(rows[0]) == {
            "id": tenant_id,
            "tenant_key": tenant_key,
            "display_name": display_name,
            "status": "active",
        }

    def credential_count(self, *, tenant_id: UUID, user_id: UUID) -> int:
        return int(
            self._session.execute(
                text(
                    """
                    SELECT count(*) FROM user_credentials
                    WHERE tenant_id = :tenant_id AND user_id = :user_id
                    """
                ),
                {"tenant_id": tenant_id, "user_id": user_id},
            ).scalar_one()
        )
