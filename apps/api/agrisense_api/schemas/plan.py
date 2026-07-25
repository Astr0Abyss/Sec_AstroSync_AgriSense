from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from agrisense_api.schemas.common import APIModel


class SavedPlanSummary(APIModel):
    plan_id: UUID
    conversation_id: UUID
    crop_id: str
    crop: str
    status: str
    planting_date: date | None
    harvest_date: date | None
    total_cost_bdt: Decimal
    net_profit_bdt: Decimal
    roi_percent: Decimal | None
    created_at: datetime


class SavedPlanList(APIModel):
    plans: list[SavedPlanSummary]


class SavedPlanActivity(APIModel):
    sequence: int
    activity_type: str
    title: str
    description: str
    scheduled_date: date | None
    timing_window: str
    quantity: Decimal | None
    unit: str | None
    weather_constraints: dict[str, object]
    source_ids: list[str]


class SavedPlanFinance(APIModel):
    area_acres: Decimal
    line_items: list[dict[str, object]]
    total_cost_bdt: Decimal
    expected_production_kg: Decimal
    selling_price_bdt_per_kg: Decimal
    revenue_bdt: Decimal
    net_profit_bdt: Decimal
    roi_percent: Decimal | None
    break_even_price_bdt_per_kg: Decimal | None
    break_even_yield_kg: Decimal | None
    assumptions: list[str]
    formula_version: str


class SavedPlanDetail(SavedPlanSummary):
    planting_window_start: str | None = None
    planting_window_end: str | None = None
    planning_basis: str | None = None
    source_ids: list[str]
    activities: list[SavedPlanActivity]
    finance: SavedPlanFinance
