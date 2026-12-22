from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from vora_oiap.core.config import Settings
from vora_oiap.services.dev_identity_bootstrap import (
    SYNTHETIC_DEPARTMENT_ID,
    SYNTHETIC_TENANT_ID,
    SYNTHETIC_USER_EMAIL,
    SYNTHETIC_USER_ID,
    bootstrap_dev_identity,
)
from vora_oiap.services.passwords import Argon2idPasswordHasher


def test_bootstrap_creates_hashed_first_login_identity_idempotently(
    migrated_engine: Engine,
) -> None:
    settings = Settings(app_env="test")
    first_password = "synthetic-bootstrap-password-one"
    second_password = "synthetic-bootstrap-password-two"

    with Session(migrated_engine) as session, session.begin():
        first = bootstrap_dev_identity(
            session=session,
            settings=settings,
            explicit_app_env="test",
            plaintext_password=first_password,
        )
        second = bootstrap_dev_identity(
            session=session,
            settings=settings,
            explicit_app_env="test",
            plaintext_password=second_password,
        )

        tenant = session.execute(
            text("SELECT tenant_key FROM tenants WHERE id = :id"),
            {"id": SYNTHETIC_TENANT_ID},
        ).scalar_one()
        department = session.execute(
            text(
                """
                SELECT tenant_id, department_key
                FROM departments
                WHERE id = :id
                """
            ),
            {"id": SYNTHETIC_DEPARTMENT_ID},
        ).one()
        user = session.execute(
            text(
                """
                SELECT tenant_id, department_id, normalized_email, status
                FROM users
                WHERE id = :id
                """
            ),
            {"id": SYNTHETIC_USER_ID},
        ).one()
        credential = session.execute(
            text(
                """
                SELECT password_hash, must_change_password
                FROM user_credentials
                WHERE tenant_id = :tenant_id AND user_id = :user_id
                """
            ),
            {"tenant_id": SYNTHETIC_TENANT_ID, "user_id": SYNTHETIC_USER_ID},
        ).one()
        active_employee_assignments = session.execute(
            text(
                """
                SELECT count(*)
                FROM user_role_assignments AS ura
                JOIN roles AS r ON r.id = ura.role_id
                WHERE ura.tenant_id = :tenant_id
                  AND ura.user_id = :user_id
                  AND r.role_key = 'employee'
                  AND ura.revoked_at IS NULL
                """
            ),
            {"tenant_id": SYNTHETIC_TENANT_ID, "user_id": SYNTHETIC_USER_ID},
        ).scalar_one()
        identity_counts = session.execute(
            text(
                """
                SELECT
                    (SELECT count(*) FROM departments WHERE id = :department_id),
                    (SELECT count(*) FROM users WHERE id = :user_id),
                    (SELECT count(*) FROM user_credentials WHERE user_id = :user_id)
                """
            ),
            {
                "department_id": SYNTHETIC_DEPARTMENT_ID,
                "user_id": SYNTHETIC_USER_ID,
            },
        ).one()

        assert first.user_created is True
        assert first.role_assigned is True
        assert second.user_created is False
        assert second.role_assigned is False
        assert tenant == "tenant-synthetic"
        assert department == (SYNTHETIC_TENANT_ID, "synthetic-hr")
        assert user == (
            SYNTHETIC_TENANT_ID,
            SYNTHETIC_DEPARTMENT_ID,
            SYNTHETIC_USER_EMAIL,
            "active",
        )
        assert credential.must_change_password is True
        assert credential.password_hash.startswith("$argon2id$")
        assert first_password not in credential.password_hash
        assert second_password not in credential.password_hash
        assert (
            Argon2idPasswordHasher()
            .verify_password(
                password_hash=credential.password_hash,
                plaintext_password=second_password,
            )
            .is_valid
        )
        assert active_employee_assignments == 1
        assert identity_counts == (1, 1, 1)
