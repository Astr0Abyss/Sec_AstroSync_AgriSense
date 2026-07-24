from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

import pytest

from agrisense_api.engines.ranking import DeterministicCropRankingEngine
from agrisense_api.engines.repository import InMemoryCropDataRepository
from agrisense_api.engines.schemas import (
    AreaUnit,
    CropRankingRequest,
    WaterAvailability,
    WeatherObservation,
)
from tests.support.crop_engines import crop_bundle


def _request() -> CropRankingRequest:
    return CropRankingRequest(
        season="Rabi",
        soil_type="loam",
        water_availability=WaterAvailability.MODERATE,
        budget_bdt=Decimal("100000"),
        farm_size=Decimal("1"),
        farm_size_unit=AreaUnit.ACRE,
        weather=WeatherObservation(
            observed_at=datetime(2026, 11, 1, tzinfo=UTC),
            temperature_c=Decimal("24"),
            forecast_precipitation_mm=Decimal("12"),
            max_daily_rain_mm=Decimal("5"),
            max_wind_kph=Decimal("10"),
        ),
        top_k=3,
    )


@pytest.mark.asyncio
async def test_returns_at_least_three_ranked_crops_with_breakdown() -> None:
    repository = InMemoryCropDataRepository(
        [
            crop_bundle("maize", yield_per_acre="200", price_per_kg="25"),
            crop_bundle("mustard", water_need_mm="350", cost_per_acre="900"),
            crop_bundle("potato", risk_level="high", cost_per_acre="1500"),
            crop_bundle("wheat", water_need_mm="450", cost_per_acre="1100"),
        ]
    )
    result = await DeterministicCropRankingEngine(repository).rank(_request())

    assert result.evaluated_crop_count == 4
    assert len(result.ranked_crops) == 3
    assert [crop.rank for crop in result.ranked_crops] == [1, 2, 3]
    assert all(crop.source_ids for crop in result.ranked_crops)
    assert all(crop.water_need_mm > 0 for crop in result.ranked_crops)
    assert all(crop.estimated_cost_bdt > 0 for crop in result.ranked_crops)
    assert all(
        crop.suitability_score
        == sum(
            (
                crop.score_breakdown.season,
                crop.score_breakdown.soil,
                crop.score_breakdown.water,
                crop.score_breakdown.budget,
                crop.score_breakdown.weather,
                crop.score_breakdown.profitability,
            ),
            Decimal("0"),
        )
        for crop in result.ranked_crops
    )


@pytest.mark.asyncio
async def test_identical_inputs_produce_identical_ranking() -> None:
    repository = InMemoryCropDataRepository(
        [crop_bundle("maize"), crop_bundle("mustard"), crop_bundle("wheat")]
    )
    engine = DeterministicCropRankingEngine(repository)

    first = await engine.rank(_request())
    second = await engine.rank(_request())

    assert first == second
