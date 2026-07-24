"""Add Robi/Airtel farmer accounts and revocable sessions.

Revision ID: 20260725_0003
Revises: 20260724_0002
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20260725_0003"
down_revision: str | None = "20260724_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("phone_e164", sa.String(length=16), nullable=True))
    op.add_column("users", sa.Column("mobile_operator", sa.String(length=16), nullable=True))
    op.add_column("users", sa.Column("password_hash", sa.String(length=128), nullable=True))
    op.add_column("users", sa.Column("password_salt", sa.String(length=64), nullable=True))
    op.create_unique_constraint("uq_users_phone_e164", "users", ["phone_e164"])
    op.create_check_constraint(
        "mobile_operator",
        "users",
        "mobile_operator IS NULL OR mobile_operator IN ('robi', 'airtel')",
    )

    op.create_table(
        "user_sessions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "last_used_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_user_sessions"),
        sa.UniqueConstraint("token_hash", name="uq_user_sessions_token_hash"),
    )
    op.create_index(
        "ix_user_sessions_user_expires",
        "user_sessions",
        ["user_id", "expires_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_user_sessions_user_expires", table_name="user_sessions")
    op.drop_table("user_sessions")
    op.drop_constraint("mobile_operator", "users", type_="check")
    op.drop_constraint("uq_users_phone_e164", "users", type_="unique")
    op.drop_column("users", "password_salt")
    op.drop_column("users", "password_hash")
    op.drop_column("users", "mobile_operator")
    op.drop_column("users", "phone_e164")
