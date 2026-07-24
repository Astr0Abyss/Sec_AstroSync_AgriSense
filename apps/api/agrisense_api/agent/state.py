from __future__ import annotations

from typing import Any, TypedDict

from agrisense_api.schemas.intake import RequiredIntakeField


class AgriSenseState(TypedDict, total=False):
    """Serializable state persisted by LangGraph under the conversation thread."""

    conversation_id: str
    user_id: str
    farm_id: str
    run_id: str
    message: str
    language: str
    intake: dict[str, Any]
    reply_to_field: RequiredIntakeField | None
    intake_warning: str | None
    memory_summary: str | None
    missing_fields: list[str]
    follow_up_question: str | None
    confirmed_location: dict[str, Any]
    location_candidates: list[dict[str, Any]]
    weather_result: dict[str, Any]
    weather_observation: dict[str, Any]
    rag_evidence: list[dict[str, Any]]
    rag_confident: bool
    crop_ranking_result: dict[str, Any]
    selected_crop_id: str | None
    selected_crop_evidence: list[dict[str, Any]]
    planting_date: str | None
    calendar_result: dict[str, Any]
    finance_result: dict[str, Any]
    model_calls: list[dict[str, Any]]
    data_origins: dict[str, str]
    pending_input: dict[str, Any] | None
    current_stage: str
    final_response: dict[str, Any]
    errors: list[dict[str, Any]]
