from __future__ import annotations

import os
from typing import Any
from uuid import uuid4

import pytest
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from sqlalchemy import delete, func, select
from sqlalchemy.engine import make_url

from agrisense_api.agent.checkpoint import (
    postgres_checkpoint_connection_string,
    setup_postgres_checkpointer,
)
from agrisense_api.agent.context import SqlConversationContextRepository
from agrisense_api.agent.model_routing import ModelRouter
from agrisense_api.agent.workflow import Tier0Workflow
from agrisense_api.core.config import Settings
from agrisense_api.db.models.entities import (
    AgentStep,
    Conversation,
    CropRecommendation,
    Farm,
    FinancialProjection,
    SeasonPlan,
    User,
)
from agrisense_api.db.session import DatabaseManager
from agrisense_api.schemas.agent import AgentRunStatus, ProgressEvent
from agrisense_api.tracing.repository import SqlTraceRepository
from tests.support.tier0 import ScriptedModelProvider, Tier0TestServices


@pytest.mark.integration
async def test_tier0_results_and_trace_persist_on_neon_development() -> None:
    runtime_url = os.getenv("DATABASE_URL")
    direct_url = os.getenv("DATABASE_URL_DIRECT")
    if not runtime_url or not direct_url:
        pytest.skip("Neon development URLs are not configured")
    if not all(
        (make_url(value).host or "").lower().endswith(".neon.tech")
        for value in (runtime_url, direct_url)
    ):
        pytest.skip("Tier 0 persistence test is restricted to approved Neon targets")

    settings = Settings(app_env="development")
    await setup_postgres_checkpointer(settings)
    assert settings.database_url is not None
    database = DatabaseManager(settings)
    user_id, farm_id, conversation_id = uuid4(), uuid4(), uuid4()
    events: list[ProgressEvent] = []

    async def emit(event: ProgressEvent) -> None:
        events.append(event)

    try:
        async with database.session() as session:
            session.add(
                User(
                    id=user_id,
                    external_subject=f"tier0-persistence-test-{user_id}",
                )
            )
            await session.flush()
            session.add(Farm(id=farm_id, user_id=user_id, name="Tier 0 test farm"))
            await session.flush()
            session.add(
                Conversation(
                    id=conversation_id,
                    user_id=user_id,
                    farm_id=farm_id,
                )
            )
            await session.commit()

            trace = SqlTraceRepository(session)
            run = await trace.create_run(
                conversation_id=conversation_id,
                safe_input={"integration_test": True},
                request_id=None,
            )
            context = SqlConversationContextRepository(session)
            services = Tier0TestServices()
            provider = ScriptedModelProvider("integration")
            models = ModelRouter(
                providers={"integration": provider},
                intake_provider="integration",
                final_provider="integration",
                fallback_provider="integration",
                timeout_seconds=1,
                max_attempts=1,
            )
            initial_state: dict[str, Any] = {
                "conversation_id": str(conversation_id),
                "run_id": str(run.id),
                "message": "Recommend a crop.",
                "language": "en",
                "planting_date": "2026-11-15",
                "confirmed_location": {
                    "display_name": "Rangpur, Bangladesh",
                    "latitude": "25.7439",
                    "longitude": "89.2752",
                    "provider": "farmer-confirmed",
                },
                "intake": {
                    "location": "Rangpur",
                    "farm_size": {"value": "2", "unit": "acre"},
                    "soil_type": "loam",
                    "water_availability": "reliable tube well",
                    "budget": "75000",
                    "target_season": "Rabi",
                },
            }
            async with AsyncPostgresSaver.from_conn_string(
                postgres_checkpoint_connection_string(settings.database_url)
            ) as saver:
                workflow = Tier0Workflow(
                    run_id=run.id,
                    repository=trace,
                    context_repository=context,
                    services=services,
                    models=models,
                    checkpointer=saver,
                    emit=emit,
                    rag_min_similarity=0.35,
                )
                waiting = await workflow.execute(initial_state)  # type: ignore[arg-type]
                crop_id = waiting["crop_ranking_result"]["ranked_crops"][0]["crop_id"]
                resumed = Tier0Workflow(
                    run_id=run.id,
                    repository=trace,
                    context_repository=context,
                    services=services,
                    models=models,
                    checkpointer=saver,
                    emit=emit,
                    rag_min_similarity=0.35,
                )
                final = await resumed.execute(resume={"crop_id": crop_id})
                await saver.adelete_thread(str(conversation_id))

            persisted_run = await trace.get_run(run.id)
            step_count = await session.scalar(
                select(func.count()).select_from(AgentStep).where(AgentStep.agent_run_id == run.id)
            )
            recommendation_count = await session.scalar(
                select(func.count())
                .select_from(CropRecommendation)
                .where(CropRecommendation.agent_run_id == run.id)
            )
            plan_count = await session.scalar(
                select(func.count())
                .select_from(SeasonPlan)
                .where(SeasonPlan.conversation_id == conversation_id)
            )
            projection_count = await session.scalar(
                select(func.count())
                .select_from(FinancialProjection)
                .where(FinancialProjection.conversation_id == conversation_id)
            )

        assert persisted_run is not None
        assert persisted_run.status is AgentRunStatus.COMPLETED
        assert final["current_stage"] == "completed"
        assert step_count is not None and step_count >= 18
        assert recommendation_count == 3
        assert plan_count == 1
        assert projection_count == 1
    finally:
        async with database.session() as cleanup:
            await cleanup.execute(delete(User).where(User.id == user_id))
            await cleanup.commit()
        await database.dispose()
