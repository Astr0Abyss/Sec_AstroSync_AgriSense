"""Local-only Tier 0 browser harness.

External HTTP and model providers are deterministic test doubles. The crop,
finance, and calendar engines and every public API/SSE boundary remain real.
This module is never imported by the production application.
"""

from __future__ import annotations

from typing import Any, cast
from uuid import UUID

from langgraph.checkpoint.memory import InMemorySaver

from agrisense_api.agent.checkpoint import get_graph_checkpointer
from agrisense_api.agent.context import ConversationContext
from agrisense_api.agent.model_routing import ModelRouter
from agrisense_api.api.routes.agent import (
    get_agent_services,
    get_context_repository,
    get_model_router,
)
from agrisense_api.core.config import Settings
from agrisense_api.db.models.entities import Conversation
from agrisense_api.db.session import get_db_session
from agrisense_api.main import create_app
from agrisense_api.schemas.intake import FarmerIntake
from agrisense_api.tracing.repository import get_trace_repository
from tests.support.tier0 import ScriptedModelProvider, Tier0TestServices
from tests.support.tracing import MemoryTraceRepository


class DemoSession:
    def __init__(self, contexts: DemoContextRepository) -> None:
        self._contexts = contexts

    def add(self, model: Any) -> None:
        del model

    async def flush(self) -> None:
        return None

    def add_all(self, models: list[Any]) -> None:
        conversation = next(model for model in models if isinstance(model, Conversation))
        self._contexts.add(
            ConversationContext(
                conversation_id=conversation.id,
                user_id=conversation.user_id,
                farm_id=conversation.farm_id,
                intake=FarmerIntake(),
            )
        )

    async def commit(self) -> None:
        return None


class DemoContextRepository:
    def __init__(self) -> None:
        self.contexts: dict[UUID, ConversationContext] = {}
        self.waiting_states: list[dict[str, Any]] = []
        self.completed_states: list[dict[str, Any]] = []

    def add(self, context: ConversationContext) -> None:
        self.contexts[context.conversation_id] = context

    async def load(self, conversation_id: UUID) -> ConversationContext:
        try:
            return self.contexts[conversation_id]
        except KeyError:
            raise LookupError("Conversation not found") from None

    async def persist_waiting(self, state: dict[str, Any]) -> None:
        self.waiting_states.append(dict(state))

    async def persist_completed(self, state: dict[str, Any]) -> None:
        self.completed_states.append(dict(state))

    async def mark_failed(self, conversation_id: UUID) -> None:
        del conversation_id


def build_demo_app():
    context = DemoContextRepository()
    trace = MemoryTraceRepository()
    services = Tier0TestServices(ambiguous_location=True)
    provider = ScriptedModelProvider("local-demo")
    models = ModelRouter(
        providers={"local-demo": provider},
        intake_provider="local-demo",
        final_provider="local-demo",
        fallback_provider="local-demo",
        timeout_seconds=1,
        max_attempts=1,
    )
    checkpointer = InMemorySaver()
    application = create_app(
        Settings(
            app_env="test",
            cors_origins="http://localhost:3000,http://127.0.0.1:3000",
            database_url=None,
            database_url_direct=None,
        )
    )
    application.dependency_overrides[get_db_session] = lambda: DemoSession(context)
    application.dependency_overrides[get_trace_repository] = lambda: trace
    application.dependency_overrides[get_context_repository] = lambda: cast(Any, context)
    application.dependency_overrides[get_agent_services] = lambda: services
    application.dependency_overrides[get_model_router] = lambda: models
    application.dependency_overrides[get_graph_checkpointer] = lambda: checkpointer
    application.state.demo_context = context
    application.state.demo_services = services
    return application


app = build_demo_app()
