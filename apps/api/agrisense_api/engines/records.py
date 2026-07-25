from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal


@dataclass(frozen=True)
class RequirementRecord:
    parameter: str
    season: str | None
    value: Decimal | None
    value_min: Decimal | None
    value_max: Decimal | None
    unit: str | None
    source_ids: tuple[str, ...]


@dataclass(frozen=True)
class SoilRequirementRecord:
    soil_texture_class: str
    preferred_soil_types: str
    acceptable_soil_types: str | None
    avoid_soil_conditions: str | None
    drainage_requirement: str
    land_type: str | None
    ph_min: Decimal | None
    ph_max: Decimal | None
    unit: str | None
    source_ids: tuple[str, ...]


@dataclass(frozen=True)
class CostRecord:
    record_id: str
    category: str
    item_name: str
    value: Decimal | None
    unit: str | None
    source_ids: tuple[str, ...]


@dataclass(frozen=True)
class YieldRecord:
    value: Decimal | None
    unit: str | None
    source_ids: tuple[str, ...]


@dataclass(frozen=True)
class PriceRecord:
    value: Decimal | None
    unit: str | None
    source_ids: tuple[str, ...]


@dataclass(frozen=True)
class FinancialBaselineRecord:
    total_cost_bdt_per_acre: Decimal | None
    source_ids: tuple[str, ...]


@dataclass(frozen=True)
class CalendarTemplateRecord:
    record_id: str
    season: str | None
    activity_type: str
    activity: str
    start_month_day: str | None
    end_month_day: str | None
    value: Decimal | None
    value_max: Decimal | None
    unit: str | None
    source_ids: tuple[str, ...]


@dataclass(frozen=True)
class FertilizerRecord:
    record_id: str
    fertilizer_name: str
    growth_stage: str | None
    value: Decimal | None
    unit: str | None
    application_method: str | None
    source_ids: tuple[str, ...]


@dataclass(frozen=True)
class IrrigationRecord:
    record_id: str
    growth_stage: str | None
    event_number: int | None
    value: Decimal | None
    value_max: Decimal | None
    unit: str | None
    source_ids: tuple[str, ...]


@dataclass(frozen=True)
class CropBundle:
    crop_id: str
    crop: str
    primary_season: str
    risk_level: str | None
    growth_duration_days: Decimal | None
    growth_duration_days_max: Decimal | None
    master_unit: str | None
    master_source_ids: tuple[str, ...]
    requirements: tuple[RequirementRecord, ...] = field(default_factory=tuple)
    soil_requirements: tuple[SoilRequirementRecord, ...] = field(default_factory=tuple)
    costs: tuple[CostRecord, ...] = field(default_factory=tuple)
    expected_yield: YieldRecord | None = None
    price: PriceRecord | None = None
    financial_baseline: FinancialBaselineRecord | None = None
    calendar: tuple[CalendarTemplateRecord, ...] = field(default_factory=tuple)
    fertilizer: tuple[FertilizerRecord, ...] = field(default_factory=tuple)
    irrigation: tuple[IrrigationRecord, ...] = field(default_factory=tuple)
