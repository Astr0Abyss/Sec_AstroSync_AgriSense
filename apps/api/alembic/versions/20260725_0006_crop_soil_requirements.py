"""Add source-traceable crop soil requirements.

Revision ID: 20260725_0006
Revises: 20260725_0005
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20260725_0006"
down_revision: str | None = "20260725_0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "crop_soil_requirements",
        sa.Column("soil_requirement_id", sa.String(160), primary_key=True),
        sa.Column(
            "crop_id",
            sa.String(100),
            sa.ForeignKey("crop_master.crop_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("crop", sa.String(120), nullable=False),
        sa.Column("season", sa.String(100)),
        sa.Column("soil_texture_class", sa.String(100), nullable=False),
        sa.Column("preferred_soil_types", sa.Text(), nullable=False),
        sa.Column("acceptable_soil_types", sa.Text()),
        sa.Column("avoid_soil_conditions", sa.Text()),
        sa.Column("drainage_requirement", sa.Text(), nullable=False),
        sa.Column("land_type", sa.String(160)),
        sa.Column("ph_min", sa.Numeric(18, 6)),
        sa.Column("ph_max", sa.Numeric(18, 6)),
        sa.Column("unit", sa.String(80)),
        sa.Column("source_expression", sa.Text(), nullable=False),
        sa.Column(
            "source_ids",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("source_location", sa.Text()),
        sa.Column("source_year", sa.SmallInteger()),
        sa.Column("data_status", sa.String(64), nullable=False),
        sa.Column("validation_status", sa.String(64), nullable=False),
        sa.Column("notes", sa.Text()),
        sa.Column("content_sha256", sa.String(64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "ix_crop_soil_requirements_crop_id",
        "crop_soil_requirements",
        ["crop_id"],
    )
    op.create_check_constraint(
        "ck_crop_soil_requirements_ph_range",
        "crop_soil_requirements",
        "ph_min IS NULL OR ph_max IS NULL OR ph_min <= ph_max",
    )


def downgrade() -> None:
    op.drop_table("crop_soil_requirements")
