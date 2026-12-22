from typing import cast

import pytest
from sqlalchemy.orm import Session

from vora_oiap.cli import bootstrap_dev_identity as bootstrap_command
from vora_oiap.core.config import Settings
from vora_oiap.services.dev_identity_bootstrap import (
    DevIdentityBootstrapError,
    bootstrap_dev_identity,
    safe_database_target,
    validate_dev_bootstrap_environment,
)


def test_bootstrap_refuses_production() -> None:
    settings = Settings(
        app_env="production",
        cors_origins=["https://oiap.example.test"],
    )

    with pytest.raises(
        DevIdentityBootstrapError,
        match="APP_ENV must be explicitly set to development or test",
    ):
        validate_dev_bootstrap_environment(
            explicit_app_env="production",
            settings=settings,
        )


def test_command_refuses_production_before_loading_settings(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setattr(
        bootstrap_command,
        "get_settings",
        lambda: pytest.fail("settings must not load for a refused environment"),
    )

    assert bootstrap_command.main() == 2
    assert "BOOTSTRAP REFUSED" in capsys.readouterr().err


def test_bootstrap_requires_explicit_environment() -> None:
    with pytest.raises(
        DevIdentityBootstrapError,
        match="APP_ENV must be explicitly set",
    ):
        validate_dev_bootstrap_environment(
            explicit_app_env=None,
            settings=Settings(app_env="development"),
        )


def test_bootstrap_refuses_suspicious_database_target() -> None:
    settings = Settings(app_env="test", db_name="oiap_staging")

    with pytest.raises(DevIdentityBootstrapError, match="appears to reference"):
        validate_dev_bootstrap_environment(
            explicit_app_env="test",
            settings=settings,
        )


def test_bootstrap_rejects_missing_password_before_database_access() -> None:
    with pytest.raises(
        DevIdentityBootstrapError,
        match="OIAP_DEV_BOOTSTRAP_PASSWORD",
    ):
        bootstrap_dev_identity(
            session=cast(Session, object()),
            settings=Settings(app_env="development"),
            explicit_app_env="development",
            plaintext_password=None,
        )


def test_safe_database_target_hides_password() -> None:
    settings = Settings(
        app_env="development",
        db_password="synthetic-database-secret",
    )

    rendered = safe_database_target(settings)

    assert "synthetic-database-secret" not in rendered
    assert "***" in rendered
