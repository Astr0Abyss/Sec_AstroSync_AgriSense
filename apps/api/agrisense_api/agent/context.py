from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Protocol, cast
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agrisense_api.agent.state import AgriSenseState
from agrisense_api.db.models.entities import (
    Conversation,
    ConversationSummary,
    CropRecommendation,
    Farm,
    FarmProfile,
    FinancialProjection,
    Message,
    SeasonActivity,
    SeasonPlan,
    User,
    WeatherSnapshot,
)
from agrisense_api.engines.schemas import (
    CalendarResult,
    CropRankingResponse,
    FinancialProjectionResult,
)
from agrisense_api.memory.repository import SqlMemoryRepository
from agrisense_api.schemas.agent import ConfirmedLocation
from agrisense_api.schemas.intake import (
    FarmerIntake,
    FarmSize,
    TargetSeason,
    normalize_target_season,
)
from agrisense_api.schemas.weather import WeatherResult


@dataclass(frozen=True)
class ConversationContext:
    conversation_id: UUID
    user_id: UUID
    farm_id: UUID
    intake: FarmerIntake
    summary: str | None = None
    confirmed_location: ConfirmedLocation | None = None
    long_term_memory_enabled: bool = False


class ConversationContextRepository(Protocol):
    async def load(self, conversation_id: UUID) -> ConversationContext: ...

    async def persist_waiting(self, state: AgriSenseState) -> None: ...

    async def persist_completed(self, state: AgriSenseState) -> None: ...

    async def mark_failed(self, conversation_id: UUID) -> None: ...


def long_term_memory_enabled(external_subject: str | None) -> bool:
    """Enable reusable farmer memory only for a non-anonymous account subject."""
    return bool(external_subject and not external_subject.casefold().startswith("anonymous:"))


def _stored_target_season(value: str | None) -> TargetSeason | None:
    if value is None:
        return None
    try:
        return normalize_target_season(value)
    except ValueError:
        return None


class SqlConversationContextRepository:
    """Relational context and Tier 0 result persistence without schema changes."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._memory = SqlMemoryRepository(session)

    async def load(self, conversation_id: UUID) -> ConversationContext:
        conversation = await self._session.get(Conversation, conversation_id)
        if conversation is None:
            raise LookupError("Conversation not found")
        farm = await self._session.get(Farm, conversation.farm_id)
        user = await self._session.get(User, conversation.user_id)
        if farm is None or user is None:
            raise LookupError("Conversation owner or farm not found")
        memory_enabled = long_term_memory_enabled(user.external_subject)
        profile = await self._session.scalar(
            select(FarmProfile).where(FarmProfile.farm_id == farm.id)
        )
        latest_summary = (
            await self._session.scalar(
                select(ConversationSummary)
                .where(ConversationSummary.conversation_id == conversation_id)
                .order_by(ConversationSummary.version.desc())
                .limit(1)
            )
            if memory_enabled
            else None
        )
        intake = FarmerIntake(
            location=farm.location_text,
            farm_size=(
                FarmSize.model_validate(
                    {
                        "value": profile.farm_size_value,
                        "unit": profile.farm_size_unit,
                    }
                )
                if profile is not None
                and profile.farm_size_value is not None
                and profile.farm_size_unit is not None
                else None
            ),
            soil_type=profile.soil_type if profile is not None else None,
            water_availability=profile.water_availability if profile is not None else None,
            budget=profile.budget_bdt if profile is not None else None,
            target_season=(
                _stored_target_season(profile.target_season) if profile is not None else None
            ),
        )
        confirmed_location = (
            ConfirmedLocation(
                display_name=farm.normalized_location or farm.location_text or "Confirmed farm",
                latitude=farm.latitude,
                longitude=farm.longitude,
                provider="stored-farm-profile",
            )
            if farm.latitude is not None and farm.longitude is not None
            else None
        )
        return ConversationContext(
            conversation_id=conversation.id,
            user_id=conversation.user_id,
            farm_id=conversation.farm_id,
            intake=intake,
            summary=latest_summary.summary if latest_summary is not None else None,
            confirmed_location=confirmed_location,
            long_term_memory_enabled=memory_enabled,
        )

    async def persist_waiting(self, state: AgriSenseState) -> None:
        await self._persist_profile_and_messages(state, completed=False)

    async def persist_completed(self, state: AgriSenseState) -> None:
        try:
            await self._persist_profile_and_messages(state, completed=True)
            if not all(
                key in state
                for key in (
                    "weather_result",
                    "crop_ranking_result",
                    "calendar_result",
                    "finance_result",
                    "selected_crop_id",
                )
            ):
                raise ValueError("Completed Tier 0 state is missing deterministic results.")
            await self._persist_domain_results(state)
        except Exception:
            await self._session.rollback()
            raise

    async def mark_failed(self, conversation_id: UUID) -> None:
        conversation = await self._session.get(Conversation, conversation_id)
        if conversation is None:
            return
        conversation.status = "failed"
        conversation.current_stage = "failed"
        conversation.last_activity_at = datetime.now(UTC)
        await self._session.commit()

    async def _persist_profile_and_messages(
        self,
        state: AgriSenseState,
        *,
        completed: bool,
    ) -> None:
        conversation_id = UUID(state["conversation_id"])
        user_id = UUID(state["user_id"])
        farm_id = UUID(state["farm_id"])
        conversation = await self._session.get(Conversation, conversation_id)
        farm = await self._session.get(Farm, farm_id)
        user = await self._session.get(User, user_id)
        if conversation is None or farm is None or user is None:
            raise LookupError("Conversation context not found")
        memory_enabled = long_term_memory_enabled(user.external_subject)
        intake = FarmerIntake.model_validate(state["intake"])
        profile = await self._session.scalar(
            select(FarmProfile).where(FarmProfile.farm_id == farm_id)
        )
        if profile is None:
            profile = FarmProfile(id=uuid4(), farm_id=farm_id)
            self._session.add(profile)
        farm.location_text = intake.location
        profile.farm_size_value = intake.farm_size.value if intake.farm_size else None
        profile.farm_size_unit = intake.farm_size.unit.value if intake.farm_size else None
        profile.soil_type = intake.soil_type
        profile.water_availability = intake.water_availability
        profile.budget_bdt = intake.budget
        profile.target_season = intake.target_season
        profile.preferred_language = state.get("language")
        profile.confirmed_at = datetime.now(UTC) if not state.get("missing_fields") else None

        location_data = state.get("confirmed_location")
        if location_data:
            location = ConfirmedLocation.model_validate(location_data)
            farm.normalized_location = location.display_name
            farm.latitude = location.latitude
            farm.longitude = location.longitude
            farm.timezone = "Asia/Dhaka"

        conversation.status = "completed" if completed else "waiting_for_input"
        conversation.current_stage = (
            "completed" if completed else state.get("current_stage", "intake")
        )
        conversation.last_activity_at = datetime.now(UTC)
        existing_user_message = await self._session.scalar(
            select(Message.id).where(
                Message.conversation_id == conversation_id,
                Message.role == "user",
                Message.structured_content["agent_run_id"].astext == state["run_id"],
            )
        )
        if existing_user_message is None:
            self._session.add(
                Message(
                    id=uuid4(),
                    conversation_id=conversation_id,
                    role="user",
                    content=state.get("message", ""),
                    language=state.get("language", "en"),
                    structured_content={
                        "agent_run_id": state["run_id"],
                        "intake": intake.model_dump(mode="json"),
                    },
                )
            )
        final_response = state.get("final_response", {})
        existing_assistant_message = await self._session.scalar(
            select(Message.id).where(
                Message.conversation_id == conversation_id,
                Message.role == "assistant",
                Message.structured_content["agent_run_id"].astext == state["run_id"],
            )
        )
        if final_response and existing_assistant_message is None:
            self._session.add(
                Message(
                    id=uuid4(),
                    conversation_id=conversation_id,
                    role="assistant",
                    content=str(final_response.get("message", "")),
                    language=state.get("language", "en"),
                    structured_content={
                        "agent_run_id": state["run_id"],
                        **final_response,
                    },
                )
            )

        if memory_enabled:
            for key, value in intake.model_dump(mode="json").items():
                if value is None:
                    continue
                await self._memory.upsert_confirmed_fact(
                    user_id=user_id,
                    farm_id=farm_id,
                    key=key,
                    value={"value": value},
                    value_text=str(value),
                )
        if completed and memory_enabled:
            await self._memory.upsert_confirmed_fact(
                user_id=user_id,
                farm_id=farm_id,
                key="selected_crop_id",
                value={"value": state["selected_crop_id"]},
                value_text=str(state["selected_crop_id"]),
            )
            await self._memory.save_summary(
                conversation_id=conversation_id,
                summary=str(final_response.get("message", ""))[:3000],
            )
        await self._session.commit()

    async def _persist_domain_results(self, state: AgriSenseState) -> None:
        run_id = UUID(state["run_id"])
        existing = await self._session.scalar(
            select(CropRecommendation.id).where(CropRecommendation.agent_run_id == run_id)
        )
        if existing is not None:
            return
        conversation_id = UUID(state["conversation_id"])
        farm_id = UUID(state["farm_id"])
        weather = WeatherResult.model_validate(state["weather_result"])
        ranking = CropRankingResponse.model_validate(state["crop_ranking_result"])
        calendar = CalendarResult.model_validate(state["calendar_result"])
        finance = FinancialProjectionResult.model_validate(state["finance_result"])

        daily_dates = [date.fromisoformat(item.date) for item in weather.daily.items]
        if not daily_dates:
            raise ValueError("Weather result contains no daily dates.")
        snapshot = WeatherSnapshot(
            id=uuid4(),
            farm_id=farm_id,
            conversation_id=conversation_id,
            provider=weather.provider_meta.provider,
            latitude=Decimal(str(weather.latitude)),
            longitude=Decimal(str(weather.longitude)),
            timezone=weather.timezone,
            date_from=min(daily_dates),
            date_to=max(daily_dates),
            requested_variables=[
                "temperature_2m",
                "rain_sum",
                "wind_speed_10m",
            ],
            units={
                "current": weather.current.units,
                "daily": weather.daily.units,
            },
            raw_response=weather.model_dump(mode="json"),
            retrieved_at=weather.retrieved_at,
            attribution=weather.attribution,
        )
        self._session.add(snapshot)
        await self._session.flush()

        recommendation_by_crop: dict[str, CropRecommendation] = {}
        for candidate in ranking.ranked_crops:
            yield_per_acre = candidate.expected_yield_kg / finance.normalized_area_acres
            recommendation = CropRecommendation(
                id=uuid4(),
                conversation_id=conversation_id,
                farm_id=farm_id,
                agent_run_id=run_id,
                weather_snapshot_id=snapshot.id,
                rank=candidate.rank,
                crop_code=candidate.crop_id,
                crop_name=candidate.crop,
                total_score=candidate.suitability_score,
                suitability="eligible",
                water_need=f"{candidate.water_need_mm} mm",
                risk_level=candidate.risk_level,
                expected_yield_low_kg_per_acre=yield_per_acre,
                expected_yield_high_kg_per_acre=yield_per_acre,
                rough_cost_bdt=candidate.estimated_cost_bdt,
                rough_revenue_bdt=(candidate.estimated_cost_bdt + candidate.estimated_profit_bdt),
                rough_profit_bdt=candidate.estimated_profit_bdt,
                score_components=candidate.score_breakdown.model_dump(mode="json"),
                reasons=[{"assumption": value} for value in candidate.assumptions],
                source_chunk_ids=candidate.source_ids,
            )
            recommendation_by_crop[candidate.crop_id] = recommendation
            self._session.add(recommendation)
        await self._session.flush()

        selected = recommendation_by_crop[str(state["selected_crop_id"])]
        sowing_window_start, sowing_window_end = _anchored_planting_window(
            calendar.planting_window_start,
            calendar.planting_window_end,
            calendar.planting_date,
        )
        plan = SeasonPlan(
            id=uuid4(),
            conversation_id=conversation_id,
            farm_id=farm_id,
            recommendation_id=selected.id,
            weather_snapshot_id=snapshot.id,
            crop_code=calendar.crop_id,
            crop_name=calendar.crop,
            status="active",
            sowing_window_start=sowing_window_start,
            sowing_window_end=sowing_window_end,
            chosen_sowing_date=calendar.planting_date,
            estimated_harvest_date=calendar.harvest_date,
            source_chunk_ids=calendar.source_ids,
        )
        self._session.add(plan)
        await self._session.flush()
        for activity in calendar.activities:
            self._session.add(
                SeasonActivity(
                    id=uuid4(),
                    season_plan_id=plan.id,
                    sequence=activity.sequence,
                    activity_type=activity.activity_type.value,
                    title=activity.title,
                    description="; ".join(activity.assumptions) or activity.title,
                    scheduled_start=activity.scheduled_date,
                    scheduled_end=activity.scheduled_date,
                    quantity=activity.quantity,
                    unit=activity.unit,
                    dependencies=[],
                    weather_constraints={
                        "affected": activity.weather_affected,
                        "risk_codes": [code.value for code in activity.weather_risk_codes],
                        "timing_window": activity.timing_window,
                    },
                    source_chunk_ids=activity.source_ids,
                    status="planned",
                )
            )

        projection = FinancialProjection(
            id=uuid4(),
            season_plan_id=plan.id,
            conversation_id=conversation_id,
            farm_id=farm_id,
            projection_version=1,
            currency="BDT",
            area_acres=finance.normalized_area_acres,
            inputs={
                "crop_id": finance.crop_id,
                "selling_price_bdt_per_kg": str(finance.selling_price_bdt_per_kg),
                "yield_kg_per_acre": str(finance.expected_yield_kg_per_acre),
            },
            line_items=[item.model_dump(mode="json") for item in finance.line_items],
            subtotals_by_category={"structured_total": str(finance.subtotal_bdt)},
            input_price_ids=finance.source_ids,
            subtotal_bdt=finance.subtotal_bdt,
            contingency_bdt=Decimal("0"),
            total_cost_bdt=finance.total_cost_bdt,
            production_kg_low=finance.expected_production_kg,
            production_kg_base=finance.expected_production_kg,
            production_kg_high=finance.expected_production_kg,
            expected_selling_price_bdt_per_kg=finance.selling_price_bdt_per_kg,
            revenue_bdt_low=finance.revenue_bdt,
            revenue_bdt_base=finance.revenue_bdt,
            revenue_bdt_high=finance.revenue_bdt,
            net_profit_bdt_low=finance.net_profit_bdt,
            net_profit_bdt_base=finance.net_profit_bdt,
            net_profit_bdt_high=finance.net_profit_bdt,
            roi_percent_low=finance.roi_percent,
            roi_percent_base=finance.roi_percent,
            roi_percent_high=finance.roi_percent,
            break_even_price_bdt_per_kg=finance.break_even_price_bdt_per_kg,
            break_even_yield_kg=finance.break_even_yield_total_kg,
            formulas={
                "revenue": "expected_production_kg * selling_price_bdt_per_kg",
                "net_profit": "revenue_bdt - total_cost_bdt",
                "roi": "net_profit_bdt / total_cost_bdt * 100",
            },
            formula_version=finance.formula_version,
            warnings=finance.assumptions,
        )
        self._session.add(projection)
        await self._session.commit()


def _anchored_planting_window(
    start_month_day: str,
    end_month_day: str,
    planting_date: date | None,
) -> tuple[date | None, date | None]:
    """Anchor a sourced month/day window only when its year is farmer-confirmed."""
    if planting_date is None:
        return None, None

    start_month, start_day = (int(part) for part in start_month_day.split("-", 1))
    end_month, end_day = (int(part) for part in end_month_day.split("-", 1))
    crosses_year = (end_month, end_day) < (start_month, start_day)
    for start_year in (
        planting_date.year - 1,
        planting_date.year,
        planting_date.year + 1,
    ):
        start = date(start_year, start_month, start_day)
        end = date(start_year + int(crosses_year), end_month, end_day)
        if start <= planting_date <= end:
            return start, end
    return None, None


class InMemoryConversationContextRepository:
    def __init__(self, context: ConversationContext) -> None:
        self.context = context
        self.waiting_states: list[AgriSenseState] = []
        self.completed_states: list[AgriSenseState] = []
        self.failed_conversations: list[UUID] = []

    async def load(self, conversation_id: UUID) -> ConversationContext:
        if conversation_id != self.context.conversation_id:
            raise LookupError("Conversation not found")
        return self.context

    async def persist_waiting(self, state: AgriSenseState) -> None:
        self.waiting_states.append(cast(AgriSenseState, dict(state)))

    async def persist_completed(self, state: AgriSenseState) -> None:
        self.completed_states.append(cast(AgriSenseState, dict(state)))

    async def mark_failed(self, conversation_id: UUID) -> None:
        self.failed_conversations.append(conversation_id)
