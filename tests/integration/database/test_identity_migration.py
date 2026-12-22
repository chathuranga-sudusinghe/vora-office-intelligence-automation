"""PostgreSQL integration tests for migration 0002 identity/RBAC constraints."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, Engine, inspect, text
from sqlalchemy.exc import IntegrityError

IDENTITY_TABLES = {
    "auth_sessions",
    "departments",
    "permissions",
    "role_permissions",
    "roles",
    "tenants",
    "user_approval_decisions",
    "user_credentials",
    "user_role_assignments",
    "users",
}

DOCUMENT_TABLES = {
    "approval_decisions",
    "audit_events",
    "chunks",
    "document_versions",
    "documents",
    "embedding_sets",
    "embeddings",
}

EXPECTED_ROLE_PERMISSIONS = {
    "employee": {"profile.read_own", "hr_chat.use"},
    "user_manager": {
        "profile.read_own",
        "hr_chat.use",
        "user.create",
        "user.read",
        "user.update",
        "user.approve",
        "user.disable",
    },
    "knowledge_contributor": {
        "profile.read_own",
        "hr_chat.use",
        "knowledge.document.submit",
    },
    "knowledge_approver": {
        "profile.read_own",
        "hr_chat.use",
        "knowledge.document.review",
        "knowledge.document.approve",
    },
    "system_admin": {
        "profile.read_own",
        "user.create",
        "user.read",
        "user.update",
        "user.approve",
        "user.disable",
        "role.assign",
    },
}

EXPECTED_PERMISSIONS = {
    permission for permissions in EXPECTED_ROLE_PERMISSIONS.values() for permission in permissions
}

SYNTHETIC_TENANT_ID = UUID("8a2a1bd7-c66e-5aae-8ef3-616e351ffd75")


def _tenant_id(connection: Connection, tenant_key: str = "tenant-synthetic") -> UUID:
    value = connection.scalar(
        text("SELECT id FROM tenants WHERE tenant_key = :tenant_key"),
        {"tenant_key": tenant_key},
    )
    assert isinstance(value, UUID)
    return value


def _role_id(connection: Connection, role_key: str = "employee") -> UUID:
    value = connection.scalar(
        text("SELECT id FROM roles WHERE role_key = :role_key"),
        {"role_key": role_key},
    )
    assert isinstance(value, UUID)
    return value


def _insert_tenant(
    connection: Connection,
    *,
    tenant_key: str,
    status: str = "active",
) -> UUID:
    tenant_id = uuid4()
    connection.execute(
        text(
            """
            INSERT INTO tenants (id, tenant_key, display_name, status)
            VALUES (:id, :tenant_key, :display_name, :status)
            """
        ),
        {
            "id": tenant_id,
            "tenant_key": tenant_key,
            "display_name": f"Test tenant {tenant_key}",
            "status": status,
        },
    )
    return tenant_id


def _insert_user(
    connection: Connection,
    *,
    tenant_id: UUID,
    email: str,
    status: str = "pending",
    department_id: UUID | None = None,
) -> UUID:
    user_id = uuid4()
    connection.execute(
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
                :status,
                :actor_ref,
                :correlation_id
            )
            """
        ),
        {
            "id": user_id,
            "tenant_id": tenant_id,
            "department_id": department_id,
            "email": email,
            "normalized_email": email.lower(),
            "display_name": f"Test user {user_id}",
            "status": status,
            "actor_ref": "system:integration-test",
            "correlation_id": f"identity-test-{user_id}",
        },
    )
    return user_id


def _insert_assignment(
    connection: Connection,
    *,
    tenant_id: UUID,
    user_id: UUID,
    role_id: UUID,
) -> UUID:
    assignment_id = uuid4()
    connection.execute(
        text(
            """
            INSERT INTO user_role_assignments (
                id,
                tenant_id,
                user_id,
                role_id,
                assigned_by_actor_ref,
                assignment_correlation_id
            )
            VALUES (
                :id,
                :tenant_id,
                :user_id,
                :role_id,
                :actor_ref,
                :correlation_id
            )
            """
        ),
        {
            "id": assignment_id,
            "tenant_id": tenant_id,
            "user_id": user_id,
            "role_id": role_id,
            "actor_ref": "system:integration-test",
            "correlation_id": f"assignment-test-{assignment_id}",
        },
    )
    return assignment_id


def _insert_session(
    connection: Connection,
    *,
    tenant_id: UUID,
    user_id: UUID,
    token_hash: bytes,
    csrf_token_hash: bytes,
) -> UUID:
    session_id = uuid4()
    connection.execute(
        text(
            """
            INSERT INTO auth_sessions (
                id,
                tenant_id,
                user_id,
                token_hash,
                csrf_token_hash,
                authorization_version,
                expires_at
            )
            VALUES (
                :id,
                :tenant_id,
                :user_id,
                :token_hash,
                :csrf_token_hash,
                1,
                :expires_at
            )
            """
        ),
        {
            "id": session_id,
            "tenant_id": tenant_id,
            "user_id": user_id,
            "token_hash": token_hash,
            "csrf_token_hash": csrf_token_hash,
            "expires_at": datetime.now(UTC) + timedelta(hours=1),
        },
    )
    return session_id


def _expect_integrity_error(
    engine: Engine,
    statement: str,
    parameters: dict[str, Any],
) -> None:
    with pytest.raises(IntegrityError):
        with engine.begin() as connection:
            connection.execute(text(statement), parameters)


def test_upgrade_downgrade_and_reupgrade_preserve_document_foundation(
    postgres_engine: Engine,
    database_settings_environment: None,
) -> None:
    configuration = Config("alembic.ini")
    document_id = uuid4()

    try:
        command.downgrade(configuration, "base")
        command.upgrade(configuration, "0001_phase1_document_foundation")
        with postgres_engine.begin() as connection:
            connection.execute(
                text(
                    """
                    INSERT INTO documents (id, tenant_id, document_key, title)
                    VALUES (:id, 'tenant-synthetic', 'IDENTITY-MIGRATION-TEST', :title)
                    """
                ),
                {"id": document_id, "title": "Identity migration preservation test"},
            )

        command.upgrade(configuration, "0002_identity_rbac_foundation")
        assert IDENTITY_TABLES <= set(inspect(postgres_engine).get_table_names())
        assert DOCUMENT_TABLES <= set(inspect(postgres_engine).get_table_names())
        with postgres_engine.connect() as connection:
            assert (
                connection.scalar(
                    text("SELECT title FROM documents WHERE id = :id"),
                    {"id": document_id},
                )
                == "Identity migration preservation test"
            )
            first_seed_ids = dict(connection.execute(text("SELECT role_key, id FROM roles")).all())
            assert (
                connection.scalar(
                    text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
                )
                is not None
            )

        command.downgrade(configuration, "0001_phase1_document_foundation")
        downgraded_tables = set(inspect(postgres_engine).get_table_names())
        assert not IDENTITY_TABLES & downgraded_tables
        assert DOCUMENT_TABLES <= downgraded_tables
        with postgres_engine.connect() as connection:
            assert (
                connection.scalar(
                    text("SELECT count(*) FROM documents WHERE id = :id"),
                    {"id": document_id},
                )
                == 1
            )
            assert (
                connection.scalar(
                    text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
                )
                is not None
            )

        command.upgrade(configuration, "0002_identity_rbac_foundation")
        with postgres_engine.connect() as connection:
            second_seed_ids = dict(connection.execute(text("SELECT role_key, id FROM roles")).all())
            assert (
                connection.scalar(
                    text("SELECT count(*) FROM documents WHERE id = :id"),
                    {"id": document_id},
                )
                == 1
            )
        assert second_seed_ids == first_seed_ids
    finally:
        command.downgrade(configuration, "base")


def test_reference_seeds_and_empty_transactional_tables(
    migrated_engine: Engine,
) -> None:
    with migrated_engine.connect() as connection:
        tenant = connection.execute(
            text("SELECT id, display_name, status FROM tenants WHERE tenant_key = :key"),
            {"key": "tenant-synthetic"},
        ).one()
        assert tenant == (SYNTHETIC_TENANT_ID, "OIAP Synthetic Tenant", "active")

        role_keys = set(connection.scalars(text("SELECT role_key FROM roles")))
        permission_keys = set(connection.scalars(text("SELECT permission_key FROM permissions")))
        mappings = connection.execute(
            text(
                """
                SELECT roles.role_key, permissions.permission_key
                FROM role_permissions
                JOIN roles ON roles.id = role_permissions.role_id
                JOIN permissions ON permissions.id = role_permissions.permission_id
                """
            )
        ).all()

        assert role_keys == set(EXPECTED_ROLE_PERMISSIONS)
        assert permission_keys == EXPECTED_PERMISSIONS
        assert {(role, permission) for role, permission in mappings} == {
            (role, permission)
            for role, permissions in EXPECTED_ROLE_PERMISSIONS.items()
            for permission in permissions
        }

        for table_name in (
            "departments",
            "users",
            "user_credentials",
            "user_role_assignments",
            "auth_sessions",
            "user_approval_decisions",
        ):
            assert connection.scalar(text(f"SELECT count(*) FROM {table_name}")) == 0


def test_named_constraints_and_indexes_exist(migrated_engine: Engine) -> None:
    inspector = inspect(migrated_engine)
    assignment_indexes = {item["name"] for item in inspector.get_indexes("user_role_assignments")}
    session_indexes = {item["name"] for item in inspector.get_indexes("auth_sessions")}
    user_checks = {item["name"] for item in inspector.get_check_constraints("users")}
    approval_checks = {
        item["name"] for item in inspector.get_check_constraints("user_approval_decisions")
    }

    assert {
        "uq_user_role_assignments_one_active",
        "ix_user_role_assignments_user_history",
        "ix_user_role_assignments_tenant_role_active",
    } <= assignment_indexes
    assert {
        "ix_auth_sessions_user_active",
        "ix_auth_sessions_active_expiry",
        "ix_auth_sessions_revoked_at",
    } <= session_indexes
    assert {
        "ck_users_status",
        "ck_users_normalized_email",
        "ck_users_authorization_version_positive",
    } <= user_checks
    assert {
        "ck_user_approval_decisions_decision",
        "ck_user_approval_decisions_no_self_approval",
        "ck_user_approval_decisions_approver_not_target",
    } <= approval_checks


def test_tenant_scoped_email_and_status_constraints(migrated_engine: Engine) -> None:
    with migrated_engine.begin() as connection:
        first_tenant_id = _tenant_id(connection)
        second_tenant_id = _insert_tenant(connection, tenant_key="tenant-test-two")
        _insert_user(
            connection,
            tenant_id=first_tenant_id,
            email="same-user@example.test",
        )
        _insert_user(
            connection,
            tenant_id=second_tenant_id,
            email="same-user@example.test",
        )

    duplicate_user_id = uuid4()
    _expect_integrity_error(
        migrated_engine,
        """
        INSERT INTO users (
            id, tenant_id, email, normalized_email, display_name, status,
            created_by_actor_ref, creation_correlation_id
        )
        VALUES (
            :id, :tenant_id, :email, :normalized_email, 'Duplicate user', 'pending',
            'system:integration-test', :correlation_id
        )
        """,
        {
            "id": duplicate_user_id,
            "tenant_id": first_tenant_id,
            "email": "same-user@example.test",
            "normalized_email": "same-user@example.test",
            "correlation_id": f"duplicate-{duplicate_user_id}",
        },
    )

    invalid_user_id = uuid4()
    _expect_integrity_error(
        migrated_engine,
        """
        INSERT INTO users (
            id, tenant_id, email, normalized_email, display_name, status,
            created_by_actor_ref, creation_correlation_id
        )
        VALUES (
            :id, :tenant_id, :email, :email, 'Invalid status', 'locked',
            'system:integration-test', :correlation_id
        )
        """,
        {
            "id": invalid_user_id,
            "tenant_id": first_tenant_id,
            "email": "invalid-status@example.test",
            "correlation_id": f"invalid-status-{invalid_user_id}",
        },
    )

    _expect_integrity_error(
        migrated_engine,
        """
        INSERT INTO tenants (id, tenant_key, display_name, status)
        VALUES (:id, 'tenant-invalid-status', 'Invalid status tenant', 'pending')
        """,
        {"id": uuid4()},
    )


def test_role_assignment_lifecycle_and_cross_tenant_fk(migrated_engine: Engine) -> None:
    with migrated_engine.begin() as connection:
        first_tenant_id = _tenant_id(connection)
        second_tenant_id = _insert_tenant(connection, tenant_key="tenant-assignment-two")
        user_id = _insert_user(
            connection,
            tenant_id=first_tenant_id,
            email="assignment-user@example.test",
        )
        role_id = _role_id(connection)
        first_assignment_id = _insert_assignment(
            connection,
            tenant_id=first_tenant_id,
            user_id=user_id,
            role_id=role_id,
        )

    duplicate_assignment_id = uuid4()
    _expect_integrity_error(
        migrated_engine,
        """
        INSERT INTO user_role_assignments (
            id, tenant_id, user_id, role_id, assigned_by_actor_ref,
            assignment_correlation_id
        )
        VALUES (
            :id, :tenant_id, :user_id, :role_id,
            'system:integration-test', :correlation_id
        )
        """,
        {
            "id": duplicate_assignment_id,
            "tenant_id": first_tenant_id,
            "user_id": user_id,
            "role_id": role_id,
            "correlation_id": f"duplicate-assignment-{duplicate_assignment_id}",
        },
    )

    with migrated_engine.begin() as connection:
        connection.execute(
            text(
                """
                UPDATE user_role_assignments
                SET revoked_at = :revoked_at,
                    revoked_by_actor_ref = 'system:integration-test',
                    revocation_reason = 'Replacement test',
                    revocation_correlation_id = :correlation_id
                WHERE id = :id
                """
            ),
            {
                "id": first_assignment_id,
                "revoked_at": datetime.now(UTC),
                "correlation_id": f"revoke-{first_assignment_id}",
            },
        )
        replacement_id = _insert_assignment(
            connection,
            tenant_id=first_tenant_id,
            user_id=user_id,
            role_id=role_id,
        )
        assert replacement_id != first_assignment_id

    cross_tenant_assignment_id = uuid4()
    _expect_integrity_error(
        migrated_engine,
        """
        INSERT INTO user_role_assignments (
            id, tenant_id, user_id, role_id, assigned_by_actor_ref,
            assignment_correlation_id
        )
        VALUES (
            :id, :tenant_id, :user_id, :role_id,
            'system:integration-test', :correlation_id
        )
        """,
        {
            "id": cross_tenant_assignment_id,
            "tenant_id": second_tenant_id,
            "user_id": user_id,
            "role_id": role_id,
            "correlation_id": f"cross-tenant-{cross_tenant_assignment_id}",
        },
    )


def test_session_hash_constraints_and_cross_tenant_fk(migrated_engine: Engine) -> None:
    with migrated_engine.begin() as connection:
        first_tenant_id = _tenant_id(connection)
        second_tenant_id = _insert_tenant(connection, tenant_key="tenant-session-two")
        user_id = _insert_user(
            connection,
            tenant_id=first_tenant_id,
            email="session-user@example.test",
        )
        _insert_session(
            connection,
            tenant_id=first_tenant_id,
            user_id=user_id,
            token_hash=b"t" * 32,
            csrf_token_hash=b"c" * 32,
        )

    duplicate_session_id = uuid4()
    session_statement = """
        INSERT INTO auth_sessions (
            id, tenant_id, user_id, token_hash, csrf_token_hash,
            authorization_version, expires_at
        )
        VALUES (
            :id, :tenant_id, :user_id, :token_hash, :csrf_token_hash,
            1, :expires_at
        )
    """
    base_session_parameters = {
        "tenant_id": first_tenant_id,
        "user_id": user_id,
        "expires_at": datetime.now(UTC) + timedelta(hours=1),
    }
    _expect_integrity_error(
        migrated_engine,
        session_statement,
        {
            **base_session_parameters,
            "id": duplicate_session_id,
            "token_hash": b"t" * 32,
            "csrf_token_hash": b"d" * 32,
        },
    )
    _expect_integrity_error(
        migrated_engine,
        session_statement,
        {
            **base_session_parameters,
            "id": uuid4(),
            "token_hash": b"x" * 31,
            "csrf_token_hash": b"y" * 32,
        },
    )
    _expect_integrity_error(
        migrated_engine,
        session_statement,
        {
            **base_session_parameters,
            "id": uuid4(),
            "token_hash": b"x" * 32,
            "csrf_token_hash": b"y" * 33,
        },
    )
    _expect_integrity_error(
        migrated_engine,
        session_statement,
        {
            **base_session_parameters,
            "id": uuid4(),
            "tenant_id": second_tenant_id,
            "token_hash": b"z" * 32,
            "csrf_token_hash": b"q" * 32,
        },
    )


def test_approval_constraints(migrated_engine: Engine) -> None:
    with migrated_engine.begin() as connection:
        tenant_id = _tenant_id(connection)
        requester_id = _insert_user(
            connection,
            tenant_id=tenant_id,
            email="requester@example.test",
            status="active",
        )
        approver_id = _insert_user(
            connection,
            tenant_id=tenant_id,
            email="approver@example.test",
            status="active",
        )
        target_id = _insert_user(
            connection,
            tenant_id=tenant_id,
            email="approval-target@example.test",
        )
        invalid_target_id = _insert_user(
            connection,
            tenant_id=tenant_id,
            email="invalid-decision-target@example.test",
        )

    approval_statement = """
        INSERT INTO user_approval_decisions (
            id, tenant_id, target_user_id, requester_user_id, approver_user_id,
            decision, reason, correlation_id
        )
        VALUES (
            :id, :tenant_id, :target_user_id, :requester_user_id,
            :approver_user_id, :decision, :reason, :correlation_id
        )
    """
    _expect_integrity_error(
        migrated_engine,
        approval_statement,
        {
            "id": uuid4(),
            "tenant_id": tenant_id,
            "target_user_id": invalid_target_id,
            "requester_user_id": requester_id,
            "approver_user_id": approver_id,
            "decision": "changes_requested",
            "reason": "Invalid decision test",
            "correlation_id": "invalid-decision-test",
        },
    )
    _expect_integrity_error(
        migrated_engine,
        approval_statement,
        {
            "id": uuid4(),
            "tenant_id": tenant_id,
            "target_user_id": target_id,
            "requester_user_id": approver_id,
            "approver_user_id": approver_id,
            "decision": "approved",
            "reason": "Self approval must fail",
            "correlation_id": "self-approval-test",
        },
    )

    with migrated_engine.begin() as connection:
        connection.execute(
            text(approval_statement),
            {
                "id": uuid4(),
                "tenant_id": tenant_id,
                "target_user_id": target_id,
                "requester_user_id": requester_id,
                "approver_user_id": approver_id,
                "decision": "approved",
                "reason": "Valid approval test",
                "correlation_id": "valid-approval-test",
            },
        )

    _expect_integrity_error(
        migrated_engine,
        approval_statement,
        {
            "id": uuid4(),
            "tenant_id": tenant_id,
            "target_user_id": target_id,
            "requester_user_id": requester_id,
            "approver_user_id": approver_id,
            "decision": "rejected",
            "reason": "Second terminal decision must fail",
            "correlation_id": "second-decision-test",
        },
    )


def test_owned_rows_cascade_and_historical_rows_restrict_deletion(
    migrated_engine: Engine,
) -> None:
    with migrated_engine.begin() as connection:
        tenant_id = _tenant_id(connection)
        cascade_user_id = _insert_user(
            connection,
            tenant_id=tenant_id,
            email="cascade-user@example.test",
            status="active",
        )
        connection.execute(
            text(
                """
                INSERT INTO user_credentials (
                    id, tenant_id, user_id, password_hash, must_change_password
                )
                VALUES (:id, :tenant_id, :user_id, :password_hash, true)
                """
            ),
            {
                "id": uuid4(),
                "tenant_id": tenant_id,
                "user_id": cascade_user_id,
                "password_hash": "$argon2id$integration-test-hash-only",
            },
        )
        _insert_session(
            connection,
            tenant_id=tenant_id,
            user_id=cascade_user_id,
            token_hash=b"a" * 32,
            csrf_token_hash=b"b" * 32,
        )
        connection.execute(text("DELETE FROM users WHERE id = :id"), {"id": cascade_user_id})
        assert (
            connection.scalar(
                text("SELECT count(*) FROM user_credentials WHERE user_id = :id"),
                {"id": cascade_user_id},
            )
            == 0
        )
        assert (
            connection.scalar(
                text("SELECT count(*) FROM auth_sessions WHERE user_id = :id"),
                {"id": cascade_user_id},
            )
            == 0
        )

        restricted_user_id = _insert_user(
            connection,
            tenant_id=tenant_id,
            email="restricted-user@example.test",
            status="active",
        )
        role_id = _role_id(connection)
        _insert_assignment(
            connection,
            tenant_id=tenant_id,
            user_id=restricted_user_id,
            role_id=role_id,
        )

    _expect_integrity_error(
        migrated_engine,
        "DELETE FROM users WHERE id = :id",
        {"id": restricted_user_id},
    )
    _expect_integrity_error(
        migrated_engine,
        "DELETE FROM roles WHERE id = :id",
        {"id": role_id},
    )
    _expect_integrity_error(
        migrated_engine,
        "DELETE FROM tenants WHERE id = :id",
        {"id": tenant_id},
    )

    with migrated_engine.begin() as connection:
        test_role_id = uuid4()
        test_permission_id = uuid4()
        mapping_id = uuid4()
        connection.execute(
            text(
                """
                INSERT INTO roles (id, role_key, display_name)
                VALUES (:id, 'cascade_test_role', 'Cascade Test Role')
                """
            ),
            {"id": test_role_id},
        )
        connection.execute(
            text(
                """
                INSERT INTO permissions (id, permission_key, display_name)
                VALUES (:id, 'cascade.test', 'Cascade Test Permission')
                """
            ),
            {"id": test_permission_id},
        )
        connection.execute(
            text(
                """
                INSERT INTO role_permissions (id, role_id, permission_id)
                VALUES (:id, :role_id, :permission_id)
                """
            ),
            {
                "id": mapping_id,
                "role_id": test_role_id,
                "permission_id": test_permission_id,
            },
        )
        connection.execute(
            text("DELETE FROM permissions WHERE id = :id"),
            {"id": test_permission_id},
        )
        assert (
            connection.scalar(
                text("SELECT count(*) FROM role_permissions WHERE id = :id"),
                {"id": mapping_id},
            )
            == 0
        )
