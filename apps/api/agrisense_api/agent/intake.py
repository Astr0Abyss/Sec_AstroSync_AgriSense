from __future__ import annotations

from agrisense_api.schemas.intake import REQUIRED_INTAKE_FIELDS, FarmerIntake

_FOLLOW_UP_QUESTIONS: dict[str, str] = {
    "location": "Where is your farm located?",
    "farm_size": "What is your farm size and unit (for example, 2 acres)?",
    "soil_type": "What type of soil does your farm have?",
    "water_availability": "What water or irrigation is available for the farm?",
    "budget": "What budget in BDT do you have for this season?",
    "target_season": "Which growing season are you targeting?",
}


def detect_missing_fields(intake: FarmerIntake) -> list[str]:
    """Return missing required fields in the official priority order."""
    values = intake.model_dump()
    return [field for field in REQUIRED_INTAKE_FIELDS if values[field] is None]


def build_targeted_follow_up(missing_fields: list[str]) -> str | None:
    """Ask one question for the highest-priority missing field only."""
    if not missing_fields:
        return None
    return _FOLLOW_UP_QUESTIONS[missing_fields[0]]
