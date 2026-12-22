"""Fail-closed password reset for the deterministic production demo identity."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.orm import Session

from vora_oiap.core.config import Settings
from vora_oiap.domain.identity import AccountStatus, PermissionKey, RoleKey
from vora_oiap.repositories.postgres.identity import PostgresIdentityRepository
from vora_oiap.repositories.postgres.production_demo import (
    PostgresProductionDemoValidationRepository,
)
from vora_oiap.repositories.postgres.sessions import PostgresSessionRepository
from vora_oiap.services.passwords import Argon2idPasswordHasher, PasswordHasher
from vora_oiap.services.production_demo_identity import (
    DEMO_DEPARTMENT_ID,
    DEMO_TENANT_ID,
    DEMO_TENANT_KEY,
    DEMO_TENANT_NAME,
    DEMO_USER_DISPLAY_NAME,
    DEMO_USER_EMAIL,
    DEMO_USER_ID,
    REQUIRED_MIGRATION_REVISION,
)

PASSWORD_RESET_CONFIRMATION = "RESET-OIAP-PRODUCTION-DEMO-PASSWORD"
PASSWORD_RESET_REASON = "production_demo_password_reset"

_REQUIRED_TABLES = frozenset(
    {
        "alembic_version",
        "tenants",
        "users",
        "user_credentials",
        "roles",
        "permissions",
        "role_permissions",
        "user_role_assignments",
        "auth_sessions",
    }
)
_EXPECTED_PERMISSIONS = frozenset(
    {PermissionKey.PROFILE_READ_OWN, PermissionKey.HR_CHAT_USE}
)


class ProductionDemoPasswordResetError(RuntimeError):
    """Raised before commit when reset configuration or state is unsafe."""


@dataclass(frozen=True, slots=True)
class ProductionDemoPasswordResetResult:
    """Safe reset result containing no password, hash, or database credential."""

    correlation_id: str
    tenant_id: UUID
    normalized_email: str
    must_change_password: bool
    sessions_revoked: int


def validate_production_demo_password_reset_environment(
    *,
    explicit_app_env: str | None,
    confirmation: str | None,
    expected_db_host: str | None,
    expected_db_name: str | None,
    settings: Settings,
) -> None:
    """Permit production and non-RDS test execution with exact target checks."""
    normalized_env = None if explicit_app_env is None else explicit_app_env.strip().lower()
    if normalized_env not in {"production", "test"}:
        raise ProductionDemoPasswordResetError(
            "APP_ENV must be explicitly set to production or test"
        )
    if settings.app_env != normalized_env:
        raise ProductionDemoPasswordResetError(
            "APP_ENV does not match application settings"
        )
    if confirmation != PASSWORD_RESET_CONFIRMATION:
        raise ProductionDemoPasswordResetError(
            "explicit password-reset confirmation is missing"
        )
    if not expected_db_host or not expected_db_name:
        raise ProductionDemoPasswordResetError(
            "expected database host and name must both be provided"
        )
    if expected_db_host != settings.db_host or expected_db_name != settings.db_name:
        raise ProductionDemoPasswordResetError(
            "expected database target does not match application settings"
        )

    is_rds = settings.db_host.lower().endswith(".rds.amazonaws.com")
    if normalized_env == "production" and not is_rds:
        raise ProductionDemoPasswordResetError(
            "production password reset requires an AWS RDS database target"
        )
    if normalized_env == "test" and is_rds:
        raise ProductionDemoPasswordResetError(
            "test password reset refuses AWS RDS database targets"
        )


def reset_production_demo_password(
    *,
    session: Session,
    settings: Settings,
    explicit_app_env: str | None,
    confirmation: str | None,
    expected_db_host: str | None,
    expected_db_name: str | None,
    plaintext_password: str | None,
    correlation_id: str,
    now: datetime | None = None,
    password_hasher: PasswordHasher | None = None,
) -> ProductionDemoPasswordResetResult:
    """Reset the exact demo credential and revoke sessions without committing."""
    validate_production_demo_password_reset_environment(
        explicit_app_env=explicit_app_env,
        confirmation=confirmation,
        expected_db_host=expected_db_host,
        expected_db_name=expected_db_name,
        settings=settings,
    )
    if plaintext_password is None or not plaintext_password.strip():
        raise ProductionDemoPasswordResetError(
            "OIAP_PRODUCTION_DEMO_TEMPORARY_PASSWORD must be non-blank"
        )
    if not correlation_id.strip() or len(correlation_id) > 128:
        raise ProductionDemoPasswordResetError(
            "password-reset correlation ID must contain 1 to 128 characters"
        )
    reset_at = now or datetime.now(UTC)
    if reset_at.tzinfo is None or reset_at.utcoffset() is None:
        raise ProductionDemoPasswordResetError("password-reset time must be timezone-aware")

    validation = PostgresProductionDemoValidationRepository(session)
    if not validation.schema_matches(
        required_revision=REQUIRED_MIGRATION_REVISION,
        required_tables=_REQUIRED_TABLES,
    ):
        raise ProductionDemoPasswordResetError(
            "database migration revision or identity schema is unsupported"
        )
    if not validation.tenant_matches(
        tenant_id=DEMO_TENANT_ID,
        tenant_key=DEMO_TENANT_KEY,
        display_name=DEMO_TENANT_NAME,
    ):
        raise ProductionDemoPasswordResetError(
            "demo tenant is missing or does not match the required state"
        )

    identities = PostgresIdentityRepository(session)
    by_id = identities.get_user_by_id(
        tenant_id=DEMO_TENANT_ID,
        user_id=DEMO_USER_ID,
    )
    by_email = identities.get_user_by_normalized_email(
        tenant_id=DEMO_TENANT_ID,
        normalized_email=DEMO_USER_EMAIL,
    )
    if (
        by_id is None
        or by_email is None
        or by_id != by_email
        or by_id.user_id != DEMO_USER_ID
        or by_id.tenant_id != DEMO_TENANT_ID
        or by_id.tenant_key != DEMO_TENANT_KEY
        or by_id.department_id != DEMO_DEPARTMENT_ID
        or by_id.normalized_email != DEMO_USER_EMAIL
        or by_id.display_name != DEMO_USER_DISPLAY_NAME
        or by_id.status is not AccountStatus.ACTIVE
    ):
        raise ProductionDemoPasswordResetError(
            "demo user is missing or does not match the required identity"
        )

    if validation.credential_count(
        tenant_id=DEMO_TENANT_ID,
        user_id=DEMO_USER_ID,
    ) != 1:
        raise ProductionDemoPasswordResetError(
            "demo credential state is missing or unexpected"
        )
    credential = identities.get_local_credential(
        tenant_id=DEMO_TENANT_ID,
        user_id=DEMO_USER_ID,
    )
    if (
        credential is None
        or credential.tenant_id != DEMO_TENANT_ID
        or credential.user_id != DEMO_USER_ID
    ):
        raise ProductionDemoPasswordResetError(
            "demo credential does not belong to the required identity"
        )

    principal = identities.get_user_with_roles_permissions(
        tenant_id=DEMO_TENANT_ID,
        user_id=DEMO_USER_ID,
    )
    if (
        principal is None
        or principal.status is not AccountStatus.ACTIVE
        or principal.role_keys != frozenset({RoleKey.EMPLOYEE})
        or principal.permission_keys != _EXPECTED_PERMISSIONS
    ):
        raise ProductionDemoPasswordResetError(
            "demo principal does not match required role and permission state"
        )

    selected_hasher = password_hasher or Argon2idPasswordHasher()
    updated_credential = identities.create_or_update_local_credential(
        tenant_id=DEMO_TENANT_ID,
        user_id=DEMO_USER_ID,
        password_hash=selected_hasher.hash_password(plaintext_password),
        must_change_password=True,
        password_changed_at=None,
    )
    identities.clear_failed_login_state(
        tenant_id=DEMO_TENANT_ID,
        user_id=DEMO_USER_ID,
    )
    identities.increment_authorization_version(
        tenant_id=DEMO_TENANT_ID,
        user_id=DEMO_USER_ID,
    )
    sessions_revoked = PostgresSessionRepository(session).revoke_all_user_sessions(
        tenant_id=DEMO_TENANT_ID,
        user_id=DEMO_USER_ID,
        revoked_at=reset_at,
        reason=PASSWORD_RESET_REASON,
    )

    if not updated_credential.must_change_password:
        raise ProductionDemoPasswordResetError(
            "updated credential did not retain mandatory password change"
        )
    return ProductionDemoPasswordResetResult(
        correlation_id=correlation_id,
        tenant_id=DEMO_TENANT_ID,
        normalized_email=DEMO_USER_EMAIL,
        must_change_password=True,
        sessions_revoked=sessions_revoked,
    )
