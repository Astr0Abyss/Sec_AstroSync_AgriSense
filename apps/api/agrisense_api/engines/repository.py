from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agrisense_api.db.models.crop_data import (
    CropCalendarEntry,
    CropCost,
    CropFinancialBaseline,
    CropMaster,
    CropRequirement,
    ExpectedYield,
    FertilizerScheduleEntry,
    IrrigationScheduleEntry,
    MarketPriceAssumption,
)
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


def _source_ids(values: Iterable[str]) -> tuple[str, ...]:
    return tuple(sorted({value for value in values if value}))


def _group_by_crop[T](rows: Iterable[T]) -> dict[str, list[T]]:
    grouped: dict[str, list[T]] = defaultdict(list)
    for row in rows:
        crop_id = getattr(row, "crop_id", None)
        if isinstance(crop_id, str):
            grouped[crop_id].append(row)
    return grouped


class SqlAlchemyCropDataRepository:
    """Read-only adapter over the Phase 3 relational crop source of truth."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_active_crops(self) -> list[CropBundle]:
        masters = list(
            (
                await self._session.scalars(
                    select(CropMaster)
                    .where(CropMaster.is_active.is_(True))
                    .order_by(CropMaster.crop_id)
                )
            ).all()
        )
        return await self._load_bundles(masters)

    async def get_crop(self, crop_id: str) -> CropBundle | None:
        master = await self._session.scalar(
            select(CropMaster).where(
                CropMaster.crop_id == crop_id,
                CropMaster.is_active.is_(True),
            )
        )
        if master is None:
            return None
        bundles = await self._load_bundles([master])
        return bundles[0]

    async def _load_bundles(self, masters: list[CropMaster]) -> list[CropBundle]:
        crop_ids = [master.crop_id for master in masters]
        if not crop_ids:
            return []

        requirements = _group_by_crop(
            (
                await self._session.scalars(
                    select(CropRequirement).where(CropRequirement.crop_id.in_(crop_ids))
                )
            ).all()
        )
        costs = _group_by_crop(
            (
                await self._session.scalars(select(CropCost).where(CropCost.crop_id.in_(crop_ids)))
            ).all()
        )
        yields = _group_by_crop(
            (
                await self._session.scalars(
                    select(ExpectedYield).where(ExpectedYield.crop_id.in_(crop_ids))
                )
            ).all()
        )
        prices = _group_by_crop(
            (
                await self._session.scalars(
                    select(MarketPriceAssumption).where(MarketPriceAssumption.crop_id.in_(crop_ids))
                )
            ).all()
        )
        baselines = _group_by_crop(
            (
                await self._session.scalars(
                    select(CropFinancialBaseline).where(CropFinancialBaseline.crop_id.in_(crop_ids))
                )
            ).all()
        )
        calendars = _group_by_crop(
            (
                await self._session.scalars(
                    select(CropCalendarEntry).where(CropCalendarEntry.crop_id.in_(crop_ids))
                )
            ).all()
        )
        fertilizers = _group_by_crop(
            (
                await self._session.scalars(
                    select(FertilizerScheduleEntry).where(
                        FertilizerScheduleEntry.crop_id.in_(crop_ids)
                    )
                )
            ).all()
        )
        irrigations = _group_by_crop(
            (
                await self._session.scalars(
                    select(IrrigationScheduleEntry).where(
                        IrrigationScheduleEntry.crop_id.in_(crop_ids)
                    )
                )
            ).all()
        )

        bundles: list[CropBundle] = []
        for master in masters:
            crop_id = master.crop_id
            yield_row = _single_or_none(yields.get(crop_id, []))
            price_row = _single_or_none(prices.get(crop_id, []))
            baseline_row = _single_or_none(baselines.get(crop_id, []))
            bundles.append(
                CropBundle(
                    crop_id=crop_id,
                    crop=master.crop,
                    primary_season=master.primary_season,
                    risk_level=master.risk_level,
                    growth_duration_days=master.value,
                    growth_duration_days_max=master.value_max,
                    master_unit=master.unit,
                    master_source_ids=_source_ids(master.source_ids),
                    requirements=tuple(
                        RequirementRecord(
                            parameter=row.parameter,
                            season=row.season,
                            value=row.value,
                            value_min=row.value_min,
                            value_max=row.value_max,
                            unit=row.unit,
                            source_ids=_source_ids(row.source_ids),
                        )
                        for row in sorted(
                            requirements.get(crop_id, []),
                            key=lambda item: item.requirement_id,
                        )
                    ),
                    costs=tuple(
                        CostRecord(
                            record_id=row.cost_id,
                            category=row.cost_category,
                            item_name=row.item_name,
                            value=row.value,
                            unit=row.unit,
                            source_ids=_source_ids(row.source_ids),
                        )
                        for row in sorted(costs.get(crop_id, []), key=lambda item: item.cost_id)
                    ),
                    expected_yield=(
                        YieldRecord(
                            value=yield_row.value,
                            unit=yield_row.unit,
                            source_ids=_source_ids(yield_row.source_ids),
                        )
                        if yield_row is not None
                        else None
                    ),
                    price=(
                        PriceRecord(
                            value=price_row.value,
                            unit=price_row.unit,
                            source_ids=_source_ids(price_row.source_ids),
                        )
                        if price_row is not None
                        else None
                    ),
                    financial_baseline=(
                        FinancialBaselineRecord(
                            total_cost_bdt_per_acre=baseline_row.total_cost_bdt_per_acre,
                            source_ids=_source_ids(baseline_row.source_ids),
                        )
                        if baseline_row is not None
                        else None
                    ),
                    calendar=tuple(
                        CalendarTemplateRecord(
                            record_id=row.calendar_id,
                            season=row.season,
                            activity_type=row.activity_type,
                            activity=row.activity,
                            start_month_day=row.start_month_day,
                            end_month_day=row.end_month_day,
                            value=row.value,
                            value_max=row.value_max,
                            unit=row.unit,
                            source_ids=_source_ids(row.source_ids),
                        )
                        for row in sorted(
                            calendars.get(crop_id, []),
                            key=lambda item: item.calendar_id,
                        )
                    ),
                    fertilizer=tuple(
                        FertilizerRecord(
                            record_id=row.fertilizer_id,
                            fertilizer_name=row.fertilizer_name,
                            growth_stage=row.growth_stage,
                            value=row.value,
                            unit=row.unit,
                            application_method=row.application_method,
                            source_ids=_source_ids(row.source_ids),
                        )
                        for row in sorted(
                            fertilizers.get(crop_id, []),
                            key=lambda item: item.fertilizer_id,
                        )
                    ),
                    irrigation=tuple(
                        IrrigationRecord(
                            record_id=row.irrigation_id,
                            growth_stage=row.growth_stage,
                            event_number=row.irrigation_event_no,
                            value=row.value,
                            value_max=row.value_max,
                            unit=row.unit,
                            source_ids=_source_ids(row.source_ids),
                        )
                        for row in sorted(
                            irrigations.get(crop_id, []),
                            key=lambda item: item.irrigation_id,
                        )
                    ),
                )
            )
        return bundles


def _single_or_none[T](rows: list[T]) -> T | None:
    return rows[0] if rows else None


class InMemoryCropDataRepository:
    """Deterministic test repository with the same service boundary as Neon."""

    def __init__(self, crops: Iterable[CropBundle]) -> None:
        self._crops = {crop.crop_id: crop for crop in crops}

    async def list_active_crops(self) -> list[CropBundle]:
        return [self._crops[crop_id] for crop_id in sorted(self._crops)]

    async def get_crop(self, crop_id: str) -> CropBundle | None:
        return self._crops.get(crop_id)
