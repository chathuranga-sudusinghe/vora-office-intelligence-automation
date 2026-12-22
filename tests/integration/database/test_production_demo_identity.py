from uuid import uuid4

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from vora_oiap.core.config import Settings
from vora_oiap.services.passwords import Argon2idPasswordHasher
from vora_oiap.services.production_demo_identity import (
    DEMO_DEPARTMENT_ID,
    DEMO_TENANT_ID,
    DEMO_USER_EMAIL,
    DEMO_USER_ID,
    PRODUCTION_CONFIRMATION,
    REQUIRED_MIGRATION_REVISION,
    ProductionDemoProvisioningError,
    provision_production_demo_identity,
)

PASSWORD = "one-time-production-demo-password"


def _provision(session: Session, settings: Settings, correlation_id: str):
    return provision_production_demo_identity(
        session=session,
        settings=settings,
        explicit_app_env="test",
        confirmation=PRODUCTION_CONFIRMATION,
        expected_db_host=settings.db_host,
        expected_db_name=settings.db_name,
        plaintext_password=PASSWORD,
        correlation_id=correlation_id,
    )


def test_provisions_exact_identity_idempotently_with_first_login_password(
    migrated_engine: Engine,
) -> None:
    settings = Settings(app_env="test")
    with Session(migrated_engine) as session, session.begin():
        first = _provision(session, settings, "demo-provision-first")
        credential_hash = session.execute(
            text("SELECT password_hash FROM user_credentials WHERE user_id = :user_id"),
            {"user_id": DEMO_USER_ID},
        ).scalar_one()
        second = _provision(session, settings, "demo-provision-second")
        counts = session.execute(
            text(
                """
                SELECT
                  (SELECT count(*) FROM departments WHERE id = :department_id),
                  (SELECT count(*) FROM users WHERE id = :user_id),
                  (SELECT count(*) FROM user_credentials WHERE user_id = :user_id),
                  (SELECT count(*) FROM user_role_assignments WHERE user_id = :user_id)
                """
            ),
            {"department_id": DEMO_DEPARTMENT_ID, "user_id": DEMO_USER_ID},
        ).one()

        assert first.user_created and first.credential_created and first.role_assigned
        assert not second.user_created
        assert not second.credential_created
        assert not second.role_assigned
        assert second.must_change_password
        assert second.permission_verified
        assert counts == (1, 1, 1, 1)
        assert credential_hash.startswith("$argon2id$")
        assert PASSWORD not in credential_hash
        assert (
            Argon2idPasswordHasher()
            .verify_password(password_hash=credential_hash, plaintext_password=PASSWORD)
            .is_valid
        )
        assert (
            session.execute(
                text("SELECT password_hash FROM user_credentials WHERE user_id = :user_id"),
                {"user_id": DEMO_USER_ID},
            ).scalar_one()
            == credential_hash
        )


def test_refuses_schema_revision_mismatch(migrated_engine: Engine) -> None:
    settings = Settings(app_env="test")
    with Session(migrated_engine) as session, session.begin():
        session.execute(text("UPDATE alembic_version SET version_num = 'unexpected_revision'"))
        with pytest.raises(ProductionDemoProvisioningError, match="migration revision"):
            _provision(session, settings, "schema-mismatch")
        session.execute(
            text("UPDATE alembic_version SET version_num = :revision"),
            {"revision": REQUIRED_MIGRATION_REVISION},
        )


def test_refuses_department_identifier_collision(migrated_engine: Engine) -> None:
    settings = Settings(app_env="test")
    with Session(migrated_engine) as session, session.begin():
        session.execute(
            text(
                """
                INSERT INTO departments (id, tenant_id, department_key, display_name)
                VALUES (:id, :tenant_id, 'occupied', 'Occupied')
                """
            ),
            {"id": DEMO_DEPARTMENT_ID, "tenant_id": DEMO_TENANT_ID},
        )
        with pytest.raises(ProductionDemoProvisioningError, match="department"):
            _provision(session, settings, "department-collision")


def test_refuses_unexpected_existing_user(migrated_engine: Engine) -> None:
    settings = Settings(app_env="test")
    with Session(migrated_engine) as session, session.begin():
        session.execute(
            text(
                """
                INSERT INTO users (
                    id, tenant_id, email, normalized_email, display_name,
                    status, created_by_actor_ref, creation_correlation_id
                ) VALUES (
                    :id, :tenant_id, :email, :email, 'Unexpected',
                    'active', 'test', 'test'
                )
                """
            ),
            {"id": uuid4(), "tenant_id": DEMO_TENANT_ID, "email": DEMO_USER_EMAIL},
        )
        with pytest.raises(ProductionDemoProvisioningError, match="user identifier or email"):
            _provision(session, settings, "user-collision")


def test_refuses_role_permission_mismatch(migrated_engine: Engine) -> None:
    settings = Settings(app_env="test")
    with Session(migrated_engine) as session, session.begin():
        _provision(session, settings, "initial-provision")
        session.execute(
            text(
                """
                DELETE FROM role_permissions
                WHERE role_id = (SELECT id FROM roles WHERE role_key = 'employee')
                  AND permission_id = (
                    SELECT id FROM permissions WHERE permission_key = 'hr_chat.use'
                  )
                """
            )
        )
        with pytest.raises(ProductionDemoProvisioningError, match="role and permission"):
            _provision(session, settings, "permission-mismatch")
