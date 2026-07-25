from __future__ import annotations

from decimal import Decimal

from agrisense_api.engines.errors import DeterministicEngineError, EngineErrorCode
from agrisense_api.engines.finance import calculate_finance
from agrisense_api.engines.interfaces import CropDataRepository
from agrisense_api.engines.records import CropBundle, RequirementRecord
from agrisense_api.engines.schemas import (
    BudgetStatus,
    CropRankingRequest,
    CropRankingResponse,
    CropScoreBreakdown,
    FinanceRequest,
    RankedCrop,
    WaterAvailability,
    WeatherRiskCode,
    WeatherRiskRequest,
)
from agrisense_api.engines.weather_risk import DeterministicWeatherRiskEngine
from agrisense_api.schemas.intake import season_matches


def _score(value: Decimal) -> Decimal:
    return max(Decimal("0"), min(Decimal("100"), value))


def _component(value: Decimal, maximum: Decimal) -> Decimal:
    return max(Decimal("0"), min(maximum, value))


def _required_requirement(
    crop: CropBundle,
    parameter: str,
) -> RequirementRecord:
    records = [record for record in crop.requirements if record.parameter == parameter]
    if not records:
        raise DeterministicEngineError(
            code=EngineErrorCode.MISSING_DATA,
            message="A required structured crop requirement is missing.",
            details={"crop_id": crop.crop_id, "parameter": parameter},
        )
    return records[0]


def _water_score(
    availability: WaterAvailability,
    water_need_mm: Decimal,
    forecast_precipitation_mm: Decimal,
) -> Decimal:
    if availability == WaterAvailability.RELIABLE:
        return Decimal("20")
    if availability == WaterAvailability.MODERATE:
        if water_need_mm <= Decimal("750"):
            return Decimal("20")
        if water_need_mm <= Decimal("1300"):
            return Decimal("12")
        return Decimal("5")
    if availability == WaterAvailability.LIMITED:
        if water_need_mm <= Decimal("500"):
            return Decimal("20")
        if water_need_mm <= Decimal("750"):
            return Decimal("10")
        return Decimal("0")
    if forecast_precipitation_mm >= Decimal("20") and water_need_mm <= Decimal("750"):
        return Decimal("12")
    if water_need_mm <= Decimal("500"):
        return Decimal("8")
    return Decimal("0")


def _temperature_score(crop: CropBundle, temperature_c: Decimal) -> tuple[Decimal, list[str]]:
    records = [record for record in crop.requirements if record.parameter == "air_temperature"]
    if not records:
        return (
            Decimal("8"),
            ["No structured air-temperature range exists; a neutral weather score was used."],
        )
    record = records[0]
    if record.unit != "Celsius":
        raise DeterministicEngineError(
            code=EngineErrorCode.INCOMPATIBLE_UNIT,
            message="The structured temperature requirement uses an incompatible unit.",
            details={"crop_id": crop.crop_id, "unit": record.unit},
        )
    if record.value_min is None or record.value_max is None:
        raise DeterministicEngineError(
            code=EngineErrorCode.MISSING_DATA,
            message="The structured temperature range is incomplete.",
            details={"crop_id": crop.crop_id},
        )
    if record.value_min <= temperature_c <= record.value_max:
        return Decimal("15"), []
    distance = min(abs(temperature_c - record.value_min), abs(temperature_c - record.value_max))
    if distance <= Decimal("3"):
        return Decimal("8"), ["Forecast temperature is close to the structured range."]
    return Decimal("0"), ["Forecast temperature is outside the structured range."]


def _profitability_score(roi_percent: Decimal) -> Decimal:
    if roi_percent >= Decimal("50"):
        return Decimal("10")
    if roi_percent >= Decimal("0"):
        return Decimal("7.5")
    if roi_percent >= Decimal("-25"):
        return Decimal("4")
    return Decimal("0")


def _normalized_soil(value: str) -> str:
    """Map farmer wording to controlled texture labels without inferring a value."""

    normalized = " ".join(value.casefold().replace("-", " ").replace("/", " ").split())
    aliases = (
        ("alluvial loam", "alluvial_loam"),
        ("sandy loam", "sandy_loam"),
        ("silty clay", "silty_clay"),
        ("silt loam", "silt_loam"),
        ("silty loam", "silt_loam"),
        ("clay loam", "clay_loam"),
        ("light clay", "light_clay"),
        ("organic", "organic"),
        ("clayey", "clay"),
        ("loamy", "loam"),
        ("sandy", "sandy"),
        ("clay", "clay"),
        ("loam", "loam"),
    )
    for phrase, controlled in aliases:
        if phrase in normalized:
            return controlled
    return normalized.replace(" ", "_")


def _soil_types(value: str | None) -> set[str]:
    if not value:
        return set()
    return {part.strip() for part in value.split(";") if part.strip()}


def _soil_score(crop: CropBundle, soil_input: str) -> tuple[Decimal, str, set[str]]:
    """Score only loaded structured soil records; never infer compatibility from RAG."""

    normalized = _normalized_soil(soil_input)
    if not crop.soil_requirements:
        return (
            Decimal("5"),
            "No crop-specific soil record is loaded; a neutral soil score was used.",
            set(),
        )
    source_ids = {source for row in crop.soil_requirements for source in row.source_ids}
    for row in crop.soil_requirements:
        if normalized in _soil_types(row.preferred_soil_types):
            return (
                Decimal("10"),
                f"Soil input '{soil_input}' matched preferred structured soil '{normalized}'.",
                source_ids,
            )
        if normalized in _soil_types(row.acceptable_soil_types):
            return (
                Decimal("7"),
                f"Soil input '{soil_input}' matched acceptable structured soil '{normalized}'.",
                source_ids,
            )
    return (
        Decimal("2"),
        (
            f"Soil input '{soil_input}' did not match this crop's preferred or acceptable "
            "structured soil types; local verification is needed."
        ),
        source_ids,
    )


class DeterministicCropRankingEngine:
    def __init__(
        self,
        repository: CropDataRepository,
        *,
        weather_risk_engine: DeterministicWeatherRiskEngine | None = None,
    ) -> None:
        self._repository = repository
        self._weather_risk_engine = weather_risk_engine or DeterministicWeatherRiskEngine()

    async def rank(self, request: CropRankingRequest) -> CropRankingResponse:
        crops = await self._repository.list_active_crops()
        season_compatible_count = sum(
            season_matches(crop.primary_season, request.season) for crop in crops
        )
        weather_risks = self._weather_risk_engine.evaluate(
            WeatherRiskRequest(weather=request.weather)
        )
        candidates: list[RankedCrop] = []
        blocked: dict[str, str] = {}

        for crop in crops:
            try:
                candidates.append(self._evaluate_crop(crop, request, weather_risks.codes))
            except DeterministicEngineError as exc:
                blocked[crop.crop_id] = exc.code.value

        if len(candidates) < 3:
            raise DeterministicEngineError(
                code=EngineErrorCode.INSUFFICIENT_CANDIDATES,
                message=("Fewer than three crops have complete records for the requested season."),
                details={
                    "requested_season": request.season,
                    "eligible_count": len(candidates),
                    "season_compatible_count": season_compatible_count,
                    "blocked_crops": sorted(blocked),
                },
            )

        candidates.sort(
            key=lambda item: (
                item.budget_status is BudgetStatus.OVER_BUDGET,
                -item.suitability_score,
                item.crop_id,
            )
        )
        selected = candidates[: request.top_k]
        ranked = [item.model_copy(update={"rank": rank}) for rank, item in enumerate(selected, 1)]
        return CropRankingResponse(
            evaluated_crop_count=len(crops),
            ranked_crops=ranked,
            blocked_crops=blocked,
        )

    def _evaluate_crop(
        self,
        crop: CropBundle,
        request: CropRankingRequest,
        risk_codes: list[WeatherRiskCode],
    ) -> RankedCrop:
        if not season_matches(crop.primary_season, request.season):
            raise DeterministicEngineError(
                code=EngineErrorCode.INCOMPATIBLE_SEASON,
                message="The crop does not match the requested structured season.",
                details={
                    "crop_id": crop.crop_id,
                    "crop_season": crop.primary_season,
                    "requested_season": request.season,
                },
            )
        finance = calculate_finance(
            crop,
            FinanceRequest(
                crop_id=crop.crop_id,
                farm_size=request.farm_size,
                farm_size_unit=request.farm_size_unit,
                budget_bdt=request.budget_bdt,
            ),
        )
        water_requirement = _required_requirement(crop, "total_seasonal_water")
        if water_requirement.unit != "mm":
            raise DeterministicEngineError(
                code=EngineErrorCode.INCOMPATIBLE_UNIT,
                message="The structured water requirement uses an incompatible unit.",
                details={"crop_id": crop.crop_id, "unit": water_requirement.unit},
            )
        if water_requirement.value is None:
            raise DeterministicEngineError(
                code=EngineErrorCode.MISSING_DATA,
                message="The structured seasonal water value is missing.",
                details={"crop_id": crop.crop_id},
            )
        if water_requirement.value <= 0:
            raise DeterministicEngineError(
                code=EngineErrorCode.INVALID_INPUT,
                message="The structured seasonal water value must be positive.",
                details={"crop_id": crop.crop_id},
            )

        season_score = Decimal("20")
        soil_score, soil_assumption, soil_source_ids = _soil_score(crop, request.soil_type)
        location_score = Decimal("10")
        water_score = _water_score(
            request.water_availability,
            water_requirement.value,
            request.weather.forecast_precipitation_mm,
        )
        if finance.total_cost_bdt <= request.budget_bdt:
            budget_score = Decimal("20")
        else:
            budget_score = (request.budget_bdt / finance.total_cost_bdt) * Decimal("20")

        weather_score, weather_assumptions = _temperature_score(
            crop,
            request.weather.temperature_c,
        )
        weather_penalty = Decimal("0")
        if WeatherRiskCode.STALE_WEATHER_DATA in risk_codes:
            weather_penalty += Decimal("8")
        if WeatherRiskCode.HEAVY_RAIN in risk_codes:
            weather_penalty += Decimal("4")
        if WeatherRiskCode.HIGH_TEMPERATURE in risk_codes:
            weather_penalty += Decimal("3")
        if WeatherRiskCode.HIGH_WIND in risk_codes:
            weather_penalty += Decimal("2")
        weather_score = max(Decimal("0"), weather_score - weather_penalty)
        profitability_score = _profitability_score(finance.roi_percent)

        breakdown = CropScoreBreakdown(
            season=_component(season_score, Decimal("20")),
            soil=_component(soil_score, Decimal("10")),
            water=_component(water_score, Decimal("15")),
            location=_component(location_score, Decimal("10")),
            budget=_component(budget_score, Decimal("20")),
            weather=_component(weather_score, Decimal("15")),
            profitability=_component(profitability_score, Decimal("10")),
        )
        total = sum(
            (
                breakdown.season,
                breakdown.soil,
                breakdown.water,
                breakdown.location,
                breakdown.budget,
                breakdown.weather,
                breakdown.profitability,
            ),
            Decimal("0"),
        )
        risk_level = crop.risk_level or "unknown"
        if any(
            code
            in {
                WeatherRiskCode.HEAVY_RAIN,
                WeatherRiskCode.HIGH_TEMPERATURE,
                WeatherRiskCode.HIGH_WIND,
                WeatherRiskCode.STALE_WEATHER_DATA,
            }
            for code in risk_codes
        ):
            risk_level = "high"

        source_ids = sorted(
            {
                *crop.master_source_ids,
                *water_requirement.source_ids,
                *finance.source_ids,
                *soil_source_ids,
                *(
                    source
                    for record in crop.requirements
                    if record.parameter == "air_temperature"
                    for source in record.source_ids
                ),
            }
        )
        assumptions = [
            "Season, water, budget, weather, and profitability use fixed policy weights.",
            (
                f"Location '{request.location}' is confirmed and required for weather grounding; "
                "the current structured crop records do not provide district-specific score "
                "differences, so eligible crops receive the same location component."
            ),
            soil_assumption,
            "Live forecast rain informs near-term risk but is not extrapolated to seasonal supply.",
            *weather_assumptions,
        ]
        if finance.budget_status is BudgetStatus.OVER_BUDGET:
            assumptions.append(
                "This crop exceeds the confirmed full-farm budget and is shown only for "
                "comparison; choose a within-budget crop or reduce the cultivated area."
            )
        if (
            finance.budget_status is None
            or finance.budget_gap_bdt is None
            or finance.affordable_area_acres is None
        ):
            raise DeterministicEngineError(
                code=EngineErrorCode.MISSING_DATA,
                message="Budget affordability could not be calculated.",
                details={"crop_id": crop.crop_id},
            )
        return RankedCrop(
            rank=1,
            crop_id=crop.crop_id,
            crop=crop.crop,
            suitability_score=_score(total),
            score_breakdown=breakdown,
            water_need_mm=water_requirement.value,
            risk_level=risk_level,
            weather_risk_codes=risk_codes,
            estimated_cost_bdt=finance.total_cost_bdt,
            estimated_profit_bdt=finance.net_profit_bdt,
            expected_yield_kg=finance.expected_production_kg,
            cost_per_acre_bdt=finance.cost_per_acre_bdt,
            budget_status=finance.budget_status,
            budget_gap_bdt=finance.budget_gap_bdt,
            affordable_area_acres=finance.affordable_area_acres,
            assumptions=assumptions,
            source_ids=source_ids,
        )
