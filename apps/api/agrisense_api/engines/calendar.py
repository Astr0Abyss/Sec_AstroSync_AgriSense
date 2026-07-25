from __future__ import annotations

from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from agrisense_api.engines.errors import DeterministicEngineError, EngineErrorCode
from agrisense_api.engines.interfaces import CropDataRepository
from agrisense_api.engines.records import CalendarTemplateRecord, CropBundle
from agrisense_api.engines.schemas import (
    CalendarActivity,
    CalendarActivityType,
    CalendarRequest,
    CalendarResult,
    WeatherRiskCode,
    WeatherRiskRequest,
)
from agrisense_api.engines.units import normalize_area_to_acres
from agrisense_api.engines.weather_risk import DeterministicWeatherRiskEngine
from agrisense_api.schemas.intake import season_matches

PREPARATION_LEAD_DAYS = 14


def _parse_month_day(value: str) -> tuple[int, int]:
    try:
        month, day = value.split("-", maxsplit=1)
        parsed = (int(month), int(day))
        date(2000, *parsed)
    except (TypeError, ValueError):
        raise DeterministicEngineError(
            code=EngineErrorCode.INVALID_INPUT,
            message="A structured calendar window is invalid.",
        ) from None
    return parsed


def _within_month_day_window(
    planting_date: date,
    start: str | None,
    end: str | None,
) -> bool:
    if start is None or end is None:
        return True
    target = (planting_date.month, planting_date.day)
    lower = _parse_month_day(start)
    upper = _parse_month_day(end)
    if lower <= upper:
        return lower <= target <= upper
    return target >= lower or target <= upper


def _default_planting_date(reference_date: date, start: str, end: str) -> date:
    start_month, start_day = _parse_month_day(start)
    end_month, end_day = _parse_month_day(end)
    crosses_year = (end_month, end_day) < (start_month, start_day)
    for start_year in (reference_date.year - 1, reference_date.year, reference_date.year + 1):
        window_start = date(start_year, start_month, start_day)
        window_end = date(start_year + int(crosses_year), end_month, end_day)
        if window_start <= reference_date <= window_end:
            return reference_date
        if window_start > reference_date:
            return window_start
    raise DeterministicEngineError(
        code=EngineErrorCode.INVALID_INPUT,
        message="A future planting date could not be resolved.",
    )


def _midpoint_days(value: Decimal | None, value_max: Decimal | None) -> int:
    if value is None:
        raise DeterministicEngineError(
            code=EngineErrorCode.MISSING_DATA,
            message="A required structured schedule offset is missing.",
        )
    maximum = value_max if value_max is not None else value
    return int(((value + maximum) / Decimal("2")).quantize(Decimal("1"), ROUND_HALF_UP))


def _activity_risks(
    activity_type: CalendarActivityType,
    codes: list[WeatherRiskCode],
) -> list[WeatherRiskCode]:
    relevant: dict[CalendarActivityType, set[WeatherRiskCode]] = {
        CalendarActivityType.PREPARATION: {
            WeatherRiskCode.HEAVY_RAIN,
            WeatherRiskCode.MODERATE_RAIN,
            WeatherRiskCode.HIGH_WIND,
            WeatherRiskCode.STALE_WEATHER_DATA,
        },
        CalendarActivityType.PLANTING: {
            WeatherRiskCode.HEAVY_RAIN,
            WeatherRiskCode.MODERATE_RAIN,
            WeatherRiskCode.HIGH_WIND,
            WeatherRiskCode.HIGH_TEMPERATURE,
            WeatherRiskCode.STALE_WEATHER_DATA,
        },
        CalendarActivityType.FERTILIZER: {
            WeatherRiskCode.FERTILIZER_AVOIDANCE,
            WeatherRiskCode.HIGH_WIND,
            WeatherRiskCode.STALE_WEATHER_DATA,
        },
        CalendarActivityType.IRRIGATION: {
            WeatherRiskCode.IRRIGATION_REDUCTION,
            WeatherRiskCode.HEAVY_RAIN,
            WeatherRiskCode.MODERATE_RAIN,
            WeatherRiskCode.HIGH_TEMPERATURE,
            WeatherRiskCode.STALE_WEATHER_DATA,
        },
        CalendarActivityType.HARVEST: {
            WeatherRiskCode.HEAVY_RAIN,
            WeatherRiskCode.MODERATE_RAIN,
            WeatherRiskCode.HIGH_WIND,
            WeatherRiskCode.STALE_WEATHER_DATA,
        },
    }
    return sorted((code for code in codes if code in relevant[activity_type]), key=str)


def _select_planting_template(
    crop: CropBundle,
    request: CalendarRequest,
) -> CalendarTemplateRecord:
    planting_types = {"sowing", "planting", "transplanting", "nursery_sowing"}
    candidates = [row for row in crop.calendar if row.activity_type in planting_types]
    specifically_named = [
        row
        for row in candidates
        if row.season is not None and season_matches(row.season, request.season)
    ]
    if specifically_named:
        candidates = specifically_named
    supported = [
        row
        for row in candidates
        if row.start_month_day is not None and row.end_month_day is not None
    ]
    if not supported:
        raise DeterministicEngineError(
            code=EngineErrorCode.MISSING_DATA,
            message="The crop has no complete structured planting window.",
            details={"crop_id": crop.crop_id, "season": request.season},
        )
    if request.planting_date is None:
        return sorted(supported, key=lambda row: row.record_id)[0]
    in_window = [
        row
        for row in supported
        if _within_month_day_window(
            request.planting_date,
            row.start_month_day,
            row.end_month_day,
        )
    ]
    if not in_window:
        raise DeterministicEngineError(
            code=EngineErrorCode.INCOMPATIBLE_SEASON,
            message="Planting date is outside the structured crop window.",
            details={"crop_id": crop.crop_id, "season": request.season},
        )
    return sorted(in_window, key=lambda row: row.record_id)[0]


def _harvest_offset(crop: CropBundle) -> tuple[int, tuple[str, ...]]:
    harvest_rows = [row for row in crop.calendar if row.activity_type == "harvest"]
    if len(harvest_rows) != 1:
        raise DeterministicEngineError(
            code=EngineErrorCode.MISSING_DATA,
            message="Exactly one structured harvest template is required.",
            details={"crop_id": crop.crop_id},
        )
    harvest = harvest_rows[0]
    if harvest.value is not None:
        if harvest.unit != "days_after_sowing":
            raise DeterministicEngineError(
                code=EngineErrorCode.INCOMPATIBLE_UNIT,
                message="The structured harvest offset uses an incompatible unit.",
                details={"crop_id": crop.crop_id, "unit": harvest.unit},
            )
        return _midpoint_days(harvest.value, harvest.value_max), harvest.source_ids
    if crop.master_unit != "days":
        raise DeterministicEngineError(
            code=EngineErrorCode.INCOMPATIBLE_UNIT,
            message="The structured crop duration uses an incompatible unit.",
            details={"crop_id": crop.crop_id, "unit": crop.master_unit},
        )
    return (
        _midpoint_days(crop.growth_duration_days, crop.growth_duration_days_max),
        tuple(sorted({*harvest.source_ids, *crop.master_source_ids})),
    )


class DeterministicSeasonCalendarEngine:
    def __init__(
        self,
        repository: CropDataRepository,
        *,
        weather_risk_engine: DeterministicWeatherRiskEngine | None = None,
    ) -> None:
        self._repository = repository
        self._weather_risk_engine = weather_risk_engine or DeterministicWeatherRiskEngine()

    async def build(self, request: CalendarRequest) -> CalendarResult:
        crop = await self._repository.get_crop(request.crop_id)
        if crop is None:
            raise DeterministicEngineError(
                code=EngineErrorCode.MISSING_DATA,
                message="The requested crop has no active structured record.",
                details={"crop_id": request.crop_id},
            )
        if not season_matches(crop.primary_season, request.season):
            raise DeterministicEngineError(
                code=EngineErrorCode.INCOMPATIBLE_SEASON,
                message="The requested season is incompatible with the structured crop season.",
                details={"crop_id": crop.crop_id, "season": request.season},
            )

        area_acres = normalize_area_to_acres(request.farm_size, request.farm_size_unit)
        planting_template = _select_planting_template(crop, request)
        if planting_template.start_month_day is None or planting_template.end_month_day is None:
            raise DeterministicEngineError(
                code=EngineErrorCode.MISSING_DATA,
                message="The crop has no complete structured planting window.",
                details={"crop_id": crop.crop_id, "season": request.season},
            )
        farmer_confirmed_date = request.planting_date is not None
        planting_date = request.planting_date or _default_planting_date(
            request.weather.observed_at.date(),
            planting_template.start_month_day,
            planting_template.end_month_day,
        )
        harvest_offset, harvest_sources = _harvest_offset(crop)
        harvest_date = planting_date + timedelta(days=harvest_offset)
        risk_codes = self._weather_risk_engine.evaluate(
            WeatherRiskRequest(weather=request.weather)
        ).codes
        activities: list[CalendarActivity] = []

        def add_activity(
            activity_type: CalendarActivityType,
            title: str,
            scheduled_date: date | None,
            timing_window: str,
            source_ids: tuple[str, ...],
            *,
            quantity: Decimal | None = None,
            unit: str | None = None,
            assumptions: list[str] | None = None,
        ) -> None:
            activity_codes = _activity_risks(activity_type, risk_codes)
            activities.append(
                CalendarActivity(
                    sequence=1,
                    activity_type=activity_type,
                    title=title,
                    scheduled_date=scheduled_date,
                    timing_window=timing_window,
                    quantity=quantity,
                    unit=unit,
                    source_ids=list(source_ids),
                    weather_affected=bool(activity_codes),
                    weather_risk_codes=activity_codes,
                    assumptions=assumptions or [],
                )
            )

        add_activity(
            CalendarActivityType.PREPARATION,
            "Prepare land",
            (planting_date - timedelta(days=PREPARATION_LEAD_DAYS)),
            (
                f"{PREPARATION_LEAD_DAYS} days before the confirmed planting date"
                if farmer_confirmed_date
                else f"{PREPARATION_LEAD_DAYS} days before the deterministic planting anchor"
            ),
            planting_template.source_ids,
            assumptions=[
                "Preparation is scheduled 14 days before planting by deterministic policy "
                "because no separate structured preparation offset exists."
            ],
        )
        add_activity(
            CalendarActivityType.PLANTING,
            planting_template.activity,
            planting_date,
            planting_date.isoformat(),
            planting_template.source_ids,
        )

        if not crop.fertilizer:
            raise DeterministicEngineError(
                code=EngineErrorCode.MISSING_DATA,
                message="The crop has no structured fertilizer schedule.",
                details={"crop_id": crop.crop_id},
            )
        for fertilizer in crop.fertilizer:
            if fertilizer.value is None:
                raise DeterministicEngineError(
                    code=EngineErrorCode.MISSING_DATA,
                    message="A structured fertilizer quantity is missing.",
                    details={"crop_id": crop.crop_id, "record_id": fertilizer.record_id},
                )
            if fertilizer.unit != "kg_per_acre":
                raise DeterministicEngineError(
                    code=EngineErrorCode.INCOMPATIBLE_UNIT,
                    message="A structured fertilizer quantity uses an incompatible unit.",
                    details={
                        "crop_id": crop.crop_id,
                        "record_id": fertilizer.record_id,
                        "unit": fertilizer.unit,
                    },
                )
            add_activity(
                CalendarActivityType.FERTILIZER,
                f"Plan seasonal {fertilizer.fertilizer_name} applications",
                planting_date,
                f"From {planting_date.isoformat()}; follow the structured method",
                fertilizer.source_ids,
                quantity=fertilizer.value * area_acres,
                unit="kg",
                assumptions=[
                    "The structured season-total rate is scaled by farm area.",
                    (
                        "The planting date is a planning anchor, not an instruction to "
                        "apply the entire seasonal quantity at once."
                    ),
                    (
                        fertilizer.application_method
                        or "Application timing requires field confirmation."
                    ),
                ],
            )

        if not crop.irrigation:
            raise DeterministicEngineError(
                code=EngineErrorCode.MISSING_DATA,
                message="The crop has no structured irrigation schedule.",
                details={"crop_id": crop.crop_id},
            )
        for irrigation in crop.irrigation:
            if irrigation.unit != "days_after_sowing":
                raise DeterministicEngineError(
                    code=EngineErrorCode.INCOMPATIBLE_UNIT,
                    message="A structured irrigation offset uses an incompatible unit.",
                    details={
                        "crop_id": crop.crop_id,
                        "record_id": irrigation.record_id,
                        "unit": irrigation.unit,
                    },
                )
            offset = _midpoint_days(irrigation.value, irrigation.value_max)
            add_activity(
                CalendarActivityType.IRRIGATION,
                f"Irrigation {irrigation.event_number or ''}: "
                f"{irrigation.growth_stage or 'scheduled irrigation'}".strip(),
                (planting_date + timedelta(days=offset)),
                f"{offset} days after planting",
                irrigation.source_ids,
                assumptions=[
                    "The midpoint of the structured day-offset range is used.",
                    "Check live rain and field moisture before irrigation.",
                ],
            )

        add_activity(
            CalendarActivityType.HARVEST,
            "Harvest mature crop",
            harvest_date,
            f"{harvest_offset} days after planting",
            harvest_sources,
            assumptions=["The midpoint of the structured maturity range is used."],
        )

        priority = {
            CalendarActivityType.PREPARATION: 0,
            CalendarActivityType.PLANTING: 1,
            CalendarActivityType.FERTILIZER: 2,
            CalendarActivityType.IRRIGATION: 3,
            CalendarActivityType.HARVEST: 4,
        }
        activities.sort(
            key=lambda item: (
                item.scheduled_date or date.max,
                priority[item.activity_type],
                item.title,
            )
        )
        activities = [
            activity.model_copy(update={"sequence": sequence})
            for sequence, activity in enumerate(activities, 1)
        ]
        source_ids = sorted({source for activity in activities for source in activity.source_ids})
        return CalendarResult(
            crop_id=crop.crop_id,
            crop=crop.crop,
            season=request.season,
            planting_date=planting_date,
            harvest_date=harvest_date,
            planting_window_start=planting_template.start_month_day,
            planting_window_end=planting_template.end_month_day,
            planning_basis=(
                "confirmed_planting_date" if farmer_confirmed_date else "next_structured_window"
            ),
            normalized_area_acres=area_acres,
            activities=activities,
            source_ids=source_ids,
            assumptions=[
                "All quantities and offsets come from structured relational records.",
                (f"The farm location '{request.location}' was confirmed before planning."),
                (
                    "Exact dates use the farmer-confirmed planting date."
                    if farmer_confirmed_date
                    else (
                        "No planting date was supplied, so dates are anchored deterministically "
                        "to the current or next sourced planting window using the weather "
                        "observation date."
                    )
                ),
                "Weather flags are near-term warnings; refresh weather before each field action.",
            ],
        )
