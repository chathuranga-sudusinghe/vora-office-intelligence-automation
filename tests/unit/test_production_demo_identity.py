from contextlib import contextmanager
from typing import cast

import pytest
from sqlalchemy.orm import Session

from vora_oiap.cli import provision_production_demo_identity as command
from vora_oiap.core.config import Settings
from vora_oiap.domain.identity import RoleKey
from vora_oiap.services.production_demo_identity import (
    DEMO_TENANT_ID,
    DEMO_TENANT_KEY,
    DEMO_USER_EMAIL,
    DEMO_USER_ID,
    PRODUCTION_CONFIRMATION,
    ProductionDemoProvisioningError,
    ProductionDemoProvisioningResult,
    validate_production_demo_environment,
)


def _production_settings() -> Settings:
    return Settings(
        app_env="production",
        cors_origins=["https://demo.example.test"],
        db_host="oiap.cluster.example.us-east-1.rds.amazonaws.com",
        db_name="oiap_production",
    )


def test_provisioning_requires_explicit_confirmation() -> None:
    settings = _production_settings()

    with pytest.raises(ProductionDemoProvisioningError, match="confirmation"):
        validate_production_demo_environment(
            explicit_app_env="production",
            confirmation=None,
            expected_db_host=settings.db_host,
            expected_db_name=settings.db_name,
            settings=settings,
        )


@pytest.mark.parametrize("app_env", [None, "development", "staging"])
def test_provisioning_refuses_wrong_environment(app_env: str | None) -> None:
    with pytest.raises(ProductionDemoProvisioningError, match="APP_ENV"):
        validate_production_demo_environment(
            explicit_app_env=app_env,
            confirmation=PRODUCTION_CONFIRMATION,
            expected_db_host="localhost",
            expected_db_name="oiap",
            settings=Settings(app_env="development"),
        )


def test_production_requires_exact_rds_target() -> None:
    settings = _production_settings()

    with pytest.raises(ProductionDemoProvisioningError, match="does not match"):
        validate_production_demo_environment(
            explicit_app_env="production",
            confirmation=PRODUCTION_CONFIRMATION,
            expected_db_host="different.example.rds.amazonaws.com",
            expected_db_name=settings.db_name,
            settings=settings,
        )


def test_command_refuses_test_environment_before_loading_settings(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("OIAP_PRODUCTION_DEMO_CONFIRMATION", PRODUCTION_CONFIRMATION)
    monkeypatch.setattr(
        command,
        "get_settings",
        lambda: pytest.fail("settings must not load when CLI environment is refused"),
    )

    assert command.main() == 2
    assert "APP_ENV must be explicitly set to production" in capsys.readouterr().err


def test_command_output_never_contains_password_or_hash(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    secret = "one-use-secret-value"
    password_hash = "$argon2id$must-never-be-output"
    settings = _production_settings()
    result = ProductionDemoProvisioningResult(
        correlation_id="test-correlation",
        tenant_id=DEMO_TENANT_ID,
        tenant_key=DEMO_TENANT_KEY,
        user_id=DEMO_USER_ID,
        normalized_email=DEMO_USER_EMAIL,
        role_key=RoleKey.EMPLOYEE,
        user_created=True,
        credential_created=True,
        role_assigned=True,
        must_change_password=True,
        permission_verified=True,
    )

    class FakeEngine:
        def dispose(self) -> None:
            return None

    @contextmanager
    def fake_session_scope(_factory: object):
        yield cast(Session, object())

    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("OIAP_PRODUCTION_DEMO_CONFIRMATION", PRODUCTION_CONFIRMATION)
    monkeypatch.setenv("OIAP_PRODUCTION_DEMO_EXPECTED_DB_HOST", settings.db_host)
    monkeypatch.setenv("OIAP_PRODUCTION_DEMO_EXPECTED_DB_NAME", settings.db_name)
    monkeypatch.setenv("OIAP_PRODUCTION_DEMO_TEMPORARY_PASSWORD", secret)
    monkeypatch.setattr(command, "get_settings", lambda: settings)
    monkeypatch.setattr(command, "create_database_engine", lambda _settings: FakeEngine())
    monkeypatch.setattr(command, "create_session_factory", lambda _engine: object())
    monkeypatch.setattr(command, "session_scope", fake_session_scope)
    monkeypatch.setattr(command, "provision_production_demo_identity", lambda **_: result)

    assert command.main() == 0
    output = capsys.readouterr()
    rendered = output.out + output.err
    assert secret not in rendered
    assert password_hash not in rendered
    assert "Provisioning completed atomically" in rendered
