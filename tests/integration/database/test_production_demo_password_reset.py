from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from vora_oiap.core.config import Settings
from vora_oiap.domain.identity import CsrfTokenHash, SessionTokenHash
from vora_oiap.repositories.postgres.identity import PostgresIdentityRepository
from vora_oiap.repositories.postgres.sessions import PostgresSessionRepository
from vora_oiap.services.passwords import Argon2idPasswordHasher
from vora_oiap.services.production_demo_identity import (
    DEMO_TENANT_ID,
    DEMO_USER_ID,
    PRODUCTION_CONFIRMATION,
    REQUIRED_MIGRATION_REVISION,
    provision_production_demo_identity,
)
from vora_oiap.services.production_demo_password_reset import (
    PASSWORD_RESET_CONFIRMATION,
    ProductionDemoPasswordResetError,
    reset_production_demo_password,
)

INITIAL_PASSWORD = "initial-production-demo-password"
RESET_PASSWORD = "replacement-production-demo-password"


def _provision(session: Session, settings: Settings) -> None:
    provision_production_demo_identity(
        session=session,
        settings=settings,
        explicit_app_env="test",
        confirmation=PRODUCTION_CONFIRMATION,
        expected_db_host=settings.db_host,
        expected_db_name=settings.db_name,
        plaintext_password=INITIAL_PASSWORD,
        correlation_id="password-reset-test-provision",
    )


def _reset(session: Session, settings: Settings, *, now: datetime):
    return reset_production_demo_password(
        session=session,
        settings=settings,
        explicit_app_env="test",
        confirmation=PASSWORD_RESET_CONFIRMATION,
        expected_db_host=settings.db_host,
        expected_db_name=settings.db_name,
        plaintext_password=RESET_PASSWORD,
        correlation_id="password-reset-test",
        now=now,
    )


def test_reset_hashes_password_requires_change_and_revokes_sessions_atomically(
    migrated_engine: Engine,
) -> None:
    settings = Settings(app_env="test")
    reset_at = datetime.now(UTC) + timedelta(minutes=1)
    with Session(migrated_engine) as session, session.begin():
        _provision(session, settings)
        sessions = PostgresSessionRepository(session)
        for marker in (1, 2):
            sessions.create_session(
                tenant_id=DEMO_TENANT_ID,
                user_id=DEMO_USER_ID,
                token_hash=SessionTokenHash(bytes([marker]) * 32),
                csrf_token_hash=CsrfTokenHash(bytes([marker + 64]) * 32),
                authorization_version=1,
                expires_at=reset_at + timedelta(hours=1),
            )

        result = _reset(session, settings, now=reset_at)
        credential = PostgresIdentityRepository(session).get_local_credential(
            tenant_id=DEMO_TENANT_ID,
            user_id=DEMO_USER_ID,
        )
        session_rows = session.execute(
            text(
                """
                SELECT revoked_at, revocation_reason FROM auth_sessions
                WHERE tenant_id = :tenant_id AND user_id = :user_id
                ORDER BY id
                """
            ),
            {"tenant_id": DEMO_TENANT_ID, "user_id": DEMO_USER_ID},
        ).all()
        authorization_version = session.execute(
            text("SELECT authorization_version FROM users WHERE id = :user_id"),
            {"user_id": DEMO_USER_ID},
        ).scalar_one()

        assert result.sessions_revoked == 2
        assert result.must_change_password is True
        assert credential is not None
        assert credential.password_hash.startswith("$argon2id$")
        assert RESET_PASSWORD not in credential.password_hash
        assert credential.must_change_password is True
        assert credential.password_changed_at is None
        assert credential.failed_login_count == 0
        assert credential.locked_until is None
        assert (
            Argon2idPasswordHasher()
            .verify_password(
                password_hash=credential.password_hash,
                plaintext_password=RESET_PASSWORD,
            )
            .is_valid
        )
        assert all(row.revoked_at == reset_at for row in session_rows)
        assert all(
            row.revocation_reason == "production_demo_password_reset" for row in session_rows
        )
        assert authorization_version == 2


def test_reset_refuses_missing_user(migrated_engine: Engine) -> None:
    settings = Settings(app_env="test")
    with Session(migrated_engine) as session, session.begin():
        with pytest.raises(ProductionDemoPasswordResetError, match="demo user"):
            _reset(session, settings, now=datetime.now(UTC))


def test_reset_refuses_missing_credential(migrated_engine: Engine) -> None:
    settings = Settings(app_env="test")
    with Session(migrated_engine) as session, session.begin():
        _provision(session, settings)
        session.execute(
            text("DELETE FROM user_credentials WHERE user_id = :user_id"),
            {"user_id": DEMO_USER_ID},
        )
        with pytest.raises(ProductionDemoPasswordResetError, match="credential state"):
            _reset(session, settings, now=datetime.now(UTC))


def test_reset_refuses_role_permission_mismatch(migrated_engine: Engine) -> None:
    settings = Settings(app_env="test")
    with Session(migrated_engine) as session, session.begin():
        _provision(session, settings)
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
        with pytest.raises(ProductionDemoPasswordResetError, match="role and permission"):
            _reset(session, settings, now=datetime.now(UTC))


def test_reset_refuses_schema_mismatch(migrated_engine: Engine) -> None:
    settings = Settings(app_env="test")
    with Session(migrated_engine) as session, session.begin():
        session.execute(text("UPDATE alembic_version SET version_num = 'unexpected_revision'"))
        with pytest.raises(ProductionDemoPasswordResetError, match="migration revision"):
            _reset(session, settings, now=datetime.now(UTC))
        session.execute(
            text("UPDATE alembic_version SET version_num = :revision"),
            {"revision": REQUIRED_MIGRATION_REVISION},
        )
