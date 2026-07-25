"""Add OTP-gated bdapps CaaS intents for paid advanced actions.

Revision ID: 20260725_0007
Revises: 20260725_0006
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20260725_0007"
down_revision: str | None = "20260725_0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "advanced_payment_intents",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("farm_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("action", sa.String(32), nullable=False),
        sa.Column("status", sa.String(24), server_default=sa.text("'otp_pending'"), nullable=False),
        sa.Column("amount_bdt", sa.Numeric(16, 2), server_default=sa.text("2.00"), nullable=False),
        sa.Column("currency", sa.String(3), server_default=sa.text("'BDT'"), nullable=False),
        sa.Column("idempotency_key", sa.String(255), nullable=False),
        sa.Column("external_transaction_id", sa.String(64), nullable=False),
        sa.Column("otp_reference", sa.String(255), nullable=False),
        sa.Column("request_payload", postgresql.JSONB(), nullable=False),
        sa.Column(
            "result_payload",
            postgresql.JSONB(),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "receipt", postgresql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "action IN ('finance_scenario', 'pest_risk')",
            name="ck_advanced_payment_intents_advanced_payment_action",
        ),
        sa.CheckConstraint(
            "status IN ('otp_pending', 'verifying', 'succeeded', 'failed', "
            "'debit_unknown', 'expired')",
            name="ck_advanced_payment_intents_advanced_payment_status",
        ),
        sa.CheckConstraint(
            "amount_bdt = 2.00", name="ck_advanced_payment_intents_advanced_payment_amount"
        ),
        sa.ForeignKeyConstraint(["farm_id"], ["farms.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("external_transaction_id", name="uq_advanced_payment_intents_external"),
        sa.UniqueConstraint("idempotency_key", name="uq_advanced_payment_intents_idempotency"),
    )
    op.create_index(
        "ix_advanced_payment_user_created", "advanced_payment_intents", ["user_id", "created_at"]
    )


def downgrade() -> None:
    op.drop_table("advanced_payment_intents")
