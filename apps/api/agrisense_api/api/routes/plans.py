from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agrisense_api.auth.dependencies import require_account
from agrisense_api.core.errors import APIError
from agrisense_api.db.models.entities import (
    AgentRun,
    Farm,
    FarmProfile,
    FinancialProjection,
    SeasonActivity,
    SeasonPlan,
    User,
    UserSession,
)
from agrisense_api.db.session import get_db_session
from agrisense_api.schemas.plan import (
    SavedPlanActivity,
    SavedPlanDetail,
    SavedPlanFinance,
    SavedPlanList,
    SavedPlanSummary,
)

router = APIRouter(prefix="/plans", tags=["plans"])
SessionDependency = Annotated[AsyncSession, Depends(get_db_session)]
AccountDependency = Annotated[
    tuple[User, Farm, FarmProfile, UserSession],
    Depends(require_account),
]


def _calendar_metadata(
    safe_output: dict[str, object],
) -> tuple[dict[int, str], str | None, str | None, str | None]:
    raw_plan = safe_output.get("season_plan")
    if not isinstance(raw_plan, dict):
        return {}, None, None, None

    timing_windows: dict[int, str] = {}
    raw_activities = raw_plan.get("activities")
    if isinstance(raw_activities, list):
        for item in raw_activities:
            if not isinstance(item, dict):
                continue
            sequence = item.get("sequence")
            timing_window = item.get("timing_window")
            if isinstance(sequence, int) and isinstance(timing_window, str) and timing_window:
                timing_windows[sequence] = timing_window

    def optional_text(key: str) -> str | None:
        value = raw_plan.get(key)
        return value if isinstance(value, str) and value else None

    return (
        timing_windows,
        optional_text("planting_window_start"),
        optional_text("planting_window_end"),
        optional_text("planning_basis"),
    )


def _summary(plan: SeasonPlan, projection: FinancialProjection) -> SavedPlanSummary:
    return SavedPlanSummary(
        plan_id=plan.id,
        conversation_id=plan.conversation_id,
        crop_id=plan.crop_code,
        crop=plan.crop_name,
        status=plan.status,
        planting_date=plan.chosen_sowing_date,
        harvest_date=plan.estimated_harvest_date,
        total_cost_bdt=projection.total_cost_bdt,
        net_profit_bdt=projection.net_profit_bdt_base,
        roi_percent=projection.roi_percent_base,
        created_at=plan.created_at,
    )


@router.get("", response_model=SavedPlanList)
async def list_saved_plans(
    session: SessionDependency,
    account: AccountDependency,
) -> SavedPlanList:
    """Return only plans owned by the signed-in farmer's farm."""

    _, farm, _, _ = account
    result = await session.execute(
        select(SeasonPlan, FinancialProjection)
        .join(FinancialProjection, FinancialProjection.season_plan_id == SeasonPlan.id)
        .where(SeasonPlan.farm_id == farm.id)
        .order_by(SeasonPlan.created_at.desc(), FinancialProjection.projection_version.desc())
        .limit(100)
    )
    plans: list[SavedPlanSummary] = []
    seen: set[UUID] = set()
    for plan, projection in result.all():
        if plan.id in seen:
            continue
        seen.add(plan.id)
        plans.append(_summary(plan, projection))
    return SavedPlanList(plans=plans)


@router.get("/{plan_id}", response_model=SavedPlanDetail)
async def get_saved_plan(
    plan_id: UUID,
    session: SessionDependency,
    account: AccountDependency,
) -> SavedPlanDetail:
    """Return a complete saved plan after enforcing farm ownership."""

    _, farm, _, _ = account
    plan = await session.scalar(
        select(SeasonPlan).where(SeasonPlan.id == plan_id, SeasonPlan.farm_id == farm.id)
    )
    if plan is None:
        raise APIError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="PLAN_NOT_FOUND",
            message="This saved farm plan was not found.",
        )
    activities = (
        await session.scalars(
            select(SeasonActivity)
            .where(SeasonActivity.season_plan_id == plan.id)
            .order_by(SeasonActivity.sequence.asc())
        )
    ).all()
    projection = await session.scalar(
        select(FinancialProjection)
        .where(FinancialProjection.season_plan_id == plan.id)
        .order_by(FinancialProjection.projection_version.desc())
        .limit(1)
    )
    if projection is None:
        raise APIError(
            status_code=status.HTTP_409_CONFLICT,
            code="PLAN_INCOMPLETE",
            message="The saved plan does not yet have a financial projection.",
        )
    completed_run = await session.scalar(
        select(AgentRun)
        .where(
            AgentRun.conversation_id == plan.conversation_id,
            AgentRun.status == "completed",
        )
        .order_by(AgentRun.completed_at.desc(), AgentRun.created_at.desc())
        .limit(1)
    )
    timing_windows, planting_window_start, planting_window_end, planning_basis = (
        _calendar_metadata(completed_run.safe_output)
        if completed_run is not None
        else ({}, None, None, None)
    )
    summary = _summary(plan, projection)
    return SavedPlanDetail(
        **summary.model_dump(),
        planting_window_start=planting_window_start,
        planting_window_end=planting_window_end,
        planning_basis=planning_basis,
        source_ids=plan.source_chunk_ids,
        activities=[
            SavedPlanActivity(
                sequence=activity.sequence,
                activity_type=activity.activity_type,
                title=activity.title,
                description=activity.description,
                scheduled_date=activity.scheduled_start,
                timing_window=(
                    str(activity.weather_constraints.get("timing_window"))
                    if activity.weather_constraints.get("timing_window")
                    else timing_windows.get(activity.sequence, "Timing requires a planting date")
                ),
                quantity=activity.quantity,
                unit=activity.unit,
                weather_constraints=activity.weather_constraints,
                source_ids=activity.source_chunk_ids,
            )
            for activity in activities
        ],
        finance=SavedPlanFinance(
            area_acres=projection.area_acres,
            line_items=projection.line_items,
            total_cost_bdt=projection.total_cost_bdt,
            expected_production_kg=projection.production_kg_base,
            selling_price_bdt_per_kg=projection.expected_selling_price_bdt_per_kg,
            revenue_bdt=projection.revenue_bdt_base,
            net_profit_bdt=projection.net_profit_bdt_base,
            roi_percent=projection.roi_percent_base,
            break_even_price_bdt_per_kg=projection.break_even_price_bdt_per_kg,
            break_even_yield_kg=projection.break_even_yield_kg,
            assumptions=projection.warnings,
            formula_version=projection.formula_version,
        ),
    )
