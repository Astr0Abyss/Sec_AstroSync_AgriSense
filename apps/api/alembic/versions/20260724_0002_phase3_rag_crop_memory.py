"""Add Phase 3 structured crop and RAG metadata.

Revision ID: 20260724_0002
Revises: 20260724_0001
Create Date: 2026-07-24
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision: str = "20260724_0002"
down_revision: str | None = "20260724_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NOW = sa.text("now()")
EMPTY_ARRAY = sa.text("'[]'::jsonb")
TIMESTAMP_TZ = sa.DateTime(timezone=True)


def _provenance_columns() -> list[sa.Column[object]]:
    return [
        sa.Column("source_expression", sa.Text(), nullable=False),
        sa.Column("source_ids", JSONB, server_default=EMPTY_ARRAY, nullable=False),
        sa.Column("source_location", sa.Text(), nullable=True),
        sa.Column("source_year", sa.SmallInteger(), nullable=True),
        sa.Column("data_status", sa.String(64), nullable=False),
        sa.Column("validation_status", sa.String(64), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("content_sha256", sa.String(64), nullable=False),
        sa.Column("created_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        sa.Column("updated_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
    ]


def _crop_foreign_key() -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(["crop_id"], ["crop_master.crop_id"], ondelete="CASCADE")


def _create_source_and_crop_master() -> None:
    op.create_table(
        "crop_sources",
        sa.Column("source_id", sa.String(160), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("organization", sa.String(200), nullable=False),
        sa.Column("source_type", sa.String(80), nullable=False),
        sa.Column("source_quality", sa.String(80), nullable=False),
        sa.Column("language", sa.String(16), nullable=False),
        sa.Column("publication_year", sa.SmallInteger(), nullable=True),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("local_filename", sa.Text(), nullable=True),
        sa.Column("accessed_date", sa.Date(), nullable=True),
        sa.Column("license_or_terms", sa.Text(), nullable=True),
        sa.Column("redistribution_status", sa.String(64), nullable=False),
        sa.Column("pages_or_sheets_used", sa.Text(), nullable=True),
        sa.Column("relevant_crops", sa.Text(), nullable=True),
        sa.Column("relevant_topics", sa.Text(), nullable=True),
        sa.Column("checksum_sha256", sa.String(64), nullable=True),
        sa.Column("review_status", sa.String(64), nullable=False),
        sa.Column("data_status", sa.String(64), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("content_sha256", sa.String(64), nullable=False),
        sa.Column("created_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        sa.Column("updated_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        sa.PrimaryKeyConstraint("source_id"),
    )

    op.create_table(
        "crop_master",
        sa.Column("crop_id", sa.String(100), nullable=False),
        sa.Column("crop", sa.String(120), nullable=False),
        sa.Column("crop_name_bn", sa.String(160), nullable=True),
        sa.Column("scientific_name", sa.String(200), nullable=True),
        sa.Column("crop_category", sa.String(100), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("primary_season", sa.String(100), nullable=False),
        sa.Column("value", sa.Numeric(18, 6), nullable=True),
        sa.Column("value_max", sa.Numeric(18, 6), nullable=True),
        sa.Column("unit", sa.String(80), nullable=True),
        sa.Column("metric", sa.String(100), nullable=True),
        sa.Column("risk_level", sa.String(64), nullable=True),
        *_provenance_columns(),
        sa.PrimaryKeyConstraint("crop_id"),
    )


def _create_crop_detail_tables() -> None:
    op.create_table(
        "crop_requirements",
        sa.Column("requirement_id", sa.String(160), nullable=False),
        sa.Column("crop_id", sa.String(100), nullable=False),
        sa.Column("crop", sa.String(120), nullable=False),
        sa.Column("season", sa.String(100), nullable=True),
        sa.Column("requirement_type", sa.String(100), nullable=False),
        sa.Column("growth_stage", sa.String(120), nullable=True),
        sa.Column("parameter", sa.String(120), nullable=False),
        sa.Column("value", sa.Numeric(18, 6), nullable=True),
        sa.Column("value_min", sa.Numeric(18, 6), nullable=True),
        sa.Column("value_max", sa.Numeric(18, 6), nullable=True),
        sa.Column("unit", sa.String(80), nullable=True),
        *_provenance_columns(),
        _crop_foreign_key(),
        sa.PrimaryKeyConstraint("requirement_id"),
    )
    op.create_index("ix_crop_requirements_crop_id", "crop_requirements", ["crop_id"])

    op.create_table(
        "crop_calendar",
        sa.Column("calendar_id", sa.String(160), nullable=False),
        sa.Column("crop_id", sa.String(100), nullable=False),
        sa.Column("crop", sa.String(120), nullable=False),
        sa.Column("season", sa.String(100), nullable=True),
        sa.Column("activity_type", sa.String(100), nullable=False),
        sa.Column("activity", sa.Text(), nullable=False),
        sa.Column("start_month_day", sa.String(5), nullable=True),
        sa.Column("end_month_day", sa.String(5), nullable=True),
        sa.Column("value", sa.Numeric(18, 6), nullable=True),
        sa.Column("value_max", sa.Numeric(18, 6), nullable=True),
        sa.Column("unit", sa.String(80), nullable=True),
        *_provenance_columns(),
        _crop_foreign_key(),
        sa.PrimaryKeyConstraint("calendar_id"),
    )
    op.create_index("ix_crop_calendar_crop_id", "crop_calendar", ["crop_id"])

    op.create_table(
        "fertilizer_schedule",
        sa.Column("fertilizer_id", sa.String(160), nullable=False),
        sa.Column("crop_id", sa.String(100), nullable=False),
        sa.Column("crop", sa.String(120), nullable=False),
        sa.Column("season", sa.String(100), nullable=True),
        sa.Column("growth_stage", sa.String(120), nullable=True),
        sa.Column("fertilizer_name", sa.String(160), nullable=False),
        sa.Column("value", sa.Numeric(18, 6), nullable=True),
        sa.Column("value_min", sa.Numeric(18, 6), nullable=True),
        sa.Column("value_max", sa.Numeric(18, 6), nullable=True),
        sa.Column("unit", sa.String(80), nullable=True),
        sa.Column("original_value_min", sa.Numeric(18, 6), nullable=True),
        sa.Column("original_value_max", sa.Numeric(18, 6), nullable=True),
        sa.Column("original_unit", sa.String(80), nullable=True),
        sa.Column("application_method", sa.Text(), nullable=True),
        *_provenance_columns(),
        _crop_foreign_key(),
        sa.PrimaryKeyConstraint("fertilizer_id"),
    )
    op.create_index("ix_fertilizer_schedule_crop_id", "fertilizer_schedule", ["crop_id"])

    op.create_table(
        "irrigation_schedule",
        sa.Column("irrigation_id", sa.String(160), nullable=False),
        sa.Column("crop_id", sa.String(100), nullable=False),
        sa.Column("crop", sa.String(120), nullable=False),
        sa.Column("season", sa.String(100), nullable=True),
        sa.Column("growth_stage", sa.String(120), nullable=True),
        sa.Column("irrigation_event_no", sa.Integer(), nullable=True),
        sa.Column("value", sa.Numeric(18, 6), nullable=True),
        sa.Column("value_max", sa.Numeric(18, 6), nullable=True),
        sa.Column("unit", sa.String(80), nullable=True),
        sa.Column("water_depth_mm", sa.Numeric(18, 6), nullable=True),
        sa.Column("method", sa.Text(), nullable=True),
        *_provenance_columns(),
        _crop_foreign_key(),
        sa.PrimaryKeyConstraint("irrigation_id"),
    )
    op.create_index("ix_irrigation_schedule_crop_id", "irrigation_schedule", ["crop_id"])

    op.create_table(
        "crop_costs",
        sa.Column("cost_id", sa.String(160), nullable=False),
        sa.Column("crop_id", sa.String(100), nullable=False),
        sa.Column("crop", sa.String(120), nullable=False),
        sa.Column("season", sa.String(100), nullable=True),
        sa.Column("cost_category", sa.String(120), nullable=False),
        sa.Column("item_name", sa.Text(), nullable=False),
        sa.Column("quantity_per_acre", sa.Numeric(18, 6), nullable=True),
        sa.Column("quantity_unit", sa.String(80), nullable=True),
        sa.Column("unit_cost_bdt", sa.Numeric(18, 6), nullable=True),
        sa.Column("value", sa.Numeric(18, 6), nullable=True),
        sa.Column("unit", sa.String(80), nullable=True),
        sa.Column("price_date", sa.Date(), nullable=True),
        sa.Column("location_scope", sa.Text(), nullable=True),
        sa.Column("calculation_rule", sa.Text(), nullable=True),
        *_provenance_columns(),
        _crop_foreign_key(),
        sa.PrimaryKeyConstraint("cost_id"),
    )
    op.create_index("ix_crop_costs_crop_id", "crop_costs", ["crop_id"])

    op.create_table(
        "expected_yields",
        sa.Column("yield_id", sa.String(160), nullable=False),
        sa.Column("crop_id", sa.String(100), nullable=False),
        sa.Column("crop", sa.String(120), nullable=False),
        sa.Column("season", sa.String(100), nullable=True),
        sa.Column("value", sa.Numeric(18, 6), nullable=True),
        sa.Column("value_min", sa.Numeric(18, 6), nullable=True),
        sa.Column("value_max", sa.Numeric(18, 6), nullable=True),
        sa.Column("unit", sa.String(80), nullable=True),
        *_provenance_columns(),
        _crop_foreign_key(),
        sa.PrimaryKeyConstraint("yield_id"),
    )
    op.create_index("ix_expected_yields_crop_id", "expected_yields", ["crop_id"])

    op.create_table(
        "market_price_assumptions",
        sa.Column("price_id", sa.String(160), nullable=False),
        sa.Column("crop_id", sa.String(100), nullable=False),
        sa.Column("crop", sa.String(120), nullable=False),
        sa.Column("commodity", sa.String(160), nullable=False),
        sa.Column("value", sa.Numeric(18, 6), nullable=True),
        sa.Column("value_min", sa.Numeric(18, 6), nullable=True),
        sa.Column("value_max", sa.Numeric(18, 6), nullable=True),
        sa.Column("unit", sa.String(80), nullable=True),
        sa.Column("price_date", sa.Date(), nullable=True),
        sa.Column("market_or_location", sa.Text(), nullable=True),
        sa.Column("price_basis", sa.Text(), nullable=True),
        *_provenance_columns(),
        _crop_foreign_key(),
        sa.PrimaryKeyConstraint("price_id"),
    )
    op.create_index("ix_market_price_assumptions_crop_id", "market_price_assumptions", ["crop_id"])

    op.create_table(
        "crop_financial_baselines",
        sa.Column("projection_id", sa.String(160), nullable=False),
        sa.Column("crop_id", sa.String(100), nullable=False),
        sa.Column("crop", sa.String(120), nullable=False),
        sa.Column("season", sa.String(100), nullable=True),
        sa.Column("expected_yield_kg_per_acre", sa.Numeric(18, 6), nullable=True),
        sa.Column("market_price_bdt_per_kg", sa.Numeric(18, 6), nullable=True),
        sa.Column("total_cost_bdt_per_acre", sa.Numeric(18, 6), nullable=True),
        sa.Column("revenue_bdt_per_acre", sa.Numeric(18, 6), nullable=True),
        sa.Column("net_profit_bdt_per_acre", sa.Numeric(18, 6), nullable=True),
        sa.Column("roi_percent", sa.Numeric(18, 6), nullable=True),
        sa.Column("break_even_price_bdt_per_kg", sa.Numeric(18, 6), nullable=True),
        sa.Column("break_even_yield_kg_per_acre", sa.Numeric(18, 6), nullable=True),
        sa.Column("unit", sa.String(80), nullable=True),
        *_provenance_columns(),
        _crop_foreign_key(),
        sa.PrimaryKeyConstraint("projection_id"),
    )
    op.create_index("ix_crop_financial_baselines_crop_id", "crop_financial_baselines", ["crop_id"])

    op.create_table(
        "crop_validation_issues",
        sa.Column("issue_id", sa.String(160), nullable=False),
        sa.Column("crop", sa.String(120), nullable=True),
        sa.Column("crop_id", sa.String(100), nullable=True),
        sa.Column("file_name", sa.Text(), nullable=False),
        sa.Column("row_or_record_id", sa.String(200), nullable=True),
        sa.Column("field_name", sa.String(160), nullable=True),
        sa.Column("issue_type", sa.String(120), nullable=False),
        sa.Column("severity", sa.String(64), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("suggested_action", sa.Text(), nullable=True),
        sa.Column("source_expression", sa.Text(), nullable=True),
        sa.Column("source_ids", JSONB, server_default=EMPTY_ARRAY, nullable=False),
        sa.Column("assigned_to", sa.String(160), nullable=True),
        sa.Column("resolution_status", sa.String(64), nullable=False),
        sa.Column("value", sa.Text(), nullable=True),
        sa.Column("unit", sa.String(80), nullable=True),
        sa.Column("source_location", sa.Text(), nullable=True),
        sa.Column("source_year", sa.SmallInteger(), nullable=True),
        sa.Column("data_status", sa.String(64), nullable=False),
        sa.Column("validation_status", sa.String(64), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("content_sha256", sa.String(64), nullable=False),
        sa.Column("created_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        sa.Column("updated_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        _crop_foreign_key(),
        sa.PrimaryKeyConstraint("issue_id"),
    )
    op.create_index("ix_crop_validation_issues_crop_id", "crop_validation_issues", ["crop_id"])


def _extend_rag_tables() -> None:
    op.alter_column("rag_documents", "source_url", existing_type=sa.Text(), nullable=True)
    op.add_column("rag_chunks", sa.Column("external_chunk_id", sa.String(160), nullable=True))
    op.add_column("rag_chunks", sa.Column("crop_id", sa.String(100), nullable=True))
    op.add_column("rag_chunks", sa.Column("data_status", sa.String(64), nullable=True))
    op.add_column("rag_chunks", sa.Column("validation_status", sa.String(64), nullable=True))
    op.add_column("rag_chunks", sa.Column("embedding_model", sa.String(128), nullable=True))
    op.add_column("rag_chunks", sa.Column("embedding_dimensions", sa.SmallInteger(), nullable=True))
    op.create_unique_constraint(
        "uq_rag_chunks_external_chunk_id", "rag_chunks", ["external_chunk_id"]
    )
    op.create_unique_constraint("uq_rag_chunks_content_sha256", "rag_chunks", ["content_sha256"])
    op.create_check_constraint(
        "embedding_dimensions_1536",
        "rag_chunks",
        "embedding_dimensions IS NULL OR embedding_dimensions = 1536",
    )
    op.create_index("ix_rag_chunks_crop_id", "rag_chunks", ["crop_id"])
    op.create_index("ix_rag_chunks_data_status", "rag_chunks", ["data_status"])
    op.create_index("ix_rag_chunks_validation_status", "rag_chunks", ["validation_status"])


def upgrade() -> None:
    _create_source_and_crop_master()
    _create_crop_detail_tables()
    _extend_rag_tables()


def downgrade() -> None:
    op.drop_index("ix_rag_chunks_validation_status", table_name="rag_chunks")
    op.drop_index("ix_rag_chunks_data_status", table_name="rag_chunks")
    op.drop_index("ix_rag_chunks_crop_id", table_name="rag_chunks")
    op.drop_constraint("embedding_dimensions_1536", "rag_chunks", type_="check")
    op.drop_constraint("uq_rag_chunks_content_sha256", "rag_chunks", type_="unique")
    op.drop_constraint("uq_rag_chunks_external_chunk_id", "rag_chunks", type_="unique")
    op.drop_column("rag_chunks", "embedding_dimensions")
    op.drop_column("rag_chunks", "embedding_model")
    op.drop_column("rag_chunks", "validation_status")
    op.drop_column("rag_chunks", "data_status")
    op.drop_column("rag_chunks", "crop_id")
    op.drop_column("rag_chunks", "external_chunk_id")
    op.execute("UPDATE rag_documents SET source_url = '' WHERE source_url IS NULL")
    op.alter_column("rag_documents", "source_url", existing_type=sa.Text(), nullable=False)

    op.drop_table("crop_validation_issues")
    op.drop_table("crop_financial_baselines")
    op.drop_table("market_price_assumptions")
    op.drop_table("expected_yields")
    op.drop_table("crop_costs")
    op.drop_table("irrigation_schedule")
    op.drop_table("fertilizer_schedule")
    op.drop_table("crop_calendar")
    op.drop_table("crop_requirements")
    op.drop_table("crop_master")
    op.drop_table("crop_sources")
