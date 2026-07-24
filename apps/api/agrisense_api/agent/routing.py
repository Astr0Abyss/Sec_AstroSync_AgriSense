from __future__ import annotations

import re
from enum import StrEnum


class AgentIntent(StrEnum):
    CONTINUE_INTAKE = "continue_intake"
    RECOMMENDATIONS = "recommendations"
    CROP_SELECTION = "crop_selection"
    SEASON_PLAN = "season_plan"
    FOLLOW_UP = "follow_up"


_SELECTION = re.compile(r"\b(?:choose|chose|select|selected|pick)\b", re.IGNORECASE)
_PLAN = re.compile(r"\b(?:calendar|schedule|season plan|planting plan)\b", re.IGNORECASE)
_RECOMMEND = re.compile(
    r"\b(?:recommend|recommendation|which crop|what crop|crop options?)\b",
    re.IGNORECASE,
)


def route_intent(message: str, missing_fields: list[str]) -> AgentIntent:
    """Resolve known intents deterministically; unresolved text remains a follow-up."""
    if missing_fields:
        return AgentIntent.CONTINUE_INTAKE
    if _SELECTION.search(message):
        return AgentIntent.CROP_SELECTION
    if _PLAN.search(message):
        return AgentIntent.SEASON_PLAN
    if _RECOMMEND.search(message):
        return AgentIntent.RECOMMENDATIONS
    return AgentIntent.FOLLOW_UP
