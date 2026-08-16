"""Tests for typed application settings."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings, get_settings

SETTING_NAMES = (
    "APP_NAME",
    "APP_ENV",
    "APP_VERSION",
    "LOG_LEVEL",
    "API_PREFIX",
    "CORS_ORIGINS",
    "DATABASE_URL",
    "DATABASE_POOL_SIZE",
    "DATABASE_CONNECT_TIMEOUT_SECONDS",
    "EMBEDDING_DIMENSION",
)


def _clear_settings_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in SETTING_NAMES:
        monkeypatch.delenv(name, raising=False)
    get_settings.cache_clear()


def test_settings_load_safe_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_settings_environment(monkeypatch)

    settings = get_settings()

    assert settings.app_name == "office-intelligence-automation-platform-oiap"
    assert settings.app_env == "development"
    assert settings.app_version == "0.1.0"
    assert settings.log_level == "INFO"
    assert settings.api_prefix == "/api/v1"
    assert settings.cors_origins == ["http://localhost:3000"]
    assert settings.database_url.get_secret_value().endswith("/oiap")
    assert settings.database_pool_size == 5
    assert settings.database_connect_timeout_seconds == 5
    assert settings.embedding_dimension == 1536


def test_environment_variables_override_defaults(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_settings_environment(monkeypatch)
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("API_PREFIX", "/test/v1")
    monkeypatch.setenv("CORS_ORIGINS", '["https://example.com"]')

    settings = get_settings()

    assert settings.app_env == "test"
    assert settings.log_level == "DEBUG"
    assert settings.api_prefix == "/test/v1"
    assert settings.cors_origins == ["https://example.com"]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("app_env", "unknown"),
        ("app_version", "latest"),
        ("log_level", "VERBOSE"),
        ("api_prefix", "api/v1"),
        ("cors_origins", ["*"]),
        ("cors_origins", ["https://example.com/path"]),
    ],
)
def test_invalid_configuration_fails_clearly(field: str, value: object) -> None:
    with pytest.raises(ValidationError):
        Settings(**{field: value})  # type: ignore[arg-type]


def test_settings_cache_can_be_reset_for_environment_overrides(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_settings_environment(monkeypatch)
    first = get_settings()
    monkeypatch.setenv("APP_ENV", "test")

    assert get_settings() is first

    get_settings.cache_clear()
    assert get_settings().app_env == "test"
