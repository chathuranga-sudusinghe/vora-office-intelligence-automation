"""Create the initial OIAP identity and RBAC foundation.

Revision ID: 0002_identity_rbac_foundation
Revises: 0001_phase1_document_foundation
Create Date: 2026-08-28

The seeded UUIDs are fixed, non-secret UUIDv5 values derived from stable OIAP
reference-data names. No users, credentials, departments, sessions, approval
decisions, bootstrap administrators, or real-company data are seeded.
"""

from collections.abc import Sequence
from uuid import UUID

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_identity_rbac_foundation"
down_revision: str | None = "0001_phase1_document_foundation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


SYNTHETIC_TENANT_ID = UUID("8a2a1bd7-c66e-5aae-8ef3-616e351ffd75")

ROLE_IDS = {
    "employee": UUID("893595e7-0218-5143-b9ee-95051382f736"),
    "user_manager": UUID("05cd772d-8565-518c-9592-34bcacb6c3ad"),
    "knowledge_contributor": UUID("49787653-d085-5c17-8a44-19ce60c65dce"),
    "knowledge_approver": UUID("5bb95e54-290b-5ae0-b4c5-51e487241597"),
    "system_admin": UUID("4f8df99d-9ee6-573f-b460-6a166ce78f83"),
}

PERMISSION_IDS = {
    "profile.read_own": UUID("86b9bac3-be4c-5be3-aa57-4f19611fb0ad"),
    "hr_chat.use": UUID("ef183a5c-194f-5903-a7fe-b4bf57321bef"),
    "user.create": UUID("13d1bc2e-f81a-5058-87a7-61828fe599f9"),
    "user.read": UUID("f2ac5287-521f-5eb4-9c12-29a31de7333e"),
    "user.update": UUID("cd66921d-3e9c-57ac-beb0-d29b4c280541"),
    "user.approve": UUID("bad928d4-711f-5320-a4f5-7cf68af72571"),
    "user.disable": UUID("c14fecdb-e482-5869-ba84-1b077f9fb58a"),
    "role.assign": UUID("961c1860-5e4f-5329-936c-fa7e5b703f19"),
    "knowledge.document.submit": UUID("f74befb4-bf4f-5791-ada2-44ed2328c8e2"),
    "knowledge.document.review": UUID("f9e65450-edfa-5d60-bc97-871157897cd9"),
    "knowledge.document.approve": UUID("877c2522-b29a-5d7b-9b0f-56304d67e417"),
}

ROLE_PERMISSION_IDS = {
    ("employee", "profile.read_own"): UUID("98a21dbe-d52a-57b5-89f7-1509334e95cc"),
    ("employee", "hr_chat.use"): UUID("d2e99171-9671-55e6-b531-e566338f9daa"),
    ("user_manager", "profile.read_own"): UUID(
        "e508a0d5-6f8e-5d6b-9d72-b9a9c0217fe8"
    ),
    ("user_manager", "hr_chat.use"): UUID("b3a718cd-2542-5eb6-9987-ed8a990588e2"),
    ("user_manager", "user.create"): UUID("45919168-cdaa-5d22-869d-4c78a2162048"),
    ("user_manager", "user.read"): UUID("78934465-1c22-5e9a-ae80-87f10da5bcc0"),
    ("user_manager", "user.update"): UUID("376df420-1c66-59ce-afd4-6fad754ea9b7"),
    ("user_manager", "user.approve"): UUID(
        "ded387f5-6e8f-5f94-96b6-44e343d04bf2"
    ),
    ("user_manager", "user.disable"): UUID(
        "22ed25fd-a085-5911-9d58-202d428d7f07"
    ),
    ("knowledge_contributor", "profile.read_own"): UUID(
        "4757dca2-7294-5508-9338-27fdcd8577c5"
    ),
    ("knowledge_contributor", "hr_chat.use"): UUID(
        "7d002ac3-3687-5991-9f6e-32b0a9eba866"
    ),
    ("knowledge_contributor", "knowledge.document.submit"): UUID(
        "f6d9799e-d640-5436-89fb-305efb2f6b82"
    ),
    ("knowledge_approver", "profile.read_own"): UUID(
        "f70ee6e2-e32e-5f5f-b0ef-4b67d6750295"
    ),
    ("knowledge_approver", "hr_chat.use"): UUID(
        "8e1de2a7-66b9-5a41-80a5-b1400e1eb7be"
    ),
    ("knowledge_approver", "knowledge.document.review"): UUID(
        "4b14d83d-0510-506f-b616-028f3203544b"
    ),
    ("knowledge_approver", "knowledge.document.approve"): UUID(
        "82071913-8e0b-5ac5-92eb-19cff5ba2661"
    ),
    ("system_admin", "profile.read_own"): UUID(
        "51cd069a-5f79-54d6-b747-dbd58691bb8e"
    ),
    ("system_admin", "user.create"): UUID("ce3e9804-19e2-5791-a4cd-3b0a5e56871b"),
    ("system_admin", "user.read"): UUID("f026c6ec-4c31-530b-8dc0-00ecf6dfaa49"),
    ("system_admin", "user.update"): UUID("fe0cd95e-8138-5e78-ba25-d01adda87c67"),
    ("system_admin", "user.approve"): UUID(
        "6b904190-7441-580c-a858-7338b69787ab"
    ),
    ("system_admin", "user.disable"): UUID(
        "f0d01b08-e47c-58d0-bd6f-45c0a092ca3b"
    ),
    ("system_admin", "role.assign"): UUID("e9feae5d-d168-56d7-a41d-4f4e1547f4ee"),
}

ROLE_PERMISSIONS = {
    "employee": ("profile.read_own", "hr_chat.use"),
    "user_manager": (
        "profile.read_own",
        "hr_chat.use",
        "user.create",
        "user.read",
        "user.update",
        "user.approve",
        "user.disable",
    ),
    "knowledge_contributor": (
        "profile.read_own",
        "hr_chat.use",
        "knowledge.document.submit",
    ),
    "knowledge_approver": (
        "profile.read_own",
        "hr_chat.use",
        "knowledge.document.review",
        "knowledge.document.approve",
    ),
    "system_admin": (
        "profile.read_own",
        "user.create",
        "user.read",
        "user.update",
        "user.approve",
        "user.disable",
        "role.assign",
    ),
}


def _create_identity_tables() -> None:
    op.create_table(
        "tenants",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_key", sa.String(length=120), nullable=False),
        sa.Column("display_name", sa.String(length=200), nullable=False),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'active'"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "tenant_key = lower(btrim(tenant_key)) "
            "AND tenant_key ~ '^[a-z][a-z0-9-]{0,119}$'",
            name="ck_tenants_key_format",
        ),
        sa.CheckConstraint(
            "btrim(display_name) <> ''", name="ck_tenants_display_name_nonblank"
        ),
        sa.CheckConstraint(
            "status IN ('active', 'disabled')", name="ck_tenants_status"
        ),
        sa.CheckConstraint(
            "updated_at >= created_at", name="ck_tenants_timestamps"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_tenants"),
        sa.UniqueConstraint("tenant_key", name="uq_tenants_key"),
    )

    op.create_table(
        "departments",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("department_key", sa.String(length=80), nullable=False),
        sa.Column("display_name", sa.String(length=200), nullable=False),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.true(), nullable=False
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "department_key = lower(btrim(department_key)) "
            "AND department_key ~ '^[a-z][a-z0-9_-]{0,79}$'",
            name="ck_departments_key_format",
        ),
        sa.CheckConstraint(
            "btrim(display_name) <> ''",
            name="ck_departments_display_name_nonblank",
        ),
        sa.CheckConstraint(
            "updated_at >= created_at", name="ck_departments_timestamps"
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            name="fk_departments_tenant",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_departments"),
        sa.UniqueConstraint(
            "tenant_id", "department_key", name="uq_departments_tenant_key"
        ),
        sa.UniqueConstraint("tenant_id", "id", name="uq_departments_tenant_id"),
    )
    op.create_index(
        "ix_departments_tenant_active",
        "departments",
        ["tenant_id", "is_active"],
    )

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("department_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("normalized_email", sa.String(length=320), nullable=False),
        sa.Column("display_name", sa.String(length=200), nullable=False),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'pending'"),
            nullable=False,
        ),
        sa.Column(
            "authorization_version",
            sa.BigInteger(),
            server_default=sa.text("1"),
            nullable=False,
        ),
        sa.Column(
            "created_by_user_id", postgresql.UUID(as_uuid=True), nullable=True
        ),
        sa.Column("created_by_actor_ref", sa.String(length=200), nullable=False),
        sa.Column("creation_correlation_id", sa.String(length=128), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'active', 'rejected', 'disabled')",
            name="ck_users_status",
        ),
        sa.CheckConstraint(
            "btrim(email) <> '' AND email = btrim(email)",
            name="ck_users_email_nonblank",
        ),
        sa.CheckConstraint(
            "normalized_email = lower(btrim(email))",
            name="ck_users_normalized_email",
        ),
        sa.CheckConstraint(
            "btrim(display_name) <> ''", name="ck_users_display_name_nonblank"
        ),
        sa.CheckConstraint(
            "authorization_version >= 1",
            name="ck_users_authorization_version_positive",
        ),
        sa.CheckConstraint(
            "btrim(created_by_actor_ref) <> ''", name="ck_users_actor_ref_nonblank"
        ),
        sa.CheckConstraint(
            "btrim(creation_correlation_id) <> ''",
            name="ck_users_correlation_id_nonblank",
        ),
        sa.CheckConstraint("updated_at >= created_at", name="ck_users_timestamps"),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            name="fk_users_tenant",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "department_id"],
            ["departments.tenant_id", "departments.id"],
            name="fk_users_department_tenant",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "created_by_user_id"],
            ["users.tenant_id", "users.id"],
            name="fk_users_creator_tenant",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint(
            "tenant_id", "normalized_email", name="uq_users_tenant_email"
        ),
        sa.UniqueConstraint("tenant_id", "id", name="uq_users_tenant_id"),
    )
    op.create_index("ix_users_tenant_status", "users", ["tenant_id", "status"])
    op.create_index(
        "ix_users_tenant_department_status",
        "users",
        ["tenant_id", "department_id", "status"],
    )

    op.create_table(
        "user_credentials",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column(
            "must_change_password",
            sa.Boolean(),
            server_default=sa.true(),
            nullable=False,
        ),
        sa.Column("password_changed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "failed_login_count",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "btrim(password_hash) <> ''", name="ck_user_credentials_hash_nonblank"
        ),
        sa.CheckConstraint(
            "failed_login_count >= 0",
            name="ck_user_credentials_failed_count",
        ),
        sa.CheckConstraint(
            "must_change_password OR password_changed_at IS NOT NULL",
            name="ck_user_credentials_changed_state",
        ),
        sa.CheckConstraint(
            "updated_at >= created_at", name="ck_user_credentials_timestamps"
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "user_id"],
            ["users.tenant_id", "users.id"],
            name="fk_user_credentials_user_tenant",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_user_credentials"),
        sa.UniqueConstraint("user_id", name="uq_user_credentials_user"),
    )

    op.create_table(
        "roles",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role_key", sa.String(length=80), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "role_key ~ '^[a-z][a-z0-9_]{0,79}$'", name="ck_roles_key_format"
        ),
        sa.CheckConstraint(
            "btrim(display_name) <> ''", name="ck_roles_display_name_nonblank"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_roles"),
        sa.UniqueConstraint("role_key", name="uq_roles_key"),
    )

    op.create_table(
        "permissions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("permission_key", sa.String(length=120), nullable=False),
        sa.Column("display_name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "permission_key ~ '^[a-z][a-z0-9_.]{0,119}$'",
            name="ck_permissions_key_format",
        ),
        sa.CheckConstraint(
            "btrim(display_name) <> ''",
            name="ck_permissions_display_name_nonblank",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_permissions"),
        sa.UniqueConstraint("permission_key", name="uq_permissions_key"),
    )

    op.create_table(
        "role_permissions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("permission_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["role_id"],
            ["roles.id"],
            name="fk_role_permissions_role",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["permission_id"],
            ["permissions.id"],
            name="fk_role_permissions_permission",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_role_permissions"),
        sa.UniqueConstraint(
            "role_id",
            "permission_id",
            name="uq_role_permissions_role_permission",
        ),
    )
    op.create_index(
        "ix_role_permissions_permission", "role_permissions", ["permission_id"]
    )

    op.create_table(
        "user_role_assignments",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "assigned_by_user_id", postgresql.UUID(as_uuid=True), nullable=True
        ),
        sa.Column("assigned_by_actor_ref", sa.String(length=200), nullable=False),
        sa.Column(
            "assignment_correlation_id", sa.String(length=128), nullable=False
        ),
        sa.Column(
            "assigned_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("revoked_by_actor_ref", sa.String(length=200), nullable=True),
        sa.Column("revocation_reason", sa.Text(), nullable=True),
        sa.Column(
            "revocation_correlation_id", sa.String(length=128), nullable=True
        ),
        sa.CheckConstraint(
            "btrim(assigned_by_actor_ref) <> ''",
            name="ck_user_role_assignments_actor_nonblank",
        ),
        sa.CheckConstraint(
            "btrim(assignment_correlation_id) <> ''",
            name="ck_user_role_assignments_correlation_nonblank",
        ),
        sa.CheckConstraint(
            "revoked_at IS NULL OR revoked_at >= assigned_at",
            name="ck_user_role_assignments_revocation_time",
        ),
        sa.CheckConstraint(
            "(revoked_at IS NULL "
            "AND revoked_by_user_id IS NULL "
            "AND revoked_by_actor_ref IS NULL "
            "AND revocation_reason IS NULL "
            "AND revocation_correlation_id IS NULL) "
            "OR (revoked_at IS NOT NULL "
            "AND revoked_by_actor_ref IS NOT NULL "
            "AND btrim(revoked_by_actor_ref) <> '' "
            "AND revocation_correlation_id IS NOT NULL "
            "AND btrim(revocation_correlation_id) <> '')",
            name="ck_user_role_assignments_revocation_metadata",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "user_id"],
            ["users.tenant_id", "users.id"],
            name="fk_user_role_assignments_user_tenant",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "assigned_by_user_id"],
            ["users.tenant_id", "users.id"],
            name="fk_user_role_assignments_assigner_tenant",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "revoked_by_user_id"],
            ["users.tenant_id", "users.id"],
            name="fk_user_role_assignments_revoker_tenant",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["role_id"],
            ["roles.id"],
            name="fk_user_role_assignments_role",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_user_role_assignments"),
    )
    op.create_index(
        "uq_user_role_assignments_one_active",
        "user_role_assignments",
        ["tenant_id", "user_id", "role_id"],
        unique=True,
        postgresql_where=sa.text("revoked_at IS NULL"),
    )
    op.create_index(
        "ix_user_role_assignments_user_history",
        "user_role_assignments",
        ["tenant_id", "user_id", "assigned_at"],
    )
    op.create_index(
        "ix_user_role_assignments_tenant_role_active",
        "user_role_assignments",
        ["tenant_id", "role_id", "user_id"],
        postgresql_where=sa.text("revoked_at IS NULL"),
    )

    op.create_table(
        "auth_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("token_hash", postgresql.BYTEA(), nullable=False),
        sa.Column("csrf_token_hash", postgresql.BYTEA(), nullable=False),
        sa.Column("authorization_version", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "last_seen_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revocation_reason", sa.String(length=240), nullable=True),
        sa.CheckConstraint(
            "octet_length(token_hash) = 32",
            name="ck_auth_sessions_token_hash_length",
        ),
        sa.CheckConstraint(
            "octet_length(csrf_token_hash) = 32",
            name="ck_auth_sessions_csrf_hash_length",
        ),
        sa.CheckConstraint(
            "authorization_version >= 1",
            name="ck_auth_sessions_authorization_version",
        ),
        sa.CheckConstraint(
            "expires_at > created_at", name="ck_auth_sessions_expiry"
        ),
        sa.CheckConstraint(
            "last_seen_at >= created_at", name="ck_auth_sessions_last_seen"
        ),
        sa.CheckConstraint(
            "revoked_at IS NULL OR revoked_at >= created_at",
            name="ck_auth_sessions_revocation_time",
        ),
        sa.CheckConstraint(
            "revocation_reason IS NULL OR "
            "(revoked_at IS NOT NULL AND btrim(revocation_reason) <> '')",
            name="ck_auth_sessions_revocation_reason",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "user_id"],
            ["users.tenant_id", "users.id"],
            name="fk_auth_sessions_user_tenant",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_auth_sessions"),
        sa.UniqueConstraint("token_hash", name="uq_auth_sessions_token_hash"),
    )
    op.create_index(
        "ix_auth_sessions_user_active",
        "auth_sessions",
        ["tenant_id", "user_id", "expires_at"],
        postgresql_where=sa.text("revoked_at IS NULL"),
    )
    op.create_index(
        "ix_auth_sessions_active_expiry",
        "auth_sessions",
        ["expires_at"],
        postgresql_where=sa.text("revoked_at IS NULL"),
    )
    op.create_index(
        "ix_auth_sessions_revoked_at",
        "auth_sessions",
        ["revoked_at"],
        postgresql_where=sa.text("revoked_at IS NOT NULL"),
    )

    op.create_table(
        "user_approval_decisions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("target_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("requester_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("approver_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("decision", sa.String(length=20), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("correlation_id", sa.String(length=128), nullable=False),
        sa.Column(
            "decided_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "decision IN ('approved', 'rejected')",
            name="ck_user_approval_decisions_decision",
        ),
        sa.CheckConstraint(
            "btrim(reason) <> ''", name="ck_user_approval_decisions_reason_nonblank"
        ),
        sa.CheckConstraint(
            "btrim(correlation_id) <> ''",
            name="ck_user_approval_decisions_correlation_nonblank",
        ),
        sa.CheckConstraint(
            "requester_user_id <> approver_user_id",
            name="ck_user_approval_decisions_no_self_approval",
        ),
        sa.CheckConstraint(
            "approver_user_id <> target_user_id",
            name="ck_user_approval_decisions_approver_not_target",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "target_user_id"],
            ["users.tenant_id", "users.id"],
            name="fk_user_approval_decisions_target_tenant",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "requester_user_id"],
            ["users.tenant_id", "users.id"],
            name="fk_user_approval_decisions_requester_tenant",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "approver_user_id"],
            ["users.tenant_id", "users.id"],
            name="fk_user_approval_decisions_approver_tenant",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_user_approval_decisions"),
        sa.UniqueConstraint(
            "target_user_id", name="uq_user_approval_decisions_target"
        ),
    )
    op.create_index(
        "ix_user_approval_decisions_requester",
        "user_approval_decisions",
        ["tenant_id", "requester_user_id", "decided_at"],
    )
    op.create_index(
        "ix_user_approval_decisions_approver",
        "user_approval_decisions",
        ["tenant_id", "approver_user_id", "decided_at"],
    )
    op.create_index(
        "ix_user_approval_decisions_correlation_id",
        "user_approval_decisions",
        ["correlation_id"],
    )


def _seed_reference_data() -> None:
    tenants = sa.table(
        "tenants",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("tenant_key", sa.String(length=120)),
        sa.column("display_name", sa.String(length=200)),
        sa.column("status", sa.String(length=20)),
    )
    roles = sa.table(
        "roles",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("role_key", sa.String(length=80)),
        sa.column("display_name", sa.String(length=120)),
        sa.column("description", sa.Text()),
    )
    permissions = sa.table(
        "permissions",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("permission_key", sa.String(length=120)),
        sa.column("display_name", sa.String(length=160)),
        sa.column("description", sa.Text()),
    )
    role_permissions = sa.table(
        "role_permissions",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("role_id", postgresql.UUID(as_uuid=True)),
        sa.column("permission_id", postgresql.UUID(as_uuid=True)),
    )

    op.bulk_insert(
        tenants,
        [
            {
                "id": SYNTHETIC_TENANT_ID,
                "tenant_key": "tenant-synthetic",
                "display_name": "OIAP Synthetic Tenant",
                "status": "active",
            }
        ],
    )

    role_metadata = {
        "employee": (
            "Employee",
            "Uses approved employee-facing OIAP capabilities.",
        ),
        "user_manager": (
            "User Manager",
            "Manages user lifecycle within an authorized tenant scope.",
        ),
        "knowledge_contributor": (
            "Knowledge Contributor",
            "Submits knowledge documents without approval authority.",
        ),
        "knowledge_approver": (
            "Knowledge Approver",
            "Reviews and approves eligible knowledge documents.",
        ),
        "system_admin": (
            "System Administrator",
            "Administers platform identity without implicit HR knowledge access.",
        ),
    }
    op.bulk_insert(
        roles,
        [
            {
                "id": ROLE_IDS[role_key],
                "role_key": role_key,
                "display_name": role_metadata[role_key][0],
                "description": role_metadata[role_key][1],
            }
            for role_key in ROLE_PERMISSIONS
        ],
    )

    permission_metadata = {
        "profile.read_own": "Read Own Profile",
        "hr_chat.use": "Use HR Knowledge Chat",
        "user.create": "Create User Requests",
        "user.read": "Read Users",
        "user.update": "Update Users",
        "user.approve": "Approve Users",
        "user.disable": "Disable Users",
        "role.assign": "Assign Roles",
        "knowledge.document.submit": "Submit Knowledge Documents",
        "knowledge.document.review": "Review Knowledge Documents",
        "knowledge.document.approve": "Approve Knowledge Documents",
    }
    op.bulk_insert(
        permissions,
        [
            {
                "id": permission_id,
                "permission_key": permission_key,
                "display_name": permission_metadata[permission_key],
                "description": f"Stable OIAP permission: {permission_key}",
            }
            for permission_key, permission_id in PERMISSION_IDS.items()
        ],
    )

    op.bulk_insert(
        role_permissions,
        [
            {
                "id": ROLE_PERMISSION_IDS[(role_key, permission_key)],
                "role_id": ROLE_IDS[role_key],
                "permission_id": PERMISSION_IDS[permission_key],
            }
            for role_key, permission_keys in ROLE_PERMISSIONS.items()
            for permission_key in permission_keys
        ],
    )


def upgrade() -> None:
    """Create identity/RBAC tables and deterministic reference data."""
    _create_identity_tables()
    _seed_reference_data()


def downgrade() -> None:
    """Remove only the identity/RBAC foundation and retain revision 0001."""
    op.drop_table("user_approval_decisions")

    op.drop_index("ix_auth_sessions_revoked_at", table_name="auth_sessions")
    op.drop_index("ix_auth_sessions_active_expiry", table_name="auth_sessions")
    op.drop_index("ix_auth_sessions_user_active", table_name="auth_sessions")
    op.drop_table("auth_sessions")

    op.drop_index(
        "ix_user_role_assignments_tenant_role_active",
        table_name="user_role_assignments",
    )
    op.drop_index(
        "uq_user_role_assignments_one_active",
        table_name="user_role_assignments",
    )
    op.drop_table("user_role_assignments")

    op.drop_table("user_credentials")
    op.drop_table("role_permissions")
    op.drop_table("users")
    op.drop_table("departments")
    op.drop_table("roles")
    op.drop_table("permissions")
    op.drop_table("tenants")
