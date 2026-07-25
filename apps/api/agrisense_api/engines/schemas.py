from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from pydantic import Field, field_validator

from agrisense_api.schemas.common import APIModel, DataOrigin


class AreaUnit(StrEnum):
    ACRE = "acre"
    HECTARE = "hectare"
    BIGHA = "bigha"
    DECIMAL = "decimal"


class WaterAvailability(StrEnum):
    RAINFED = "rainfed"
    LIMITED = "limited"
    MODERATE = "moderate"
    RELIABLE = "reliable"


class WeatherRiskCode(StrEnum):
    HEAVY_RAIN = "heavy_rain"
    MODERATE_RAIN = "moderate_rain"
    IRRIGATION_REDUCTION = "irrigation_reduction"
    FERTILIZER_AVOIDANCE = "fertilizer_avoidance"
    HIGH_WIND = "high_wind"
    HIGH_TEMPERATURE = "high_temperature"
    STALE_WEATHER_DATA = "stale_weather_data"


class WeatherObservation(APIModel):
    observed_at: datetime
    temperature_c: Decimal
    forecast_precipitation_mm: Decimal = Field(ge=0)
    max_daily_rain_mm: Decimal = Field(ge=0)
    max_wind_kph: Decimal = Field(ge=0)
    is_stale: bool = False
    provider: str = "Open-Meteo"
    attribution: str = "Weather data by Open-Meteo.com"
    data_origin: DataOrigin = DataOrigin.ESTIMATED


class WeatherRiskRequest(APIModel):
    weather: WeatherObservation


class WeatherRisk(APIModel):
    code: WeatherRiskCode
    severity: str
    observed_value: Decimal | None = None
    unit: str | None = None
    message: str


class WeatherRiskResponse(APIModel):
    risks: list[WeatherRisk]
    codes: list[WeatherRiskCode]
    assumptions: list[str]


class FinanceRequest(APIModel):
    crop_id: str = Field(min_length=1, max_length=100)
    farm_size: Decimal = Field(gt=0)
    farm_size_unit: AreaUnit
    budget_bdt: Decimal | None = Field(default=None, ge=0)
    cost_overrides_bdt_per_acre: dict[str, Decimal] = Field(default_factory=dict)
    expected_yield_kg_per_acre: Decimal | None = Field(default=None, gt=0)
    selling_price_bdt_per_kg: Decimal | None = Field(default=None, gt=0)

    @field_validator("cost_overrides_bdt_per_acre")
    @classmethod
    def validate_cost_overrides(cls, value: dict[str, Decimal]) -> dict[str, Decimal]:
        if len(value) > 8:
            raise ValueError("at most eight cost overrides are supported")
        if any(amount < 0 for amount in value.values()):
            raise ValueError("cost overrides cannot be negative")
        return value


class BudgetStatus(StrEnum):
    WITHIN_BUDGET = "WITHIN_BUDGET"
    OVER_BUDGET = "OVER_BUDGET"


class FinancialLineItem(APIModel):
    record_id: str
    category: str
    item_name: str
    amount_bdt_per_acre: Decimal
    amount_bdt: Decimal
    included_in_total: bool
    source_ids: list[str]


class FinancialProjectionResult(APIModel):
    crop_id: str
    crop: str
    normalized_area_acres: Decimal
    line_items: list[FinancialLineItem]
    subtotal_bdt: Decimal
    total_cost_bdt: Decimal
    expected_yield_kg_per_acre: Decimal
    expected_production_kg: Decimal
    selling_price_bdt_per_kg: Decimal
    revenue_bdt: Decimal
    net_profit_bdt: Decimal
    roi_percent: Decimal
    break_even_price_bdt_per_kg: Decimal
    break_even_yield_total_kg: Decimal
    break_even_yield_kg_per_acre: Decimal
    cost_per_acre_bdt: Decimal
    farmer_budget_bdt: Decimal | None = None
    budget_status: BudgetStatus | None = None
    budget_gap_bdt: Decimal | None = None
    affordable_area_acres: Decimal | None = None
    source_ids: list[str]
    assumptions: list[str]
    data_origin: DataOrigin = DataOrigin.ESTIMATED
    formula_version: str = "deterministic-finance-v1"


class CropRankingRequest(APIModel):
    location: str = Field(min_length=1, max_length=500)
    season: str = Field(min_length=1, max_length=100)
    soil_type: str = Field(min_length=1, max_length=100)
    water_availability: WaterAvailability
    budget_bdt: Decimal = Field(ge=0)
    farm_size: Decimal = Field(gt=0)
    farm_size_unit: AreaUnit
    weather: WeatherObservation
    top_k: int = Field(default=3, ge=3, le=7)

    @field_validator("location", "season", "soil_type")
    @classmethod
    def strip_nonempty_text(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("value must not be blank")
        return stripped


class CropScoreBreakdown(APIModel):
    season: Decimal
    soil: Decimal
    water: Decimal
    location: Decimal
    budget: Decimal
    weather: Decimal
    profitability: Decimal


class RankedCrop(APIModel):
    rank: int = Field(ge=1)
    crop_id: str
    crop: str
    suitability_score: Decimal = Field(ge=0, le=100)
    score_breakdown: CropScoreBreakdown
    water_need_mm: Decimal
    risk_level: str
    weather_risk_codes: list[WeatherRiskCode]
    estimated_cost_bdt: Decimal
    estimated_profit_bdt: Decimal
    expected_yield_kg: Decimal
    cost_per_acre_bdt: Decimal
    budget_status: BudgetStatus
    budget_gap_bdt: Decimal
    affordable_area_acres: Decimal
    assumptions: list[str]
    source_ids: list[str]
    data_origin: DataOrigin = DataOrigin.ESTIMATED


class CropRankingResponse(APIModel):
    evaluated_crop_count: int
    ranked_crops: list[RankedCrop]
    blocked_crops: dict[str, str]
    deterministic_policy_version: str = "crop-ranking-v1"


class CalendarRequest(APIModel):
    crop_id: str = Field(min_length=1, max_length=100)
    season: str = Field(min_length=1, max_length=100)
    planting_date: date | None = None
    location: str = Field(min_length=1, max_length=500)
    farm_size: Decimal = Field(gt=0)
    farm_size_unit: AreaUnit
    weather: WeatherObservation


class CalendarActivityType(StrEnum):
    PREPARATION = "preparation"
    PLANTING = "planting"
    FERTILIZER = "fertilizer"
    IRRIGATION = "irrigation"
    HARVEST = "harvest"


class CalendarActivity(APIModel):
    sequence: int = Field(ge=1)
    activity_type: CalendarActivityType
    title: str
    scheduled_date: date | None = None
    timing_window: str
    quantity: Decimal | None = None
    unit: str | None = None
    source_ids: list[str]
    weather_affected: bool
    weather_risk_codes: list[WeatherRiskCode]
    assumptions: list[str]


class CalendarResult(APIModel):
    crop_id: str
    crop: str
    season: str
    planting_date: date | None = None
    harvest_date: date | None = None
    planting_window_start: str
    planting_window_end: str
    planning_basis: str
    normalized_area_acres: Decimal
    activities: list[CalendarActivity]
    source_ids: list[str]
    assumptions: list[str]
    data_origin: DataOrigin = DataOrigin.ESTIMATED
    deterministic_policy_version: str = "season-calendar-v1"
