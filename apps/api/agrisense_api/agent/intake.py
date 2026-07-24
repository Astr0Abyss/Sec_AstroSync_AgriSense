from __future__ import annotations

from agrisense_api.schemas.intake import REQUIRED_INTAKE_FIELDS, FarmerIntake

_FOLLOW_UP_QUESTIONS: dict[str, str] = {
    "location": (
        "Which upazila and district is your farm in? For example: Mymensingh Sadar, Mymensingh."
    ),
    "farm_size": "What is your farm size and unit (for example, 2 acres)?",
    "soil_type": (
        "What soil type does the farm have—for example, clay loam, sandy loam, or silty?"
    ),
    "water_availability": (
        "Is water reliable, moderate, limited, or rain-fed? "
        "You can also name the irrigation source."
    ),
    "budget": "What budget in BDT do you have (for example, 75,000 or one lakh)?",
    "target_season": (
        "Which season are you targeting: Rabi, Kharif 1, or Kharif 2? "
        "Rabi currently has at least three fully structured crop choices."
    ),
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
