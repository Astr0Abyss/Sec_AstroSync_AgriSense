from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from agrisense_api.engines.errors import DeterministicEngineError, EngineErrorCode
from agrisense_api.engines.ranking import DeterministicCropRankingEngine
from agrisense_api.engines.records import SoilRequirementRecord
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
        location="Mithapukur, Rangpur",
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
                crop.score_breakdown.location,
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


@pytest.mark.asyncio
async def test_structured_soil_match_changes_score_and_citations() -> None:
    soil_record = SoilRequirementRecord(
        soil_texture_class="medium",
        preferred_soil_types="loam;silt_loam",
        acceptable_soil_types="clay_loam",
        avoid_soil_conditions="waterlogged",
        drainage_requirement="well_drained",
        land_type="highland",
        ph_min=Decimal("5.5"),
        ph_max=Decimal("7"),
        unit="pH",
        source_ids=("soil-source",),
    )
    repository = InMemoryCropDataRepository(
        [
            replace(crop_bundle("maize"), soil_requirements=(soil_record,)),
            crop_bundle("mustard"),
            crop_bundle("wheat"),
        ]
    )

    result = await DeterministicCropRankingEngine(repository).rank(_request())
    maize = next(crop for crop in result.ranked_crops if crop.crop_id == "maize")

    assert maize.score_breakdown.soil == Decimal("10")
    assert "soil-source" in maize.source_ids
    assert any("matched preferred structured soil" in item for item in maize.assumptions)


@pytest.mark.asyncio
async def test_season_incompatible_crops_are_filtered_from_ranking() -> None:
    repository = InMemoryCropDataRepository(
        [
            crop_bundle("maize", season="Rabi / Kharif 1"),
            crop_bundle("mustard", season="Rabi"),
            crop_bundle("wheat", season="Rabi"),
            crop_bundle("aman-rice", crop="Aman rice", season="Kharif 2"),
        ]
    )

    result = await DeterministicCropRankingEngine(repository).rank(
        _request().model_copy(update={"season": "winter"})
    )

    assert {crop.crop_id for crop in result.ranked_crops} == {
        "maize",
        "mustard",
        "wheat",
    }
    assert all(crop.score_breakdown.season == Decimal("20") for crop in result.ranked_crops)
    assert result.blocked_crops == {"aman-rice": "incompatible_season"}


@pytest.mark.asyncio
async def test_fewer_than_three_season_compatible_crops_blocks_ranking() -> None:
    repository = InMemoryCropDataRepository(
        [
            crop_bundle("aus-rice", crop="Aus rice", season="Kharif 1"),
            crop_bundle("maize", season="Rabi / Kharif 1"),
            crop_bundle("aman-rice", crop="Aman rice", season="Kharif 2"),
        ]
    )

    with pytest.raises(DeterministicEngineError) as exc_info:
        await DeterministicCropRankingEngine(repository).rank(
            _request().model_copy(update={"season": "Kharif-I"})
        )

    assert exc_info.value.code is EngineErrorCode.INSUFFICIENT_CANDIDATES
    assert exc_info.value.details["requested_season"] == "Kharif-I"
    assert exc_info.value.details["eligible_count"] == 2
    assert exc_info.value.details["season_compatible_count"] == 2
    assert exc_info.value.details["blocked_crops"] == ["aman-rice"]


@pytest.mark.asyncio
async def test_incomplete_compatible_data_is_not_reported_as_a_season_shortage() -> None:
    incomplete = replace(crop_bundle("potato"), requirements=())
    repository = InMemoryCropDataRepository(
        [crop_bundle("wheat"), crop_bundle("mustard"), incomplete]
    )

    with pytest.raises(DeterministicEngineError) as exc_info:
        await DeterministicCropRankingEngine(repository).rank(_request())

    assert exc_info.value.code is EngineErrorCode.INSUFFICIENT_CANDIDATES
    assert exc_info.value.details["eligible_count"] == 2
    assert exc_info.value.details["season_compatible_count"] == 3
    assert exc_info.value.details["blocked_crops"] == ["potato"]


@pytest.mark.asyncio
async def test_over_budget_crop_is_visible_with_gap_and_affordable_area() -> None:
    repository = InMemoryCropDataRepository(
        [
            crop_bundle("maize", cost_per_acre="1000"),
            crop_bundle("mustard", cost_per_acre="1200"),
            crop_bundle("potato", cost_per_acre="2000"),
        ]
    )
    request = _request().model_copy(update={"budget_bdt": Decimal("1500")})

    result = await DeterministicCropRankingEngine(repository).rank(request)
    potato = next(crop for crop in result.ranked_crops if crop.crop_id == "potato")

    assert potato.budget_status == "OVER_BUDGET"
    assert potato.budget_gap_bdt == Decimal("500.00")
    assert potato.affordable_area_acres == Decimal("0.7500")


@pytest.mark.asyncio
async def test_within_budget_crops_rank_before_higher_scoring_over_budget_crop() -> None:
    repository = InMemoryCropDataRepository(
        [
            crop_bundle(
                "affordable-a",
                cost_per_acre="900",
                price_per_kg="5",
                water_need_mm="1300",
            ),
            crop_bundle(
                "affordable-b",
                cost_per_acre="1000",
                price_per_kg="5",
                water_need_mm="1300",
            ),
            crop_bundle(
                "premium",
                cost_per_acre="2000",
                price_per_kg="100",
                water_need_mm="300",
            ),
        ]
    )
    request = _request().model_copy(update={"budget_bdt": Decimal("1000")})

    result = await DeterministicCropRankingEngine(repository).rank(request)

    assert [crop.budget_status for crop in result.ranked_crops] == [
        "WITHIN_BUDGET",
        "WITHIN_BUDGET",
        "OVER_BUDGET",
    ]
    assert result.ranked_crops[-1].crop_id == "premium"
    assert result.ranked_crops[-1].budget_gap_bdt == Decimal("1000")
    assert result.ranked_crops[-1].affordable_area_acres == Decimal("0.5")


@pytest.mark.parametrize(
    "missing_field",
    [
        "location",
        "season",
        "soil_type",
        "water_availability",
        "budget_bdt",
        "farm_size",
        "farm_size_unit",
    ],
)
def test_ranking_rejects_every_missing_confirmed_input(missing_field: str) -> None:
    payload = _request().model_dump()
    payload.pop(missing_field)

    with pytest.raises(ValidationError):
        CropRankingRequest.model_validate(payload)
