"""Reset the deterministic production demo password in a one-off task."""

from __future__ import annotations

import os
import sys
from uuid import uuid4

from vora_oiap.core.config import get_settings
from vora_oiap.core.database import (
    create_database_engine,
    create_session_factory,
    session_scope,
)
from vora_oiap.services.production_demo_password_reset import (
    PASSWORD_RESET_CONFIRMATION,
    ProductionDemoPasswordResetError,
    reset_production_demo_password,
    validate_production_demo_password_reset_environment,
)


def main() -> int:
    """Validate before connecting, reset atomically, and print safe fields only."""
    explicit_app_env = os.getenv("APP_ENV")
    normalized_env = None if explicit_app_env is None else explicit_app_env.strip().lower()
    confirmation = os.getenv(
        "OIAP_PRODUCTION_DEMO_PASSWORD_RESET_CONFIRMATION"
    )
    if normalized_env != "production":
        print(
            "PASSWORD RESET REFUSED: APP_ENV must be explicitly set to production",
            file=sys.stderr,
        )
        return 2
    if confirmation != PASSWORD_RESET_CONFIRMATION:
        print(
            "PASSWORD RESET REFUSED: explicit confirmation is missing",
            file=sys.stderr,
        )
        return 2

    try:
        settings = get_settings()
    except Exception:
        print(
            "PASSWORD RESET REFUSED: application configuration is invalid",
            file=sys.stderr,
        )
        return 2

    expected_db_host = os.getenv("OIAP_PRODUCTION_DEMO_EXPECTED_DB_HOST")
    expected_db_name = os.getenv("OIAP_PRODUCTION_DEMO_EXPECTED_DB_NAME")
    password = os.getenv("OIAP_PRODUCTION_DEMO_TEMPORARY_PASSWORD")
    correlation_id = os.getenv("OIAP_PRODUCTION_DEMO_PASSWORD_RESET_CORRELATION_ID") or (
        f"production-demo-password-reset-{uuid4()}"
    )
    try:
        validate_production_demo_password_reset_environment(
            explicit_app_env=explicit_app_env,
            confirmation=confirmation,
            expected_db_host=expected_db_host,
            expected_db_name=expected_db_name,
            settings=settings,
        )
        if password is None or not password.strip():
            raise ProductionDemoPasswordResetError(
                "OIAP_PRODUCTION_DEMO_TEMPORARY_PASSWORD must be non-blank"
            )
    except ProductionDemoPasswordResetError as error:
        print(f"PASSWORD RESET REFUSED: {error}", file=sys.stderr)
        return 2

    engine = create_database_engine(settings)
    factory = create_session_factory(engine)
    try:
        with session_scope(factory) as session:
            result = reset_production_demo_password(
                session=session,
                settings=settings,
                explicit_app_env=explicit_app_env,
                confirmation=confirmation,
                expected_db_host=expected_db_host,
                expected_db_name=expected_db_name,
                plaintext_password=password,
                correlation_id=correlation_id,
            )
    except Exception as error:
        print(
            f"PASSWORD RESET FAILED: {type(error).__name__}; transaction rolled back",
            file=sys.stderr,
        )
        return 1
    finally:
        engine.dispose()

    print(f"Correlation ID: {result.correlation_id}")
    print(f"Tenant/company identifier: {result.tenant_id}")
    print(f"Demo email: {result.normalized_email}")
    print(f"Password reset completed; must_change_password={result.must_change_password}")
    print(f"Sessions revoked: {result.sessions_revoked}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
