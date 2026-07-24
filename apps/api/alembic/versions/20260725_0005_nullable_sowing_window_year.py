"""Keep the sowing-window year null until a planting date is confirmed.

Revision ID: 20260725_0005
Revises: 20260725_0004
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20260725_0005"
down_revision: str | None = "20260725_0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column(
        "season_plans",
        "sowing_window_start",
        existing_type=sa.Date(),
        nullable=True,
    )
    op.alter_column(
        "season_plans",
        "sowing_window_end",
        existing_type=sa.Date(),
        nullable=True,
    )


def downgrade() -> None:
    op.execute(
        """
        UPDATE season_plans
        SET
            sowing_window_start = COALESCE(
                sowing_window_start,
                chosen_sowing_date,
                created_at::date
            ),
            sowing_window_end = COALESCE(
                sowing_window_end,
                chosen_sowing_date,
                created_at::date
            )
        WHERE sowing_window_start IS NULL OR sowing_window_end IS NULL
        """
    )
    op.alter_column(
        "season_plans",
        "sowing_window_end",
        existing_type=sa.Date(),
        nullable=False,
    )
    op.alter_column(
        "season_plans",
        "sowing_window_start",
        existing_type=sa.Date(),
        nullable=False,
    )
