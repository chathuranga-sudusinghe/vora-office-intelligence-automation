"""Provision the deterministic OIAP development/test browser identity.

Usage:
    APP_ENV=development OIAP_DEV_BOOTSTRAP_PASSWORD=... \
        python -m vora_oiap.cli.bootstrap_dev_identity
"""

from __future__ import annotations

import os
import sys

from vora_oiap.core.config import get_settings
from vora_oiap.core.database import (
    create_database_engine,
    create_session_factory,
    session_scope,
)
from vora_oiap.services.dev_identity_bootstrap import (
    DevIdentityBootstrapError,
    bootstrap_dev_identity,
    safe_database_target,
    validate_dev_bootstrap_environment,
)


def main() -> int:
    """Validate configuration, provision atomically, and print only safe fields."""
    explicit_app_env = os.getenv("APP_ENV")
    normalized_env = (
        None if explicit_app_env is None else explicit_app_env.strip().lower()
    )
    if normalized_env not in {"development", "test"}:
        print(
            "BOOTSTRAP REFUSED: APP_ENV must be explicitly set to development or test",
            file=sys.stderr,
        )
        return 2

    try:
        settings = get_settings()
    except Exception:
        print("BOOTSTRAP REFUSED: application configuration is invalid", file=sys.stderr)
        return 2
    password = os.getenv("OIAP_DEV_BOOTSTRAP_PASSWORD")

    try:
        validate_dev_bootstrap_environment(
            explicit_app_env=explicit_app_env,
            settings=settings,
        )
        if password is None or not password.strip():
            raise DevIdentityBootstrapError(
                "OIAP_DEV_BOOTSTRAP_PASSWORD must be set to a non-blank synthetic password"
            )
    except DevIdentityBootstrapError as error:
        print(f"BOOTSTRAP REFUSED: {error}", file=sys.stderr)
        return 2

    print(f"Development bootstrap database: {safe_database_target(settings)}")
    engine = create_database_engine(settings)
    factory = create_session_factory(engine)
    try:
        with session_scope(factory) as session:
            result = bootstrap_dev_identity(
                session=session,
                settings=settings,
                explicit_app_env=explicit_app_env,
                plaintext_password=password,
            )
    except Exception as error:
        print(
            f"BOOTSTRAP FAILED: {type(error).__name__}; transaction rolled back",
            file=sys.stderr,
        )
        return 1
    finally:
        engine.dispose()

    state = "created" if result.user_created else "already existed; credentials reset"
    print(f"Tenant/company identifier: {result.tenant_id}")
    print(f"Synthetic email: {result.normalized_email}")
    print(f"Synthetic user: {state}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
