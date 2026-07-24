from __future__ import annotations

from decimal import Decimal

from agrisense_api.engines.records import (
    CalendarTemplateRecord,
    CostRecord,
    CropBundle,
    FertilizerRecord,
    FinancialBaselineRecord,
    IrrigationRecord,
    PriceRecord,
    RequirementRecord,
    YieldRecord,
)


def crop_bundle(
    crop_id: str,
    *,
    crop: str | None = None,
    season: str = "Rabi",
    risk_level: str = "medium",
    cost_per_acre: str = "1000",
    yield_per_acre: str = "100",
    price_per_kg: str = "20",
    water_need_mm: str = "500",
    temperature_min: str = "15",
    temperature_max: str = "30",
) -> CropBundle:
    source = (f"src-{crop_id}",)
    return CropBundle(
        crop_id=crop_id,
        crop=crop or crop_id.title(),
        primary_season=season,
        risk_level=risk_level,
        growth_duration_days=Decimal("100"),
        growth_duration_days_max=Decimal("120"),
        master_unit="days",
        master_source_ids=source,
        requirements=(
            RequirementRecord(
                parameter="total_seasonal_water",
                season=season,
                value=Decimal(water_need_mm),
                value_min=Decimal(water_need_mm),
                value_max=Decimal(water_need_mm),
                unit="mm",
                source_ids=source,
            ),
            RequirementRecord(
                parameter="air_temperature",
                season=season,
                value=Decimal("22"),
                value_min=Decimal(temperature_min),
                value_max=Decimal(temperature_max),
                unit="Celsius",
                source_ids=source,
            ),
        ),
        costs=(
            CostRecord(
                record_id=f"total-{crop_id}",
                category="current_total_production_cost",
                item_name="Complete production cost",
                value=Decimal(cost_per_acre),
                unit="BDT_per_acre",
                source_ids=source,
            ),
            CostRecord(
                record_id=f"fertilizer-{crop_id}",
                category="fertilizer",
                item_name="Urea reference component",
                value=Decimal("100"),
                unit="BDT_per_acre",
                source_ids=source,
            ),
        ),
        expected_yield=YieldRecord(
            value=Decimal(yield_per_acre),
            unit="kg_per_acre",
            source_ids=source,
        ),
        price=PriceRecord(
            value=Decimal(price_per_kg),
            unit="BDT_per_kg",
            source_ids=source,
        ),
        financial_baseline=FinancialBaselineRecord(
            total_cost_bdt_per_acre=Decimal(cost_per_acre),
            source_ids=source,
        ),
        calendar=(
            CalendarTemplateRecord(
                record_id=f"plant-{crop_id}",
                season=season,
                activity_type="sowing",
                activity=f"Sow {crop or crop_id}",
                start_month_day="11-01",
                end_month_day="12-15",
                value=Decimal("0"),
                value_max=Decimal("0"),
                unit="days_after_sowing",
                source_ids=source,
            ),
            CalendarTemplateRecord(
                record_id=f"harvest-{crop_id}",
                season=season,
                activity_type="harvest",
                activity=f"Harvest {crop or crop_id}",
                start_month_day=None,
                end_month_day=None,
                value=Decimal("100"),
                value_max=Decimal("120"),
                unit="days_after_sowing",
                source_ids=source,
            ),
        ),
        fertilizer=(
            FertilizerRecord(
                record_id=f"fert-{crop_id}",
                fertilizer_name="Urea",
                growth_stage="season_total",
                value=Decimal("50"),
                unit="kg_per_acre",
                application_method="Basal plus split top-dressing",
                source_ids=source,
            ),
        ),
        irrigation=(
            IrrigationRecord(
                record_id=f"irr-{crop_id}",
                growth_stage="vegetative",
                event_number=1,
                value=Decimal("20"),
                value_max=Decimal("24"),
                unit="days_after_sowing",
                source_ids=source,
            ),
        ),
    )
