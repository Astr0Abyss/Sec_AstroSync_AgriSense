from __future__ import annotations

from typing import Any, TypedDict


class AgriSenseState(TypedDict, total=False):
    conversation_id: str
    message: str
    language: str
    intake: dict[str, Any]
    missing_fields: list[str]
    intent: str
    follow_up_question: str | None
    weather_result: dict[str, Any]
    crop_ranking_result: dict[str, Any]
    calendar_result: dict[str, Any]
    finance_result: dict[str, Any]
    final_response: dict[str, Any]
