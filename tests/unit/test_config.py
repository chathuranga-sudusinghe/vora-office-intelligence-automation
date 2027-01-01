"""Tests for typed application settings."""

import pytest
from pydantic import SecretStr, ValidationError

from vora_oiap.core.config import (
    DEFAULT_OPENAI_EMBEDDING_MODEL,
    DEFAULT_OPENAI_MODEL,
    Settings,
    get_settings,
)

SETTING_NAMES = (
    "APP_NAME",
    "APP_ENV",
    "APP_VERSION",
    "LOG_LEVEL",
    "API_PREFIX",
    "CORS_ORIGINS",
    "DB_HOST",
    "DB_PORT",
    "DB_NAME",
    "DB_USER",
    "DB_PASSWORD",
    "DATABASE_POOL_SIZE",
    "DATABASE_CONNECT_TIMEOUT_SECONDS",
    "EMBEDDING_DIMENSION",
    "SESSION_ABSOLUTE_TTL_SECONDS",
    "SESSION_LAST_SEEN_UPDATE_INTERVAL_SECONDS",
    "FAILED_LOGIN_THRESHOLD",
    "LOCKOUT_DURATION_SECONDS",
    "LOGIN_RATE_LIMIT_REQUESTS",
    "LOGIN_RATE_LIMIT_WINDOW_SECONDS",
    "AUTH_COOKIE_SECURE",
    "AUTH_COOKIE_SAMESITE",
    "OPENAI_API_KEY",
    "OPENAI_MODEL",
    "OPENAI_EMBEDDING_MODEL",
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
    assert settings.database_url.get_secret_value().startswith("postgresql+psycopg://")
    assert settings.database_pool_size == 5
    assert settings.database_connect_timeout_seconds == 5
    assert settings.embedding_dimension == 1536
    assert settings.session_absolute_ttl_seconds == 28800
    assert settings.session_last_seen_update_interval_seconds == 300
    assert settings.failed_login_threshold == 5
    assert settings.lockout_duration_seconds == 900
    assert settings.login_rate_limit_requests == 10
    assert settings.login_rate_limit_window_seconds == 60
    assert settings.effective_auth_cookie_secure is False
    assert settings.auth_session_cookie_name == "oiap-session"
    assert settings.auth_cookie_samesite == "lax"
    assert settings.auth_trusted_origins == frozenset({"http://localhost:3000"})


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


def test_authentication_policy_environment_overrides(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_settings_environment(monkeypatch)
    monkeypatch.setenv("SESSION_ABSOLUTE_TTL_SECONDS", "3600")
    monkeypatch.setenv("SESSION_LAST_SEEN_UPDATE_INTERVAL_SECONDS", "60")
    monkeypatch.setenv("FAILED_LOGIN_THRESHOLD", "3")
    monkeypatch.setenv("LOCKOUT_DURATION_SECONDS", "600")
    monkeypatch.setenv("LOGIN_RATE_LIMIT_REQUESTS", "20")
    monkeypatch.setenv("LOGIN_RATE_LIMIT_WINDOW_SECONDS", "120")
    monkeypatch.setenv("AUTH_COOKIE_SECURE", "true")
    monkeypatch.setenv("AUTH_COOKIE_SAMESITE", "strict")

    settings = get_settings()

    assert settings.session_absolute_ttl_seconds == 3600
    assert settings.session_last_seen_update_interval_seconds == 60
    assert settings.failed_login_threshold == 3
    assert settings.lockout_duration_seconds == 600
    assert settings.login_rate_limit_requests == 20
    assert settings.login_rate_limit_window_seconds == 120
    assert settings.effective_auth_cookie_secure is True
    assert settings.auth_cookie_samesite == "strict"
    assert settings.auth_session_cookie_name == "__Host-oiap-session"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("app_env", "unknown"),
        ("app_version", "latest"),
        ("log_level", "VERBOSE"),
        ("api_prefix", "api/v1"),
        ("cors_origins", ["*"]),
        ("cors_origins", ["https://example.com/path"]),
        ("session_absolute_ttl_seconds", 299),
        ("failed_login_threshold", 0),
        ("lockout_duration_seconds", 0),
        ("login_rate_limit_requests", 0),
        ("login_rate_limit_window_seconds", 0),
        ("auth_cookie_samesite", "none"),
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


@pytest.mark.parametrize("app_env", ["staging", "production"])
def test_deployed_environments_always_use_secure_host_cookies(app_env: str) -> None:
    settings = Settings(
        app_env=app_env,  # type: ignore[arg-type]
        cors_origins=["https://app.example.test"],
    )

    assert settings.effective_auth_cookie_secure is True
    assert settings.auth_session_cookie_name.startswith("__Host-")


@pytest.mark.parametrize("app_env", ["staging", "production"])
def test_deployed_environments_reject_non_https_origins(app_env: str) -> None:
    with pytest.raises(ValidationError, match="must use HTTPS"):
        Settings(
            app_env=app_env,  # type: ignore[arg-type]
            cors_origins=["http://app.example.test"],
        )


def test_wildcard_trusted_origin_is_rejected() -> None:
    with pytest.raises(ValidationError, match="wildcard CORS origins"):
        Settings(cors_origins=["*"])


def test_openai_settings_default_safely_without_a_credential(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Defaults are read without any .env file so a real local .env cannot skew them."""
    _clear_settings_environment(monkeypatch)

    settings = Settings(_env_file=None)  # type: ignore[call-arg]

    assert settings.openai_api_key is None
    assert settings.openai_model == DEFAULT_OPENAI_MODEL == "gpt-5-mini"
    assert (
        settings.openai_embedding_model
        == DEFAULT_OPENAI_EMBEDDING_MODEL
        == "text-embedding-3-small"
    )


def test_openai_environment_variables_override_defaults(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_settings_environment(monkeypatch)
    monkeypatch.setenv("OPENAI_API_KEY", "test-api-key-not-a-real-secret")
    monkeypatch.setenv("OPENAI_MODEL", "gpt-test-model")

    settings = get_settings()

    assert settings.openai_model == "gpt-test-model"
    assert settings.openai_api_key is not None
    assert settings.openai_api_key.get_secret_value() == "test-api-key-not-a-real-secret"


def test_the_openai_api_key_is_masked_in_representations(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_settings_environment(monkeypatch)
    secret = "test-api-key-not-a-real-secret"
    monkeypatch.setenv("OPENAI_API_KEY", secret)

    settings = get_settings()

    assert isinstance(settings.openai_api_key, SecretStr)
    assert secret not in repr(settings)
    assert secret not in str(settings)
    assert secret not in str(settings.model_dump())


@pytest.mark.parametrize("openai_model", ["", "   "])
def test_a_blank_openai_model_is_rejected(openai_model: str) -> None:
    with pytest.raises(ValidationError):
        Settings(openai_model=openai_model)


@pytest.mark.parametrize("openai_embedding_model", ["", "   "])
def test_a_blank_openai_embedding_model_is_rejected(
    openai_embedding_model: str,
) -> None:
    with pytest.raises(ValidationError):
        Settings(openai_embedding_model=openai_embedding_model)


def test_the_openai_embedding_model_can_be_overridden_by_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_settings_environment(monkeypatch)
    monkeypatch.setenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-large")
    monkeypatch.setenv("EMBEDDING_DIMENSION", "3072")

    settings = get_settings()

    assert settings.openai_embedding_model == "text-embedding-3-large"
    assert settings.embedding_dimension == 3072
