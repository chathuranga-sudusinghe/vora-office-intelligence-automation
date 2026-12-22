"""Fail-closed provisioning for one deterministic production demo identity."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from vora_oiap.core.config import Settings
from vora_oiap.domain.identity import AccountStatus, PermissionKey, RoleKey
from vora_oiap.repositories.postgres.identity import PostgresIdentityRepository
from vora_oiap.services.passwords import Argon2idPasswordHasher, PasswordHasher

DEMO_TENANT_ID = UUID("8a2a1bd7-c66e-5aae-8ef3-616e351ffd75")
DEMO_TENANT_KEY = "tenant-synthetic"
DEMO_TENANT_NAME = "OIAP Synthetic Tenant"
DEMO_DEPARTMENT_ID = UUID("3110b2bb-ec20-5a69-a882-2d826b542516")
DEMO_DEPARTMENT_KEY = "synthetic-hr"
DEMO_DEPARTMENT_NAME = "Synthetic HR"
DEMO_USER_ID = UUID("a75328bb-18c3-5884-8a50-33178f62abb3")
DEMO_USER_EMAIL = "employee@example.test"
DEMO_USER_DISPLAY_NAME = "Synthetic Employee"
PROVISIONING_ACTOR_REF = "production-demo-provisioner"
REQUIRED_MIGRATION_REVISION = "0004_activation_continuations"
PRODUCTION_CONFIRMATION = "PROVISION-OIAP-PRODUCTION-DEMO-IDENTITY"

_REQUIRED_TABLES = frozenset(
    {
        "tenants",
        "departments",
        "users",
        "user_credentials",
        "roles",
        "permissions",
        "role_permissions",
        "user_role_assignments",
    }
)
_EXPECTED_PERMISSIONS = frozenset({PermissionKey.PROFILE_READ_OWN, PermissionKey.HR_CHAT_USE})


class ProductionDemoProvisioningError(RuntimeError):
    """Raised before commit when configuration or durable state is unsafe."""


@dataclass(frozen=True, slots=True)
class ProductionDemoProvisioningResult:
    """Safe audit summary that deliberately excludes credential material."""

    correlation_id: str
    tenant_id: UUID
    tenant_key: str
    user_id: UUID
    normalized_email: str
    role_key: RoleKey
    user_created: bool
    credential_created: bool
    role_assigned: bool
    must_change_password: bool
    permission_verified: bool


def validate_production_demo_environment(
    *,
    explicit_app_env: str | None,
    confirmation: str | None,
    expected_db_host: str | None,
    expected_db_name: str | None,
    settings: Settings,
) -> None:
    """Require explicit environment, confirmation, and exact database targeting."""
    normalized_env = None if explicit_app_env is None else explicit_app_env.strip().lower()
    if normalized_env not in {"production", "test"}:
        raise ProductionDemoProvisioningError(
            "APP_ENV must be explicitly set to production or test"
        )
    if settings.app_env != normalized_env:
        raise ProductionDemoProvisioningError("APP_ENV does not match application settings")
    if confirmation != PRODUCTION_CONFIRMATION:
        raise ProductionDemoProvisioningError("explicit provisioning confirmation is missing")
    if not expected_db_host or not expected_db_name:
        raise ProductionDemoProvisioningError(
            "expected database host and name must both be provided"
        )
    if expected_db_host != settings.db_host or expected_db_name != settings.db_name:
        raise ProductionDemoProvisioningError(
            "expected database target does not match application settings"
        )

    is_rds = settings.db_host.lower().endswith(".rds.amazonaws.com")
    if normalized_env == "production" and not is_rds:
        raise ProductionDemoProvisioningError(
            "production provisioning requires an AWS RDS database target"
        )
    if normalized_env == "test" and is_rds:
        raise ProductionDemoProvisioningError("test provisioning refuses AWS RDS database targets")


def provision_production_demo_identity(
    *,
    session: Session,
    settings: Settings,
    explicit_app_env: str | None,
    confirmation: str | None,
    expected_db_host: str | None,
    expected_db_name: str | None,
    plaintext_password: str | None,
    correlation_id: str,
    password_hasher: PasswordHasher | None = None,
) -> ProductionDemoProvisioningResult:
    """Provision the sole supported demo identity without committing the transaction."""
    validate_production_demo_environment(
        explicit_app_env=explicit_app_env,
        confirmation=confirmation,
        expected_db_host=expected_db_host,
        expected_db_name=expected_db_name,
        settings=settings,
    )
    if plaintext_password is None or not plaintext_password.strip():
        raise ProductionDemoProvisioningError(
            "OIAP_PRODUCTION_DEMO_TEMPORARY_PASSWORD must be non-blank"
        )
    if not correlation_id.strip() or len(correlation_id) > 128:
        raise ProductionDemoProvisioningError(
            "provisioning correlation ID must contain 1 to 128 characters"
        )

    _verify_schema(session)
    _verify_tenant(session)
    _ensure_department(session)
    user_created = _ensure_user(session, correlation_id=correlation_id)

    identities = PostgresIdentityRepository(session)
    selected_hasher = password_hasher or Argon2idPasswordHasher()
    credential = identities.get_local_credential(tenant_id=DEMO_TENANT_ID, user_id=DEMO_USER_ID)
    credential_created = credential is None
    if credential is None:
        credential = identities.create_or_update_local_credential(
            tenant_id=DEMO_TENANT_ID,
            user_id=DEMO_USER_ID,
            password_hash=selected_hasher.hash_password(plaintext_password),
            must_change_password=True,
            password_changed_at=None,
        )
    elif (
        not credential.must_change_password
        or credential.password_changed_at is not None
        or credential.failed_login_count != 0
        or credential.locked_until is not None
        or not selected_hasher.verify_password(
            password_hash=credential.password_hash,
            plaintext_password=plaintext_password,
        ).is_valid
    ):
        raise ProductionDemoProvisioningError(
            "existing demo credential does not match the required first-login state"
        )

    assignments = (
        session.execute(
            text(
                """
            SELECT r.role_key, ura.assigned_by_actor_ref, ura.revoked_at
            FROM user_role_assignments AS ura
            JOIN roles AS r ON r.id = ura.role_id
            WHERE ura.tenant_id = :tenant_id AND ura.user_id = :user_id
            """
            ),
            {"tenant_id": DEMO_TENANT_ID, "user_id": DEMO_USER_ID},
        )
        .mappings()
        .all()
    )
    role_assigned = not assignments
    if assignments and (
        len(assignments) != 1
        or assignments[0]["role_key"] != RoleKey.EMPLOYEE.value
        or assignments[0]["assigned_by_actor_ref"] != PROVISIONING_ACTOR_REF
        or assignments[0]["revoked_at"] is not None
    ):
        raise ProductionDemoProvisioningError(
            "existing demo user has incompatible role assignment state"
        )
    if role_assigned:
        identities.assign_role(
            tenant_id=DEMO_TENANT_ID,
            user_id=DEMO_USER_ID,
            role_key=RoleKey.EMPLOYEE,
            assigned_by_user_id=None,
            assigned_by_actor_ref=PROVISIONING_ACTOR_REF,
            correlation_id=correlation_id,
        )

    principal = identities.get_user_with_roles_permissions(
        tenant_id=DEMO_TENANT_ID, user_id=DEMO_USER_ID
    )
    if (
        principal is None
        or principal.status is not AccountStatus.ACTIVE
        or principal.role_keys != frozenset({RoleKey.EMPLOYEE})
        or principal.permission_keys != _EXPECTED_PERMISSIONS
        or not principal.must_change_password
    ):
        raise ProductionDemoProvisioningError(
            "provisioned principal does not match required role and permission state"
        )

    return ProductionDemoProvisioningResult(
        correlation_id=correlation_id,
        tenant_id=DEMO_TENANT_ID,
        tenant_key=DEMO_TENANT_KEY,
        user_id=DEMO_USER_ID,
        normalized_email=DEMO_USER_EMAIL,
        role_key=RoleKey.EMPLOYEE,
        user_created=user_created,
        credential_created=credential_created,
        role_assigned=role_assigned,
        must_change_password=credential.must_change_password,
        permission_verified=PermissionKey.HR_CHAT_USE in principal.permission_keys,
    )


def _verify_schema(session: Session) -> None:
    revisions = session.execute(text("SELECT version_num FROM alembic_version")).scalars().all()
    if revisions != [REQUIRED_MIGRATION_REVISION]:
        raise ProductionDemoProvisioningError(
            "database migration revision does not match the supported schema"
        )
    existing_tables = set(
        session.execute(
            text(
                """
                SELECT table_name FROM information_schema.tables
                WHERE table_schema = current_schema()
                  AND table_name = ANY(:required_tables)
                """
            ),
            {"required_tables": sorted(_REQUIRED_TABLES)},
        ).scalars()
    )
    if existing_tables != _REQUIRED_TABLES:
        raise ProductionDemoProvisioningError("required identity schema is incomplete")


def _verify_tenant(session: Session) -> None:
    rows = (
        session.execute(
            text(
                """
            SELECT id, tenant_key, display_name, status FROM tenants
            WHERE id = :id OR tenant_key = :tenant_key
            """
            ),
            {"id": DEMO_TENANT_ID, "tenant_key": DEMO_TENANT_KEY},
        )
        .mappings()
        .all()
    )
    if len(rows) != 1 or dict(rows[0]) != {
        "id": DEMO_TENANT_ID,
        "tenant_key": DEMO_TENANT_KEY,
        "display_name": DEMO_TENANT_NAME,
        "status": "active",
    }:
        raise ProductionDemoProvisioningError(
            "seeded demo tenant is missing or does not match the required state"
        )


def _ensure_department(session: Session) -> None:
    rows = (
        session.execute(
            text(
                """
            SELECT id, tenant_id, department_key, display_name, is_active
            FROM departments WHERE id = :id
               OR (tenant_id = :tenant_id AND department_key = :department_key)
            """
            ),
            {
                "id": DEMO_DEPARTMENT_ID,
                "tenant_id": DEMO_TENANT_ID,
                "department_key": DEMO_DEPARTMENT_KEY,
            },
        )
        .mappings()
        .all()
    )
    expected = {
        "id": DEMO_DEPARTMENT_ID,
        "tenant_id": DEMO_TENANT_ID,
        "department_key": DEMO_DEPARTMENT_KEY,
        "display_name": DEMO_DEPARTMENT_NAME,
        "is_active": True,
    }
    if rows:
        if len(rows) != 1 or dict(rows[0]) != expected:
            raise ProductionDemoProvisioningError("demo department identifier or key is occupied")
        return
    session.execute(
        text(
            """
            INSERT INTO departments (id, tenant_id, department_key, display_name, is_active)
            VALUES (:id, :tenant_id, :department_key, :display_name, true)
            """
        ),
        expected,
    )


def _ensure_user(session: Session, *, correlation_id: str) -> bool:
    rows = (
        session.execute(
            text(
                """
            SELECT id, tenant_id, department_id, email, normalized_email, display_name,
                   status, authorization_version, created_by_user_id, created_by_actor_ref
            FROM users WHERE id = :id
               OR (tenant_id = :tenant_id AND normalized_email = :normalized_email)
            """
            ),
            {
                "id": DEMO_USER_ID,
                "tenant_id": DEMO_TENANT_ID,
                "normalized_email": DEMO_USER_EMAIL,
            },
        )
        .mappings()
        .all()
    )
    expected = {
        "id": DEMO_USER_ID,
        "tenant_id": DEMO_TENANT_ID,
        "department_id": DEMO_DEPARTMENT_ID,
        "email": DEMO_USER_EMAIL,
        "normalized_email": DEMO_USER_EMAIL,
        "display_name": DEMO_USER_DISPLAY_NAME,
        "status": AccountStatus.ACTIVE.value,
        "authorization_version": 1,
        "created_by_user_id": None,
        "created_by_actor_ref": PROVISIONING_ACTOR_REF,
    }
    if rows:
        if len(rows) != 1 or dict(rows[0]) != expected:
            raise ProductionDemoProvisioningError("demo user identifier or email is occupied")
        return False
    session.execute(
        text(
            """
            INSERT INTO users (
                id, tenant_id, department_id, email, normalized_email, display_name,
                status, authorization_version, created_by_user_id,
                created_by_actor_ref, creation_correlation_id
            ) VALUES (
                :id, :tenant_id, :department_id, :email, :normalized_email,
                :display_name, :status, :authorization_version, NULL,
                :created_by_actor_ref, :correlation_id
            )
            """
        ),
        {**expected, "correlation_id": correlation_id},
    )
    return True
