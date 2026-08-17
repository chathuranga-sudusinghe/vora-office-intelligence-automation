"""Typed application configuration."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

AppEnvironment = Literal["development", "test", "staging", "production"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]

DEFAULT_OPENAI_MODEL = "gpt-5-mini"
DEFAULT_OPENAI_EMBEDDING_MODEL = "text-embedding-3-small"


class Settings(BaseSettings):
    """Validated application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = Field(
        default="office-intelligence-automation-platform-oiap",
        min_length=1,
        max_length=120,
    )
    app_env: AppEnvironment = "development"
    app_version: str = Field(default="0.1.0", pattern=r"^\d+\.\d+\.\d+$")
    log_level: LogLevel = "INFO"
    api_prefix: str = "/api/v1"
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:3000"]
    )
    database_url: SecretStr = SecretStr(
        "postgresql+psycopg://oiap:change-me@localhost:5432/oiap"
    )
    database_pool_size: int = Field(default=5, ge=1, le=50)
    database_connect_timeout_seconds: int = Field(default=5, ge=1, le=60)
    embedding_dimension: int = Field(default=1536, ge=1, le=65535)
    openai_api_key: SecretStr | None = None
    openai_model: str = Field(
        default=DEFAULT_OPENAI_MODEL,
        min_length=1,
        max_length=120,
    )
    openai_embedding_model: str = Field(
        default=DEFAULT_OPENAI_EMBEDDING_MODEL,
        min_length=1,
        max_length=120,
    )

    @field_validator(
        "app_name",
        "app_version",
        "openai_model",
        "openai_embedding_model",
        mode="before",
    )
    @classmethod
    def reject_blank_strings(cls, value: object) -> object:
        """Reject values that contain only whitespace."""
        if isinstance(value, str) and not value.strip():
            raise ValueError("value must not be blank")
        return value

    @field_validator("api_prefix")
    @classmethod
    def validate_api_prefix(cls, value: str) -> str:
        """Require one normalized, absolute API path prefix."""
        if not value.startswith("/"):
            raise ValueError("API_PREFIX must start with '/'")
        if value == "/" or value.endswith("/"):
            raise ValueError("API_PREFIX must not be '/' or end with '/'")
        if "//" in value or any(character.isspace() for character in value):
            raise ValueError("API_PREFIX must be a normalized path without whitespace")
        return value

    @field_validator("cors_origins")
    @classmethod
    def validate_cors_origins(cls, values: list[str]) -> list[str]:
        """Validate explicit browser origins; wildcard origins are forbidden."""
        if not values:
            raise ValueError("CORS_ORIGINS must contain at least one origin")

        normalized: list[str] = []
        for value in values:
            if value == "*":
                raise ValueError("wildcard CORS origins are not allowed")
            parsed = urlsplit(value)
            if (
                parsed.scheme not in {"http", "https"}
                or not parsed.netloc
                or parsed.username is not None
                or parsed.password is not None
                or parsed.query
                or parsed.fragment
                or parsed.path not in {"", "/"}
            ):
                raise ValueError(f"invalid CORS origin: {value!r}")
            normalized.append(value.rstrip("/"))

        if len(set(normalized)) != len(normalized):
            raise ValueError("CORS_ORIGINS must not contain duplicates")
        return normalized

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: SecretStr) -> SecretStr:
        """Require an explicit Psycopg PostgreSQL URL without exposing credentials."""
        raw_value = value.get_secret_value()
        parsed = urlsplit(raw_value)
        database_name = parsed.path.lstrip("/")
        if parsed.scheme != "postgresql+psycopg":
            raise ValueError("DATABASE_URL must use the postgresql+psycopg scheme")
        if not parsed.hostname:
            raise ValueError("DATABASE_URL must include a hostname")
        if not database_name or "/" in database_name:
            raise ValueError("DATABASE_URL must include one database name")
        if parsed.fragment:
            raise ValueError("DATABASE_URL must not include a fragment")
        return value


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return one immutable-by-convention settings instance per process."""
    return Settings()
