"""Create the Phase 1 AgriSense application schema.

Revision ID: 20260724_0001
Revises:
Create Date: 2026-07-24
"""

from collections.abc import Sequence

import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20260724_0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UUID = postgresql.UUID(as_uuid=True)
JSONB = postgresql.JSONB(astext_type=sa.Text())
TIMESTAMP_TZ = sa.DateTime(timezone=True)
NOW = sa.text("now()")
NEW_UUID = sa.text("gen_random_uuid()")
EMPTY_OBJECT = sa.text("'{}'::jsonb")
EMPTY_ARRAY = sa.text("'[]'::jsonb")


def upgrade() -> None:
    # The schema directly depends on gen_random_uuid() and vector(1536). Neon
    # already enables these in normal environments; IF NOT EXISTS keeps the
    # reviewed migration safe on a fresh development branch.
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    _create_identity_and_memory_tables()
    _create_rag_tables()
    _create_agent_trace_tables()
    _create_domain_output_tables()
    _create_payment_table()


def _create_identity_and_memory_tables() -> None:
    op.create_table(
        "users",
        sa.Column("id", UUID, server_default=NEW_UUID, nullable=False),
        sa.Column("external_subject", sa.String(255), nullable=True),
        sa.Column("display_name", sa.String(160), nullable=True),
        sa.Column(
            "preferred_language",
            sa.String(16),
            server_default=sa.text("'en'"),
            nullable=False,
        ),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("created_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        sa.Column("updated_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("external_subject", name="uq_users_external_subject"),
    )

    op.create_table(
        "farms",
        sa.Column("id", UUID, server_default=NEW_UUID, nullable=False),
        sa.Column("user_id", UUID, nullable=False),
        sa.Column("name", sa.String(160), nullable=True),
        sa.Column("location_text", sa.Text(), nullable=True),
        sa.Column("normalized_location", sa.Text(), nullable=True),
        sa.Column("latitude", sa.Numeric(9, 6), nullable=True),
        sa.Column("longitude", sa.Numeric(9, 6), nullable=True),
        sa.Column("timezone", sa.String(64), nullable=True),
        sa.Column("created_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        sa.Column("updated_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        sa.CheckConstraint(
            "latitude IS NULL OR latitude BETWEEN -90 AND 90",
            name="latitude_range",
        ),
        sa.CheckConstraint(
            "longitude IS NULL OR longitude BETWEEN -180 AND 180",
            name="longitude_range",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_farms_user_created", "farms", ["user_id", "created_at"])

    op.create_table(
        "farm_profiles",
        sa.Column("id", UUID, server_default=NEW_UUID, nullable=False),
        sa.Column("farm_id", UUID, nullable=False),
        sa.Column("farm_size_value", sa.Numeric(14, 4), nullable=True),
        sa.Column("farm_size_unit", sa.String(32), nullable=True),
        sa.Column("normalized_acres", sa.Numeric(14, 4), nullable=True),
        sa.Column("normalized_hectares", sa.Numeric(14, 4), nullable=True),
        sa.Column("soil_type", sa.String(100), nullable=True),
        sa.Column("water_availability", sa.String(100), nullable=True),
        sa.Column("budget_bdt", sa.Numeric(16, 2), nullable=True),
        sa.Column("target_season", sa.String(100), nullable=True),
        sa.Column("previous_experience", sa.Text(), nullable=True),
        sa.Column("preferred_crops", JSONB, server_default=EMPTY_ARRAY, nullable=False),
        sa.Column("irrigation_method", sa.String(100), nullable=True),
        sa.Column("preferred_language", sa.String(16), nullable=True),
        sa.Column("risk_tolerance", sa.String(32), nullable=True),
        sa.Column("additional_data", JSONB, server_default=EMPTY_OBJECT, nullable=False),
        sa.Column("confirmed_at", TIMESTAMP_TZ, nullable=True),
        sa.Column("created_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        sa.Column("updated_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        sa.CheckConstraint(
            "farm_size_value IS NULL OR farm_size_value > 0",
            name="farm_size_positive",
        ),
        sa.CheckConstraint(
            "normalized_acres IS NULL OR normalized_acres > 0",
            name="acres_positive",
        ),
        sa.CheckConstraint(
            "normalized_hectares IS NULL OR normalized_hectares > 0",
            name="hectares_positive",
        ),
        sa.CheckConstraint(
            "budget_bdt IS NULL OR budget_bdt >= 0",
            name="budget_nonnegative",
        ),
        sa.ForeignKeyConstraint(["farm_id"], ["farms.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("farm_id", name="uq_farm_profiles_farm_id"),
    )

    op.create_table(
        "conversations",
        sa.Column("id", UUID, server_default=NEW_UUID, nullable=False),
        sa.Column("user_id", UUID, nullable=False),
        sa.Column("farm_id", UUID, nullable=False),
        sa.Column(
            "status",
            sa.String(32),
            server_default=sa.text("'active'"),
            nullable=False,
        ),
        sa.Column(
            "language",
            sa.String(16),
            server_default=sa.text("'en'"),
            nullable=False,
        ),
        sa.Column(
            "current_stage",
            sa.String(64),
            server_default=sa.text("'intake'"),
            nullable=False,
        ),
        sa.Column("title", sa.String(200), nullable=True),
        sa.Column("last_activity_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        sa.Column("created_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        sa.Column("updated_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        sa.CheckConstraint(
            "status IN ('active', 'waiting_for_input', 'completed', 'failed', 'archived')",
            name="status",
        ),
        sa.ForeignKeyConstraint(["farm_id"], ["farms.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_conversations_user_created",
        "conversations",
        ["user_id", "created_at"],
    )
    op.create_index(
        "ix_conversations_farm_created",
        "conversations",
        ["farm_id", "created_at"],
    )

    op.create_table(
        "messages",
        sa.Column("id", UUID, server_default=NEW_UUID, nullable=False),
        sa.Column("conversation_id", UUID, nullable=False),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("language", sa.String(16), nullable=True),
        sa.Column("structured_content", JSONB, server_default=EMPTY_OBJECT, nullable=False),
        sa.Column("provider_message_id", sa.String(255), nullable=True),
        sa.Column("created_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        sa.CheckConstraint("role IN ('user', 'assistant', 'system', 'tool')", name="role"),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_messages_conversation_created",
        "messages",
        ["conversation_id", "created_at"],
    )

    op.create_table(
        "conversation_summaries",
        sa.Column("id", UUID, server_default=NEW_UUID, nullable=False),
        sa.Column("conversation_id", UUID, nullable=False),
        sa.Column("through_message_id", UUID, nullable=True),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("token_count", sa.Integer(), nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("created_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        sa.CheckConstraint("version > 0", name="version_positive"),
        sa.CheckConstraint(
            "token_count IS NULL OR token_count >= 0",
            name="token_count_nonnegative",
        ),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["through_message_id"], ["messages.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "conversation_id",
            "version",
            name="uq_conversation_summaries_version",
        ),
    )

    op.create_table(
        "memory_facts",
        sa.Column("id", UUID, server_default=NEW_UUID, nullable=False),
        sa.Column("user_id", UUID, nullable=False),
        sa.Column("farm_id", UUID, nullable=False),
        sa.Column("key", sa.String(128), nullable=False),
        sa.Column("value", JSONB, nullable=False),
        sa.Column("value_text", sa.Text(), nullable=True),
        sa.Column(
            "confirmation_status",
            sa.String(24),
            server_default=sa.text("'confirmed'"),
            nullable=False,
        ),
        sa.Column("source_message_id", UUID, nullable=True),
        sa.Column("last_confirmed_at", TIMESTAMP_TZ, nullable=True),
        sa.Column("created_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        sa.Column("updated_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        sa.CheckConstraint(
            "confirmation_status IN ('pending', 'confirmed', 'rejected', 'superseded')",
            name="confirmation_status",
        ),
        sa.ForeignKeyConstraint(["farm_id"], ["farms.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_message_id"], ["messages.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id",
            "farm_id",
            "key",
            name="uq_memory_facts_user_farm_key",
        ),
    )
    op.create_index(
        "ix_memory_facts_farm_confirmed",
        "memory_facts",
        ["farm_id", "confirmation_status"],
    )


def _create_rag_tables() -> None:
    op.create_table(
        "rag_documents",
        sa.Column("id", UUID, server_default=NEW_UUID, nullable=False),
        sa.Column("source_id", sa.String(160), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("organization", sa.String(160), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=False),
        sa.Column("publication_year", sa.SmallInteger(), nullable=True),
        sa.Column("language", sa.String(16), nullable=False),
        sa.Column("license_note", sa.Text(), nullable=True),
        sa.Column("content_sha256", sa.String(64), nullable=False),
        sa.Column("source_metadata", JSONB, server_default=EMPTY_OBJECT, nullable=False),
        sa.Column(
            "ingestion_status",
            sa.String(24),
            server_default=sa.text("'pending'"),
            nullable=False,
        ),
        sa.Column("created_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        sa.Column("updated_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        sa.CheckConstraint(
            "publication_year IS NULL OR publication_year BETWEEN 1800 AND 2100",
            name="publication_year",
        ),
        sa.CheckConstraint(
            "ingestion_status IN ('pending', 'processing', 'ready', 'failed')",
            name="ingestion_status",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("content_sha256", name="uq_rag_documents_content_sha256"),
        sa.UniqueConstraint("source_id", name="uq_rag_documents_source_id"),
    )
    op.create_index("ix_rag_documents_organization", "rag_documents", ["organization"])

    op.create_table(
        "rag_chunks",
        sa.Column("id", UUID, server_default=NEW_UUID, nullable=False),
        sa.Column("document_id", UUID, nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("token_count", sa.Integer(), nullable=True),
        sa.Column("page_number", sa.Integer(), nullable=True),
        sa.Column("section_title", sa.Text(), nullable=True),
        sa.Column("crop", sa.String(100), nullable=True),
        sa.Column("topic", sa.String(100), nullable=True),
        sa.Column("season", sa.String(100), nullable=True),
        sa.Column("soil_type", sa.String(100), nullable=True),
        sa.Column("language", sa.String(16), nullable=False),
        sa.Column("unit_system", sa.String(64), nullable=True),
        sa.Column("chunk_metadata", JSONB, server_default=EMPTY_OBJECT, nullable=False),
        sa.Column("content_sha256", sa.String(64), nullable=False),
        sa.Column("embedding", Vector(1536), nullable=True),
        sa.Column("created_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        sa.CheckConstraint("chunk_index >= 0", name="index_nonnegative"),
        sa.CheckConstraint("token_count IS NULL OR token_count > 0", name="token_count_positive"),
        sa.CheckConstraint("page_number IS NULL OR page_number > 0", name="page_number_positive"),
        sa.ForeignKeyConstraint(["document_id"], ["rag_documents.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("document_id", "chunk_index", name="uq_rag_chunks_document_index"),
    )
    op.create_index("ix_rag_chunks_document_id", "rag_chunks", ["document_id"])
    op.create_index("ix_rag_chunks_crop", "rag_chunks", ["crop"])
    op.create_index("ix_rag_chunks_topic", "rag_chunks", ["topic"])
    op.create_index("ix_rag_chunks_season", "rag_chunks", ["season"])
    op.create_index("ix_rag_chunks_soil_type", "rag_chunks", ["soil_type"])
    op.create_index("ix_rag_chunks_language", "rag_chunks", ["language"])


def _create_agent_trace_tables() -> None:
    op.create_table(
        "agent_runs",
        sa.Column("id", UUID, server_default=NEW_UUID, nullable=False),
        sa.Column("conversation_id", UUID, nullable=False),
        sa.Column(
            "status",
            sa.String(32),
            server_default=sa.text("'queued'"),
            nullable=False,
        ),
        sa.Column("provider", sa.String(64), nullable=True),
        sa.Column("model", sa.String(128), nullable=True),
        sa.Column("fallback_reason", sa.Text(), nullable=True),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        sa.Column("estimated_cost_usd", sa.Numeric(12, 6), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("request_id", sa.String(128), nullable=True),
        sa.Column("idempotency_key", sa.String(255), nullable=True),
        sa.Column("safe_input", JSONB, server_default=EMPTY_OBJECT, nullable=False),
        sa.Column("safe_output", JSONB, server_default=EMPTY_OBJECT, nullable=False),
        sa.Column("error_code", sa.String(100), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", TIMESTAMP_TZ, nullable=True),
        sa.Column("completed_at", TIMESTAMP_TZ, nullable=True),
        sa.Column("created_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'waiting_for_input', 'completed', "
            "'failed', 'cancelled')",
            name="status",
        ),
        sa.CheckConstraint(
            "input_tokens IS NULL OR input_tokens >= 0",
            name="input_tokens_nonnegative",
        ),
        sa.CheckConstraint(
            "output_tokens IS NULL OR output_tokens >= 0",
            name="output_tokens_nonnegative",
        ),
        sa.CheckConstraint(
            "estimated_cost_usd IS NULL OR estimated_cost_usd >= 0",
            name="cost_nonnegative",
        ),
        sa.CheckConstraint(
            "latency_ms IS NULL OR latency_ms >= 0",
            name="latency_nonnegative",
        ),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key", name="uq_agent_runs_idempotency_key"),
    )
    op.create_index(
        "ix_agent_runs_conversation_created",
        "agent_runs",
        ["conversation_id", "created_at"],
    )

    op.create_table(
        "agent_steps",
        sa.Column("id", UUID, server_default=NEW_UUID, nullable=False),
        sa.Column("agent_run_id", UUID, nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("step_type", sa.String(32), nullable=False),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("safe_input", JSONB, server_default=EMPTY_OBJECT, nullable=False),
        sa.Column("safe_output", JSONB, server_default=EMPTY_OBJECT, nullable=False),
        sa.Column("source_metadata", JSONB, server_default=EMPTY_OBJECT, nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("retry_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("error_class", sa.String(100), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", TIMESTAMP_TZ, nullable=True),
        sa.Column("completed_at", TIMESTAMP_TZ, nullable=True),
        sa.Column("created_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        sa.CheckConstraint("sequence >= 0", name="sequence_nonnegative"),
        sa.CheckConstraint(
            "step_type IN ('node', 'tool', 'retrieval', 'calculation', 'persistence')",
            name="type",
        ),
        sa.CheckConstraint(
            "status IN ('started', 'completed', 'failed', 'skipped', 'retrying')",
            name="status",
        ),
        sa.CheckConstraint(
            "duration_ms IS NULL OR duration_ms >= 0",
            name="duration_nonnegative",
        ),
        sa.CheckConstraint("retry_count >= 0", name="retry_count_nonnegative"),
        sa.ForeignKeyConstraint(["agent_run_id"], ["agent_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("agent_run_id", "sequence", name="uq_agent_steps_run_sequence"),
    )
    op.create_index(
        "ix_agent_steps_run_created",
        "agent_steps",
        ["agent_run_id", "created_at"],
    )

    op.create_table(
        "pending_confirmations",
        sa.Column("id", UUID, server_default=NEW_UUID, nullable=False),
        sa.Column("conversation_id", UUID, nullable=False),
        sa.Column("agent_run_id", UUID, nullable=True),
        sa.Column("confirmation_type", sa.String(64), nullable=False),
        sa.Column(
            "status",
            sa.String(24),
            server_default=sa.text("'pending'"),
            nullable=False,
        ),
        sa.Column("payload", JSONB, server_default=EMPTY_OBJECT, nullable=False),
        sa.Column("idempotency_key", sa.String(255), nullable=False),
        sa.Column("expires_at", TIMESTAMP_TZ, nullable=True),
        sa.Column("resolved_at", TIMESTAMP_TZ, nullable=True),
        sa.Column("created_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        sa.Column("updated_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        sa.CheckConstraint(
            "status IN ('pending', 'approved', 'rejected', 'expired', 'cancelled')",
            name="status",
        ),
        sa.ForeignKeyConstraint(["agent_run_id"], ["agent_runs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key", name="uq_pending_confirmations_idempotency_key"),
    )
    op.create_index(
        "ix_pending_confirmations_conversation_status",
        "pending_confirmations",
        ["conversation_id", "status"],
    )


def _create_domain_output_tables() -> None:
    op.create_table(
        "weather_snapshots",
        sa.Column("id", UUID, server_default=NEW_UUID, nullable=False),
        sa.Column("farm_id", UUID, nullable=False),
        sa.Column("conversation_id", UUID, nullable=False),
        sa.Column("provider", sa.String(64), nullable=False),
        sa.Column("latitude", sa.Numeric(9, 6), nullable=False),
        sa.Column("longitude", sa.Numeric(9, 6), nullable=False),
        sa.Column("timezone", sa.String(64), nullable=False),
        sa.Column("date_from", sa.Date(), nullable=False),
        sa.Column("date_to", sa.Date(), nullable=False),
        sa.Column("requested_variables", JSONB, nullable=False),
        sa.Column("units", JSONB, nullable=False),
        sa.Column("raw_response", JSONB, nullable=False),
        sa.Column("issued_at", TIMESTAMP_TZ, nullable=True),
        sa.Column("retrieved_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        sa.Column("attribution", sa.Text(), nullable=False),
        sa.Column("created_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        sa.CheckConstraint("latitude BETWEEN -90 AND 90", name="latitude_range"),
        sa.CheckConstraint("longitude BETWEEN -180 AND 180", name="longitude_range"),
        sa.CheckConstraint("date_to >= date_from", name="date_range"),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["farm_id"], ["farms.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_weather_snapshots_farm_created",
        "weather_snapshots",
        ["farm_id", "created_at"],
    )
    op.create_index(
        "ix_weather_snapshots_conversation_created",
        "weather_snapshots",
        ["conversation_id", "created_at"],
    )

    op.create_table(
        "crop_recommendations",
        sa.Column("id", UUID, server_default=NEW_UUID, nullable=False),
        sa.Column("conversation_id", UUID, nullable=False),
        sa.Column("farm_id", UUID, nullable=False),
        sa.Column("agent_run_id", UUID, nullable=False),
        sa.Column("weather_snapshot_id", UUID, nullable=False),
        sa.Column("rank", sa.SmallInteger(), nullable=False),
        sa.Column("crop_code", sa.String(100), nullable=False),
        sa.Column("crop_name", sa.String(160), nullable=False),
        sa.Column("total_score", sa.Numeric(8, 3), nullable=False),
        sa.Column("suitability", sa.String(64), nullable=False),
        sa.Column("water_need", sa.String(64), nullable=False),
        sa.Column("risk_level", sa.String(32), nullable=False),
        sa.Column("expected_yield_low_kg_per_acre", sa.Numeric(14, 3), nullable=False),
        sa.Column("expected_yield_high_kg_per_acre", sa.Numeric(14, 3), nullable=False),
        sa.Column("rough_cost_bdt", sa.Numeric(16, 2), nullable=False),
        sa.Column("rough_revenue_bdt", sa.Numeric(16, 2), nullable=False),
        sa.Column("rough_profit_bdt", sa.Numeric(16, 2), nullable=False),
        sa.Column("score_components", JSONB, nullable=False),
        sa.Column("reasons", JSONB, nullable=False),
        sa.Column("source_chunk_ids", JSONB, nullable=False),
        sa.Column("created_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        sa.CheckConstraint("rank >= 1", name="rank_positive"),
        sa.CheckConstraint("total_score BETWEEN 0 AND 100", name="score_range"),
        sa.CheckConstraint(
            "expected_yield_low_kg_per_acre >= 0 AND "
            "expected_yield_high_kg_per_acre >= expected_yield_low_kg_per_acre",
            name="yield_range",
        ),
        sa.CheckConstraint(
            "rough_cost_bdt >= 0 AND rough_revenue_bdt >= 0",
            name="money_nonnegative",
        ),
        sa.CheckConstraint("jsonb_typeof(source_chunk_ids) = 'array'", name="sources_array"),
        sa.ForeignKeyConstraint(["agent_run_id"], ["agent_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["farm_id"], ["farms.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["weather_snapshot_id"],
            ["weather_snapshots.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("agent_run_id", "crop_code", name="uq_crop_recommendations_run_crop"),
        sa.UniqueConstraint("agent_run_id", "rank", name="uq_crop_recommendations_run_rank"),
    )
    op.create_index(
        "ix_crop_recommendations_conversation_created",
        "crop_recommendations",
        ["conversation_id", "created_at"],
    )
    op.create_index(
        "ix_crop_recommendations_farm_created",
        "crop_recommendations",
        ["farm_id", "created_at"],
    )

    op.create_table(
        "season_plans",
        sa.Column("id", UUID, server_default=NEW_UUID, nullable=False),
        sa.Column("conversation_id", UUID, nullable=False),
        sa.Column("farm_id", UUID, nullable=False),
        sa.Column("recommendation_id", UUID, nullable=False),
        sa.Column("weather_snapshot_id", UUID, nullable=False),
        sa.Column("crop_code", sa.String(100), nullable=False),
        sa.Column("crop_name", sa.String(160), nullable=False),
        sa.Column(
            "status",
            sa.String(24),
            server_default=sa.text("'draft'"),
            nullable=False,
        ),
        sa.Column("sowing_window_start", sa.Date(), nullable=False),
        sa.Column("sowing_window_end", sa.Date(), nullable=False),
        sa.Column("chosen_sowing_date", sa.Date(), nullable=True),
        sa.Column("estimated_harvest_date", sa.Date(), nullable=True),
        sa.Column("plan_version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("source_chunk_ids", JSONB, nullable=False),
        sa.Column("created_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        sa.Column("updated_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        sa.CheckConstraint(
            "status IN ('draft', 'active', 'completed', 'cancelled')",
            name="status",
        ),
        sa.CheckConstraint("sowing_window_end >= sowing_window_start", name="sowing_window"),
        sa.CheckConstraint(
            "chosen_sowing_date IS NULL OR "
            "chosen_sowing_date BETWEEN sowing_window_start AND sowing_window_end",
            name="chosen_sowing_date",
        ),
        sa.CheckConstraint(
            "estimated_harvest_date IS NULL OR "
            "estimated_harvest_date >= "
            "COALESCE(chosen_sowing_date, sowing_window_start)",
            name="harvest_date",
        ),
        sa.CheckConstraint("plan_version > 0", name="version_positive"),
        sa.CheckConstraint("jsonb_typeof(source_chunk_ids) = 'array'", name="sources_array"),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["farm_id"], ["farms.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["recommendation_id"],
            ["crop_recommendations.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["weather_snapshot_id"],
            ["weather_snapshots.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_season_plans_farm_created",
        "season_plans",
        ["farm_id", "created_at"],
    )
    op.create_index(
        "ix_season_plans_conversation_created",
        "season_plans",
        ["conversation_id", "created_at"],
    )

    op.create_table(
        "season_activities",
        sa.Column("id", UUID, server_default=NEW_UUID, nullable=False),
        sa.Column("season_plan_id", UUID, nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("activity_type", sa.String(64), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("scheduled_start", sa.Date(), nullable=False),
        sa.Column("scheduled_end", sa.Date(), nullable=False),
        sa.Column("quantity", sa.Numeric(14, 4), nullable=True),
        sa.Column("unit", sa.String(64), nullable=True),
        sa.Column("dependencies", JSONB, server_default=EMPTY_ARRAY, nullable=False),
        sa.Column("weather_constraints", JSONB, server_default=EMPTY_OBJECT, nullable=False),
        sa.Column("source_chunk_ids", JSONB, nullable=False),
        sa.Column(
            "status",
            sa.String(24),
            server_default=sa.text("'planned'"),
            nullable=False,
        ),
        sa.Column("created_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        sa.Column("updated_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        sa.CheckConstraint("sequence >= 0", name="sequence_nonnegative"),
        sa.CheckConstraint("scheduled_end >= scheduled_start", name="date_range"),
        sa.CheckConstraint("quantity IS NULL OR quantity >= 0", name="quantity_nonnegative"),
        sa.CheckConstraint(
            "status IN ('planned', 'due', 'completed', 'skipped', 'cancelled')",
            name="status",
        ),
        sa.CheckConstraint("jsonb_typeof(source_chunk_ids) = 'array'", name="sources_array"),
        sa.ForeignKeyConstraint(["season_plan_id"], ["season_plans.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "season_plan_id",
            "sequence",
            name="uq_season_activities_plan_sequence",
        ),
    )
    op.create_index(
        "ix_season_activities_plan_start",
        "season_activities",
        ["season_plan_id", "scheduled_start"],
    )

    op.create_table(
        "financial_projections",
        sa.Column("id", UUID, server_default=NEW_UUID, nullable=False),
        sa.Column("season_plan_id", UUID, nullable=False),
        sa.Column("conversation_id", UUID, nullable=False),
        sa.Column("farm_id", UUID, nullable=False),
        sa.Column(
            "projection_version",
            sa.Integer(),
            server_default=sa.text("1"),
            nullable=False,
        ),
        sa.Column(
            "currency",
            sa.String(3),
            server_default=sa.text("'BDT'"),
            nullable=False,
        ),
        sa.Column("area_acres", sa.Numeric(14, 4), nullable=False),
        sa.Column("inputs", JSONB, nullable=False),
        sa.Column("line_items", JSONB, nullable=False),
        sa.Column("subtotals_by_category", JSONB, nullable=False),
        sa.Column("input_price_ids", JSONB, nullable=False),
        sa.Column("subtotal_bdt", sa.Numeric(16, 2), nullable=False),
        sa.Column("contingency_bdt", sa.Numeric(16, 2), nullable=False),
        sa.Column("total_cost_bdt", sa.Numeric(16, 2), nullable=False),
        sa.Column("production_kg_low", sa.Numeric(16, 3), nullable=False),
        sa.Column("production_kg_base", sa.Numeric(16, 3), nullable=False),
        sa.Column("production_kg_high", sa.Numeric(16, 3), nullable=False),
        sa.Column(
            "expected_selling_price_bdt_per_kg",
            sa.Numeric(14, 4),
            nullable=False,
        ),
        sa.Column("revenue_bdt_low", sa.Numeric(16, 2), nullable=False),
        sa.Column("revenue_bdt_base", sa.Numeric(16, 2), nullable=False),
        sa.Column("revenue_bdt_high", sa.Numeric(16, 2), nullable=False),
        sa.Column("net_profit_bdt_low", sa.Numeric(16, 2), nullable=False),
        sa.Column("net_profit_bdt_base", sa.Numeric(16, 2), nullable=False),
        sa.Column("net_profit_bdt_high", sa.Numeric(16, 2), nullable=False),
        sa.Column("roi_percent_low", sa.Numeric(12, 4), nullable=True),
        sa.Column("roi_percent_base", sa.Numeric(12, 4), nullable=True),
        sa.Column("roi_percent_high", sa.Numeric(12, 4), nullable=True),
        sa.Column("break_even_price_bdt_per_kg", sa.Numeric(14, 4), nullable=True),
        sa.Column("break_even_yield_kg", sa.Numeric(16, 3), nullable=True),
        sa.Column("formulas", JSONB, nullable=False),
        sa.Column("formula_version", sa.String(64), nullable=False),
        sa.Column("warnings", JSONB, server_default=EMPTY_ARRAY, nullable=False),
        sa.Column("created_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        sa.Column("updated_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        sa.CheckConstraint("projection_version > 0", name="version_positive"),
        sa.CheckConstraint("currency = 'BDT'", name="currency_bdt"),
        sa.CheckConstraint(
            "area_acres > 0 AND subtotal_bdt >= 0 AND contingency_bdt >= 0 "
            "AND total_cost_bdt >= 0 "
            "AND expected_selling_price_bdt_per_kg >= 0",
            name="core_nonnegative",
        ),
        sa.CheckConstraint(
            "production_kg_low >= 0 "
            "AND production_kg_base >= production_kg_low "
            "AND production_kg_high >= production_kg_base",
            name="production_range",
        ),
        sa.CheckConstraint(
            "revenue_bdt_low >= 0 "
            "AND revenue_bdt_base >= revenue_bdt_low "
            "AND revenue_bdt_high >= revenue_bdt_base",
            name="revenue_range",
        ),
        sa.CheckConstraint(
            "break_even_price_bdt_per_kg IS NULL OR break_even_price_bdt_per_kg >= 0",
            name="break_even_price",
        ),
        sa.CheckConstraint(
            "break_even_yield_kg IS NULL OR break_even_yield_kg >= 0",
            name="break_even_yield",
        ),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["farm_id"], ["farms.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["season_plan_id"], ["season_plans.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "season_plan_id",
            "projection_version",
            name="uq_financial_projections_plan_version",
        ),
    )
    op.create_index(
        "ix_financial_projections_farm_created",
        "financial_projections",
        ["farm_id", "created_at"],
    )
    op.create_index(
        "ix_financial_projections_conversation_created",
        "financial_projections",
        ["conversation_id", "created_at"],
    )


def _create_payment_table() -> None:
    # This is persistence for the future, confirmation-gated sandbox boundary.
    # No debit/provider behavior is implemented by this migration.
    op.create_table(
        "payment_transactions",
        sa.Column("id", UUID, server_default=NEW_UUID, nullable=False),
        sa.Column("pending_confirmation_id", UUID, nullable=False),
        sa.Column("conversation_id", UUID, nullable=False),
        sa.Column("user_id", UUID, nullable=False),
        sa.Column("farm_id", UUID, nullable=False),
        sa.Column("provider", sa.String(64), nullable=False),
        sa.Column(
            "status",
            sa.String(24),
            server_default=sa.text("'created'"),
            nullable=False,
        ),
        sa.Column("amount_bdt", sa.Numeric(16, 2), nullable=False),
        sa.Column(
            "currency",
            sa.String(3),
            server_default=sa.text("'BDT'"),
            nullable=False,
        ),
        sa.Column("idempotency_key", sa.String(255), nullable=False),
        sa.Column("provider_transaction_ref", sa.String(255), nullable=True),
        sa.Column("safe_request", JSONB, server_default=EMPTY_OBJECT, nullable=False),
        sa.Column("safe_response", JSONB, server_default=EMPTY_OBJECT, nullable=False),
        sa.Column("receipt", JSONB, server_default=EMPTY_OBJECT, nullable=False),
        sa.Column("initiated_at", TIMESTAMP_TZ, nullable=True),
        sa.Column("completed_at", TIMESTAMP_TZ, nullable=True),
        sa.Column("created_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        sa.Column("updated_at", TIMESTAMP_TZ, server_default=NOW, nullable=False),
        sa.CheckConstraint(
            "status IN ('created', 'pending', 'confirmed', 'succeeded', 'failed', 'cancelled')",
            name="status",
        ),
        sa.CheckConstraint("amount_bdt > 0", name="amount_positive"),
        sa.CheckConstraint("currency = 'BDT'", name="currency_bdt"),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["farm_id"], ["farms.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["pending_confirmation_id"],
            ["pending_confirmations.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key", name="uq_payment_transactions_idempotency_key"),
        sa.UniqueConstraint(
            "provider_transaction_ref",
            name="uq_payment_transactions_provider_reference",
        ),
    )
    op.create_index(
        "ix_payment_transactions_conversation_created",
        "payment_transactions",
        ["conversation_id", "created_at"],
    )


def downgrade() -> None:
    # Extensions are shared database capabilities and may be used by other
    # schemas. Downgrade removes only objects owned by this migration.
    op.drop_table("payment_transactions")
    op.drop_table("financial_projections")
    op.drop_table("season_activities")
    op.drop_table("season_plans")
    op.drop_table("crop_recommendations")
    op.drop_table("weather_snapshots")
    op.drop_table("pending_confirmations")
    op.drop_table("agent_steps")
    op.drop_table("agent_runs")
    op.drop_table("rag_chunks")
    op.drop_table("rag_documents")
    op.drop_table("memory_facts")
    op.drop_table("conversation_summaries")
    op.drop_table("messages")
    op.drop_table("conversations")
    op.drop_table("farm_profiles")
    op.drop_table("farms")
    op.drop_table("users")
