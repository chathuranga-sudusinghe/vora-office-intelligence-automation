"""Development/test-only provisioning for one deterministic synthetic identity."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from vora_oiap.core.config import Settings
from vora_oiap.domain.identity import RoleKey
from vora_oiap.repositories.postgres.identity import PostgresIdentityRepository
from vora_oiap.services.passwords import Argon2idPasswordHasher, PasswordHasher

SYNTHETIC_TENANT_ID = UUID("8a2a1bd7-c66e-5aae-8ef3-616e351ffd75")
SYNTHETIC_TENANT_KEY = "tenant-synthetic"
SYNTHETIC_TENANT_NAME = "OIAP Synthetic Tenant"
SYNTHETIC_DEPARTMENT_ID = UUID("3110b2bb-ec20-5a69-a882-2d826b542516")
SYNTHETIC_DEPARTMENT_KEY = "synthetic-hr"
SYNTHETIC_DEPARTMENT_NAME = "Synthetic HR"
SYNTHETIC_USER_ID = UUID("a75328bb-18c3-5884-8a50-33178f62abb3")
SYNTHETIC_USER_EMAIL = "employee@example.test"
SYNTHETIC_USER_DISPLAY_NAME = "Synthetic Employee"
BOOTSTRAP_ACTOR_REF = "development-bootstrap"
BOOTSTRAP_CORRELATION_ID = "development-bootstrap-identity"


class DevIdentityBootstrapError(RuntimeError):
    """Raised when bootstrap configuration or existing data is unsafe."""


@dataclass(frozen=True, slots=True)
class DevIdentityBootstrapResult:
    """Safe, non-secret outcome returned to the command-line wrapper."""

    tenant_id: UUID
    tenant_key: str
    department_id: UUID
    user_id: UUID
    normalized_email: str
    user_created: bool
    role_assigned: bool


def safe_database_target(settings: Settings) -> str:
    """Render the target without exposing its password."""
    return settings.database_url_object.render_as_string(hide_password=True)


def validate_dev_bootstrap_environment(
    *,
    explicit_app_env: str | None,
    settings: Settings,
) -> None:
    """Fail closed unless the caller explicitly selected development or test."""
    normalized_env = None if explicit_app_env is None else explicit_app_env.strip().lower()
    if normalized_env not in {"development", "test"}:
        raise DevIdentityBootstrapError("APP_ENV must be explicitly set to development or test")
    if settings.app_env != normalized_env:
        raise DevIdentityBootstrapError("APP_ENV does not match application settings")

    suspicious_values = (settings.db_host.lower(), settings.db_name.lower())
    suspicious_markers = ("prod", "stag")
    if any(marker in value for value in suspicious_values for marker in suspicious_markers):
        raise DevIdentityBootstrapError(
            "database host or name appears to reference staging/production"
        )
    if settings.db_host.lower().endswith(".rds.amazonaws.com"):
        raise DevIdentityBootstrapError("development bootstrap refuses AWS RDS database targets")


def bootstrap_dev_identity(
    *,
    session: Session,
    settings: Settings,
    explicit_app_env: str | None,
    plaintext_password: str | None,
    password_hasher: PasswordHasher | None = None,
) -> DevIdentityBootstrapResult:
    """Provision one synthetic login without committing the caller transaction."""
    validate_dev_bootstrap_environment(
        explicit_app_env=explicit_app_env,
        settings=settings,
    )
    if plaintext_password is None or not plaintext_password.strip():
        raise DevIdentityBootstrapError(
            "OIAP_DEV_BOOTSTRAP_PASSWORD must be set to a non-blank synthetic password"
        )

    _ensure_tenant(session)
    _ensure_department(session)
    user_created = _ensure_user(session)

    identities = PostgresIdentityRepository(session)
    selected_hasher = password_hasher or Argon2idPasswordHasher()
    identities.create_or_update_local_credential(
        tenant_id=SYNTHETIC_TENANT_ID,
        user_id=SYNTHETIC_USER_ID,
        password_hash=selected_hasher.hash_password(plaintext_password),
        must_change_password=True,
        password_changed_at=None,
    )

    assignments = identities.list_active_role_assignments(
        tenant_id=SYNTHETIC_TENANT_ID,
        user_id=SYNTHETIC_USER_ID,
    )
    role_assigned = not any(assignment.role_key is RoleKey.EMPLOYEE for assignment in assignments)
    if role_assigned:
        identities.assign_role(
            tenant_id=SYNTHETIC_TENANT_ID,
            user_id=SYNTHETIC_USER_ID,
            role_key=RoleKey.EMPLOYEE,
            assigned_by_user_id=None,
            assigned_by_actor_ref=BOOTSTRAP_ACTOR_REF,
            correlation_id=BOOTSTRAP_CORRELATION_ID,
        )

    return DevIdentityBootstrapResult(
        tenant_id=SYNTHETIC_TENANT_ID,
        tenant_key=SYNTHETIC_TENANT_KEY,
        department_id=SYNTHETIC_DEPARTMENT_ID,
        user_id=SYNTHETIC_USER_ID,
        normalized_email=SYNTHETIC_USER_EMAIL,
        user_created=user_created,
        role_assigned=role_assigned,
    )


def _ensure_tenant(session: Session) -> None:
    session.execute(
        text(
            """
            INSERT INTO tenants (id, tenant_key, display_name, status)
            VALUES (:id, :tenant_key, :display_name, 'active')
            ON CONFLICT (id) DO NOTHING
            """
        ),
        {
            "id": SYNTHETIC_TENANT_ID,
            "tenant_key": SYNTHETIC_TENANT_KEY,
            "display_name": SYNTHETIC_TENANT_NAME,
        },
    )
    row = (
        session.execute(
            text(
                """
            SELECT tenant_key, display_name, status
            FROM tenants
            WHERE id = :id
            """
            ),
            {"id": SYNTHETIC_TENANT_ID},
        )
        .mappings()
        .one()
    )
    if (
        row["tenant_key"] != SYNTHETIC_TENANT_KEY
        or row["display_name"] != SYNTHETIC_TENANT_NAME
        or row["status"] != "active"
    ):
        raise DevIdentityBootstrapError("synthetic tenant identifier is occupied")


def _ensure_department(session: Session) -> None:
    session.execute(
        text(
            """
            INSERT INTO departments (
                id, tenant_id, department_key, display_name, is_active
            )
            VALUES (:id, :tenant_id, :department_key, :display_name, true)
            ON CONFLICT (id) DO NOTHING
            """
        ),
        {
            "id": SYNTHETIC_DEPARTMENT_ID,
            "tenant_id": SYNTHETIC_TENANT_ID,
            "department_key": SYNTHETIC_DEPARTMENT_KEY,
            "display_name": SYNTHETIC_DEPARTMENT_NAME,
        },
    )
    row = (
        session.execute(
            text(
                """
            SELECT tenant_id, department_key, display_name, is_active
            FROM departments
            WHERE id = :id
            """
            ),
            {"id": SYNTHETIC_DEPARTMENT_ID},
        )
        .mappings()
        .one()
    )
    if (
        row["tenant_id"] != SYNTHETIC_TENANT_ID
        or row["department_key"] != SYNTHETIC_DEPARTMENT_KEY
        or row["display_name"] != SYNTHETIC_DEPARTMENT_NAME
        or not row["is_active"]
    ):
        raise DevIdentityBootstrapError("synthetic department identifier is occupied")


def _ensure_user(session: Session) -> bool:
    inserted_user_id = session.execute(
        text(
            """
            INSERT INTO users (
                id,
                tenant_id,
                department_id,
                email,
                normalized_email,
                display_name,
                status,
                created_by_user_id,
                created_by_actor_ref,
                creation_correlation_id
            )
            VALUES (
                :id,
                :tenant_id,
                :department_id,
                :email,
                :normalized_email,
                :display_name,
                'active',
                NULL,
                :actor_ref,
                :correlation_id
            )
            ON CONFLICT (id) DO NOTHING
            RETURNING id
            """
        ),
        {
            "id": SYNTHETIC_USER_ID,
            "tenant_id": SYNTHETIC_TENANT_ID,
            "department_id": SYNTHETIC_DEPARTMENT_ID,
            "email": SYNTHETIC_USER_EMAIL,
            "normalized_email": SYNTHETIC_USER_EMAIL,
            "display_name": SYNTHETIC_USER_DISPLAY_NAME,
            "actor_ref": BOOTSTRAP_ACTOR_REF,
            "correlation_id": BOOTSTRAP_CORRELATION_ID,
        },
    ).scalar_one_or_none()
    row = (
        session.execute(
            text(
                """
            SELECT tenant_id, department_id, normalized_email, display_name, status
            FROM users
            WHERE id = :id
            """
            ),
            {"id": SYNTHETIC_USER_ID},
        )
        .mappings()
        .one()
    )
    if (
        row["tenant_id"] != SYNTHETIC_TENANT_ID
        or row["department_id"] != SYNTHETIC_DEPARTMENT_ID
        or row["normalized_email"] != SYNTHETIC_USER_EMAIL
        or row["display_name"] != SYNTHETIC_USER_DISPLAY_NAME
        or row["status"] != "active"
    ):
        raise DevIdentityBootstrapError("synthetic user identifier is occupied")
    return inserted_user_id is not None
