"""Add tenant-scoped identity OTP challenge state.

Revision ID: 0003_identity_otp_challenges
Revises: 0002_identity_rbac_foundation
Create Date: 2026-09-03
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_identity_otp_challenges"
down_revision: str | None = "0002_identity_rbac_foundation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create protected, single-use OTP challenge persistence."""
    op.create_table(
        "identity_otp_challenges",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("purpose", sa.String(length=32), nullable=False),
        sa.Column("otp_hash", sa.LargeBinary(length=32), nullable=False),
        sa.Column("failed_attempt_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("correlation_id", sa.String(length=128), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("superseded_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            sa.column("purpose").in_(
                ("account_activation", "password_recovery")
            ),
            name="ck_identity_otp_challenges_purpose",
        ),
        sa.CheckConstraint(
            "octet_length(otp_hash) = 32",
            name="ck_identity_otp_challenges_hash_length",
        ),
        sa.CheckConstraint(
            "failed_attempt_count >= 0",
            name="ck_identity_otp_challenges_failed_attempts",
        ),
        sa.CheckConstraint(
            sa.func.btrim(sa.column("correlation_id")) != sa.literal(""),
            name="ck_identity_otp_challenges_correlation_nonblank",
        ),
        sa.CheckConstraint(
            "expires_at > created_at",
            name="ck_identity_otp_challenges_expiry",
        ),
        sa.CheckConstraint(
            "consumed_at IS NULL OR consumed_at >= created_at",
            name="ck_identity_otp_challenges_consumed_at",
        ),
        sa.CheckConstraint(
            "superseded_at IS NULL OR superseded_at >= created_at",
            name="ck_identity_otp_challenges_superseded_at",
        ),
        sa.CheckConstraint(
            "consumed_at IS NULL OR superseded_at IS NULL",
            name="ck_identity_otp_challenges_terminal_state",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "user_id"],
            ["users.tenant_id", "users.id"],
            name="fk_identity_otp_challenges_user_tenant",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_identity_otp_challenges"),
    )
    op.create_index(
        "ix_identity_otp_challenges_tenant_user_purpose",
        "identity_otp_challenges",
        ["tenant_id", "user_id", "purpose", "created_at"],
    )
    op.create_index(
        "uq_identity_otp_challenges_one_current",
        "identity_otp_challenges",
        ["tenant_id", "user_id", "purpose"],
        unique=True,
        postgresql_where=sa.text("consumed_at IS NULL AND superseded_at IS NULL"),
    )


def downgrade() -> None:
    """Remove only OTP challenge state."""
    op.drop_index(
        "uq_identity_otp_challenges_one_current",
        table_name="identity_otp_challenges",
    )
    op.drop_index(
        "ix_identity_otp_challenges_tenant_user_purpose",
        table_name="identity_otp_challenges",
    )
    op.drop_table("identity_otp_challenges")
