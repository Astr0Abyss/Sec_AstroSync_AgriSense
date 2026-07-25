"""Relational source-of-truth models for validated crop data.

RAG chunks are intentionally separate from these tables. Numeric calculations
must read these structured records rather than extracting values from prose.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from agrisense_api.db.base import Base

TIMESTAMP_TZ = sa.DateTime(timezone=True)
NOW = sa.text("now()")
EMPTY_ARRAY = sa.text("'[]'::jsonb")


class ProvenanceMixin:
    source_expression: Mapped[str] = mapped_column(sa.Text, nullable=False)
    source_ids: Mapped[list[str]] = mapped_column(JSONB, nullable=False, server_default=EMPTY_ARRAY)
    source_location: Mapped[str | None] = mapped_column(sa.Text)
    source_year: Mapped[int | None] = mapped_column(sa.SmallInteger)
    data_status: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    validation_status: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    notes: Mapped[str | None] = mapped_column(sa.Text)
    content_sha256: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP_TZ, nullable=False, server_default=NOW)
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP_TZ, nullable=False, server_default=NOW, onupdate=sa.func.now()
    )


class CropSource(Base):
    __tablename__ = "crop_sources"

    source_id: Mapped[str] = mapped_column(sa.String(160), primary_key=True)
    title: Mapped[str] = mapped_column(sa.Text, nullable=False)
    organization: Mapped[str] = mapped_column(sa.String(200), nullable=False)
    source_type: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    source_quality: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    language: Mapped[str] = mapped_column(sa.String(16), nullable=False)
    publication_year: Mapped[int | None] = mapped_column(sa.SmallInteger)
    source_url: Mapped[str | None] = mapped_column(sa.Text)
    local_filename: Mapped[str | None] = mapped_column(sa.Text)
    accessed_date: Mapped[date | None] = mapped_column(sa.Date)
    license_or_terms: Mapped[str | None] = mapped_column(sa.Text)
    redistribution_status: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    pages_or_sheets_used: Mapped[str | None] = mapped_column(sa.Text)
    relevant_crops: Mapped[str | None] = mapped_column(sa.Text)
    relevant_topics: Mapped[str | None] = mapped_column(sa.Text)
    checksum_sha256: Mapped[str | None] = mapped_column(sa.String(64))
    review_status: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    data_status: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    notes: Mapped[str | None] = mapped_column(sa.Text)
    content_sha256: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP_TZ, nullable=False, server_default=NOW)
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP_TZ, nullable=False, server_default=NOW, onupdate=sa.func.now()
    )


class CropMaster(ProvenanceMixin, Base):
    __tablename__ = "crop_master"

    crop_id: Mapped[str] = mapped_column(sa.String(100), primary_key=True)
    crop: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    crop_name_bn: Mapped[str | None] = mapped_column(sa.String(160))
    scientific_name: Mapped[str | None] = mapped_column(sa.String(200))
    crop_category: Mapped[str] = mapped_column(sa.String(100), nullable=False)
    is_active: Mapped[bool] = mapped_column(sa.Boolean, nullable=False)
    primary_season: Mapped[str] = mapped_column(sa.String(100), nullable=False)
    value: Mapped[Decimal | None] = mapped_column(sa.Numeric(18, 6))
    value_max: Mapped[Decimal | None] = mapped_column(sa.Numeric(18, 6))
    unit: Mapped[str | None] = mapped_column(sa.String(80))
    metric: Mapped[str | None] = mapped_column(sa.String(100))
    risk_level: Mapped[str | None] = mapped_column(sa.String(64))


class CropRequirement(ProvenanceMixin, Base):
    __tablename__ = "crop_requirements"

    requirement_id: Mapped[str] = mapped_column(sa.String(160), primary_key=True)
    crop_id: Mapped[str] = mapped_column(
        sa.String(100),
        sa.ForeignKey("crop_master.crop_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    crop: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    season: Mapped[str | None] = mapped_column(sa.String(100))
    requirement_type: Mapped[str] = mapped_column(sa.String(100), nullable=False)
    growth_stage: Mapped[str | None] = mapped_column(sa.String(120))
    parameter: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    value: Mapped[Decimal | None] = mapped_column(sa.Numeric(18, 6))
    value_min: Mapped[Decimal | None] = mapped_column(sa.Numeric(18, 6))
    value_max: Mapped[Decimal | None] = mapped_column(sa.Numeric(18, 6))
    unit: Mapped[str | None] = mapped_column(sa.String(80))


class CropSoilRequirement(ProvenanceMixin, Base):
    """Source-traceable soil suitability used by deterministic ranking."""

    __tablename__ = "crop_soil_requirements"

    soil_requirement_id: Mapped[str] = mapped_column(sa.String(160), primary_key=True)
    crop_id: Mapped[str] = mapped_column(
        sa.String(100),
        sa.ForeignKey("crop_master.crop_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    crop: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    season: Mapped[str | None] = mapped_column(sa.String(100))
    soil_texture_class: Mapped[str] = mapped_column(sa.String(100), nullable=False)
    preferred_soil_types: Mapped[str] = mapped_column(sa.Text, nullable=False)
    acceptable_soil_types: Mapped[str | None] = mapped_column(sa.Text)
    avoid_soil_conditions: Mapped[str | None] = mapped_column(sa.Text)
    drainage_requirement: Mapped[str] = mapped_column(sa.Text, nullable=False)
    land_type: Mapped[str | None] = mapped_column(sa.String(160))
    ph_min: Mapped[Decimal | None] = mapped_column(sa.Numeric(18, 6))
    ph_max: Mapped[Decimal | None] = mapped_column(sa.Numeric(18, 6))
    unit: Mapped[str | None] = mapped_column(sa.String(80))


class CropCalendarEntry(ProvenanceMixin, Base):
    __tablename__ = "crop_calendar"

    calendar_id: Mapped[str] = mapped_column(sa.String(160), primary_key=True)
    crop_id: Mapped[str] = mapped_column(
        sa.String(100),
        sa.ForeignKey("crop_master.crop_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    crop: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    season: Mapped[str | None] = mapped_column(sa.String(100))
    activity_type: Mapped[str] = mapped_column(sa.String(100), nullable=False)
    activity: Mapped[str] = mapped_column(sa.Text, nullable=False)
    start_month_day: Mapped[str | None] = mapped_column(sa.String(5))
    end_month_day: Mapped[str | None] = mapped_column(sa.String(5))
    value: Mapped[Decimal | None] = mapped_column(sa.Numeric(18, 6))
    value_max: Mapped[Decimal | None] = mapped_column(sa.Numeric(18, 6))
    unit: Mapped[str | None] = mapped_column(sa.String(80))


class FertilizerScheduleEntry(ProvenanceMixin, Base):
    __tablename__ = "fertilizer_schedule"

    fertilizer_id: Mapped[str] = mapped_column(sa.String(160), primary_key=True)
    crop_id: Mapped[str] = mapped_column(
        sa.String(100),
        sa.ForeignKey("crop_master.crop_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    crop: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    season: Mapped[str | None] = mapped_column(sa.String(100))
    growth_stage: Mapped[str | None] = mapped_column(sa.String(120))
    fertilizer_name: Mapped[str] = mapped_column(sa.String(160), nullable=False)
    value: Mapped[Decimal | None] = mapped_column(sa.Numeric(18, 6))
    value_min: Mapped[Decimal | None] = mapped_column(sa.Numeric(18, 6))
    value_max: Mapped[Decimal | None] = mapped_column(sa.Numeric(18, 6))
    unit: Mapped[str | None] = mapped_column(sa.String(80))
    original_value_min: Mapped[Decimal | None] = mapped_column(sa.Numeric(18, 6))
    original_value_max: Mapped[Decimal | None] = mapped_column(sa.Numeric(18, 6))
    original_unit: Mapped[str | None] = mapped_column(sa.String(80))
    application_method: Mapped[str | None] = mapped_column(sa.Text)


class IrrigationScheduleEntry(ProvenanceMixin, Base):
    __tablename__ = "irrigation_schedule"

    irrigation_id: Mapped[str] = mapped_column(sa.String(160), primary_key=True)
    crop_id: Mapped[str] = mapped_column(
        sa.String(100),
        sa.ForeignKey("crop_master.crop_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    crop: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    season: Mapped[str | None] = mapped_column(sa.String(100))
    growth_stage: Mapped[str | None] = mapped_column(sa.String(120))
    irrigation_event_no: Mapped[int | None] = mapped_column(sa.Integer)
    value: Mapped[Decimal | None] = mapped_column(sa.Numeric(18, 6))
    value_max: Mapped[Decimal | None] = mapped_column(sa.Numeric(18, 6))
    unit: Mapped[str | None] = mapped_column(sa.String(80))
    water_depth_mm: Mapped[Decimal | None] = mapped_column(sa.Numeric(18, 6))
    method: Mapped[str | None] = mapped_column(sa.Text)


class CropCost(ProvenanceMixin, Base):
    __tablename__ = "crop_costs"

    cost_id: Mapped[str] = mapped_column(sa.String(160), primary_key=True)
    crop_id: Mapped[str] = mapped_column(
        sa.String(100),
        sa.ForeignKey("crop_master.crop_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    crop: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    season: Mapped[str | None] = mapped_column(sa.String(100))
    cost_category: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    item_name: Mapped[str] = mapped_column(sa.Text, nullable=False)
    quantity_per_acre: Mapped[Decimal | None] = mapped_column(sa.Numeric(18, 6))
    quantity_unit: Mapped[str | None] = mapped_column(sa.String(80))
    unit_cost_bdt: Mapped[Decimal | None] = mapped_column(sa.Numeric(18, 6))
    value: Mapped[Decimal | None] = mapped_column(sa.Numeric(18, 6))
    unit: Mapped[str | None] = mapped_column(sa.String(80))
    price_date: Mapped[date | None] = mapped_column(sa.Date)
    location_scope: Mapped[str | None] = mapped_column(sa.Text)
    calculation_rule: Mapped[str | None] = mapped_column(sa.Text)


class ExpectedYield(ProvenanceMixin, Base):
    __tablename__ = "expected_yields"

    yield_id: Mapped[str] = mapped_column(sa.String(160), primary_key=True)
    crop_id: Mapped[str] = mapped_column(
        sa.String(100),
        sa.ForeignKey("crop_master.crop_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    crop: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    season: Mapped[str | None] = mapped_column(sa.String(100))
    value: Mapped[Decimal | None] = mapped_column(sa.Numeric(18, 6))
    value_min: Mapped[Decimal | None] = mapped_column(sa.Numeric(18, 6))
    value_max: Mapped[Decimal | None] = mapped_column(sa.Numeric(18, 6))
    unit: Mapped[str | None] = mapped_column(sa.String(80))


class MarketPriceAssumption(ProvenanceMixin, Base):
    __tablename__ = "market_price_assumptions"

    price_id: Mapped[str] = mapped_column(sa.String(160), primary_key=True)
    crop_id: Mapped[str] = mapped_column(
        sa.String(100),
        sa.ForeignKey("crop_master.crop_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    crop: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    commodity: Mapped[str] = mapped_column(sa.String(160), nullable=False)
    value: Mapped[Decimal | None] = mapped_column(sa.Numeric(18, 6))
    value_min: Mapped[Decimal | None] = mapped_column(sa.Numeric(18, 6))
    value_max: Mapped[Decimal | None] = mapped_column(sa.Numeric(18, 6))
    unit: Mapped[str | None] = mapped_column(sa.String(80))
    price_date: Mapped[date | None] = mapped_column(sa.Date)
    market_or_location: Mapped[str | None] = mapped_column(sa.Text)
    price_basis: Mapped[str | None] = mapped_column(sa.Text)


class CropFinancialBaseline(ProvenanceMixin, Base):
    __tablename__ = "crop_financial_baselines"

    projection_id: Mapped[str] = mapped_column(sa.String(160), primary_key=True)
    crop_id: Mapped[str] = mapped_column(
        sa.String(100),
        sa.ForeignKey("crop_master.crop_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    crop: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    season: Mapped[str | None] = mapped_column(sa.String(100))
    expected_yield_kg_per_acre: Mapped[Decimal | None] = mapped_column(sa.Numeric(18, 6))
    market_price_bdt_per_kg: Mapped[Decimal | None] = mapped_column(sa.Numeric(18, 6))
    total_cost_bdt_per_acre: Mapped[Decimal | None] = mapped_column(sa.Numeric(18, 6))
    revenue_bdt_per_acre: Mapped[Decimal | None] = mapped_column(sa.Numeric(18, 6))
    net_profit_bdt_per_acre: Mapped[Decimal | None] = mapped_column(sa.Numeric(18, 6))
    roi_percent: Mapped[Decimal | None] = mapped_column(sa.Numeric(18, 6))
    break_even_price_bdt_per_kg: Mapped[Decimal | None] = mapped_column(sa.Numeric(18, 6))
    break_even_yield_kg_per_acre: Mapped[Decimal | None] = mapped_column(sa.Numeric(18, 6))
    unit: Mapped[str | None] = mapped_column(sa.String(80))


class CropValidationIssue(Base):
    __tablename__ = "crop_validation_issues"

    issue_id: Mapped[str] = mapped_column(sa.String(160), primary_key=True)
    crop: Mapped[str | None] = mapped_column(sa.String(120))
    crop_id: Mapped[str | None] = mapped_column(
        sa.String(100), sa.ForeignKey("crop_master.crop_id", ondelete="CASCADE"), index=True
    )
    file_name: Mapped[str] = mapped_column(sa.Text, nullable=False)
    row_or_record_id: Mapped[str | None] = mapped_column(sa.String(200))
    field_name: Mapped[str | None] = mapped_column(sa.String(160))
    issue_type: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    severity: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    description: Mapped[str] = mapped_column(sa.Text, nullable=False)
    suggested_action: Mapped[str | None] = mapped_column(sa.Text)
    source_expression: Mapped[str | None] = mapped_column(sa.Text)
    source_ids: Mapped[list[str]] = mapped_column(JSONB, nullable=False, server_default=EMPTY_ARRAY)
    assigned_to: Mapped[str | None] = mapped_column(sa.String(160))
    resolution_status: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    value: Mapped[str | None] = mapped_column(sa.Text)
    unit: Mapped[str | None] = mapped_column(sa.String(80))
    source_location: Mapped[str | None] = mapped_column(sa.Text)
    source_year: Mapped[int | None] = mapped_column(sa.SmallInteger)
    data_status: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    validation_status: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    notes: Mapped[str | None] = mapped_column(sa.Text)
    content_sha256: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP_TZ, nullable=False, server_default=NOW)
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP_TZ, nullable=False, server_default=NOW, onupdate=sa.func.now()
    )


StructuredCropModel = (
    CropSource
    | CropMaster
    | CropRequirement
    | CropSoilRequirement
    | CropCalendarEntry
    | FertilizerScheduleEntry
    | IrrigationScheduleEntry
    | CropCost
    | ExpectedYield
    | MarketPriceAssumption
    | CropFinancialBaseline
    | CropValidationIssue
)


def model_column_names(model: type[Base]) -> set[str]:
    """Return mapped table column names for safe generic ingestion."""

    return {column.name for column in sa.inspect(model).columns}
