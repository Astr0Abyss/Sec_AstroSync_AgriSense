"""Allow relative activities when only a sourced planting window is known.

Revision ID: 20260725_0004
Revises: 20260725_0003
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20260725_0004"
down_revision: str | None = "20260725_0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column(
        "season_activities",
        "scheduled_start",
        existing_type=sa.Date(),
        nullable=True,
    )
    op.alter_column(
        "season_activities",
        "scheduled_end",
        existing_type=sa.Date(),
        nullable=True,
    )


def downgrade() -> None:
    op.execute(
        """
        UPDATE season_activities AS activity
        SET
            scheduled_start = COALESCE(activity.scheduled_start, plan.sowing_window_start),
            scheduled_end = COALESCE(activity.scheduled_end, plan.sowing_window_start)
        FROM season_plans AS plan
        WHERE activity.season_plan_id = plan.id
          AND (activity.scheduled_start IS NULL OR activity.scheduled_end IS NULL)
        """
    )
    op.alter_column(
        "season_activities",
        "scheduled_end",
        existing_type=sa.Date(),
        nullable=False,
    )
    op.alter_column(
        "season_activities",
        "scheduled_start",
        existing_type=sa.Date(),
        nullable=False,
    )
