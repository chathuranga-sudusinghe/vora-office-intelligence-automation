"""Provision the single production demo identity in an explicitly targeted task."""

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
from vora_oiap.services.production_demo_identity import (
    PRODUCTION_CONFIRMATION,
    ProductionDemoProvisioningError,
    provision_production_demo_identity,
    validate_production_demo_environment,
)


def main() -> int:
    """Validate before connecting, provision atomically, and emit a safe summary."""
    explicit_app_env = os.getenv("APP_ENV")
    normalized_env = None if explicit_app_env is None else explicit_app_env.strip().lower()
    confirmation = os.getenv("OIAP_PRODUCTION_DEMO_CONFIRMATION")
    if normalized_env != "production":
        print(
            "PROVISIONING REFUSED: APP_ENV must be explicitly set to production",
            file=sys.stderr,
        )
        return 2
    if confirmation != PRODUCTION_CONFIRMATION:
        print("PROVISIONING REFUSED: explicit confirmation is missing", file=sys.stderr)
        return 2

    try:
        settings = get_settings()
    except Exception:
        print("PROVISIONING REFUSED: application configuration is invalid", file=sys.stderr)
        return 2

    expected_db_host = os.getenv("OIAP_PRODUCTION_DEMO_EXPECTED_DB_HOST")
    expected_db_name = os.getenv("OIAP_PRODUCTION_DEMO_EXPECTED_DB_NAME")
    password = os.getenv("OIAP_PRODUCTION_DEMO_TEMPORARY_PASSWORD")
    correlation_id = os.getenv("OIAP_PRODUCTION_DEMO_CORRELATION_ID") or (
        f"production-demo-{uuid4()}"
    )
    try:
        validate_production_demo_environment(
            explicit_app_env=explicit_app_env,
            confirmation=confirmation,
            expected_db_host=expected_db_host,
            expected_db_name=expected_db_name,
            settings=settings,
        )
        if password is None or not password.strip():
            raise ProductionDemoProvisioningError(
                "OIAP_PRODUCTION_DEMO_TEMPORARY_PASSWORD must be non-blank"
            )
    except ProductionDemoProvisioningError as error:
        print(f"PROVISIONING REFUSED: {error}", file=sys.stderr)
        return 2

    engine = create_database_engine(settings)
    factory = create_session_factory(engine)
    try:
        with session_scope(factory) as session:
            result = provision_production_demo_identity(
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
            f"PROVISIONING FAILED: {type(error).__name__}; transaction rolled back",
            file=sys.stderr,
        )
        return 1
    finally:
        engine.dispose()

    print(f"Correlation ID: {result.correlation_id}")
    print(f"Tenant/company identifier: {result.tenant_id}")
    print(f"Demo email: {result.normalized_email}")
    print(f"Role: {result.role_key.value}")
    print(f"First-login password change required: {result.must_change_password}")
    print(f"HR chat permission verified: {result.permission_verified}")
    print("Provisioning completed atomically")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
