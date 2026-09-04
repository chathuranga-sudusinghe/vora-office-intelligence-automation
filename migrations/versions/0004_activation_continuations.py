"""Add opaque first-password activation continuation state.

Revision ID: 0004_activation_continuations
Revises: 0003_identity_otp_challenges
Create Date: 2026-09-04
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_activation_continuations"
down_revision: str | None = "0003_identity_otp_challenges"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create hashed, single-use activation continuation persistence."""
    op.create_table(
        "activation_continuations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("challenge_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("purpose", sa.String(length=32), nullable=False),
        sa.Column("token_hash", sa.LargeBinary(length=32), nullable=False),
        sa.Column("correlation_id", sa.String(length=128), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            sa.column("purpose") == sa.literal("first_password_setup"),
            name="ck_activation_continuations_purpose",
        ),
        sa.CheckConstraint(
            "octet_length(token_hash) = 32",
            name="ck_activation_continuations_hash_length",
        ),
        sa.CheckConstraint(
            sa.func.btrim(sa.column("correlation_id")) != sa.literal(""),
            name="ck_activation_continuations_correlation_nonblank",
        ),
        sa.CheckConstraint(
            "expires_at > created_at",
            name="ck_activation_continuations_expiry",
        ),
        sa.CheckConstraint(
            "consumed_at IS NULL OR consumed_at >= created_at",
            name="ck_activation_continuations_consumed_at",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "user_id"],
            ["users.tenant_id", "users.id"],
            name="fk_activation_continuations_user_tenant",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["challenge_id"],
            ["identity_otp_challenges.id"],
            name="fk_activation_continuations_challenge",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_activation_continuations"),
        sa.UniqueConstraint("token_hash", name="uq_activation_continuations_token_hash"),
        sa.UniqueConstraint(
            "challenge_id", name="uq_activation_continuations_challenge"
        ),
    )
    op.create_index(
        "ix_activation_continuations_tenant_user_active",
        "activation_continuations",
        ["tenant_id", "user_id", "expires_at"],
        postgresql_where=sa.text("consumed_at IS NULL"),
    )


def downgrade() -> None:
    """Remove only activation continuation state."""
    op.drop_index(
        "ix_activation_continuations_tenant_user_active",
        table_name="activation_continuations",
    )
    op.drop_table("activation_continuations")
