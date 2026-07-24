from decimal import Decimal

from agrisense_api.agent.intake import build_targeted_follow_up, detect_missing_fields
from agrisense_api.schemas.intake import FarmerIntake, FarmSize, FarmSizeUnit


def test_missing_field_detection_uses_official_order() -> None:
    intake = FarmerIntake(location="Rangpur", soil_type="loam")

    assert detect_missing_fields(intake) == [
        "farm_size",
        "water_availability",
        "budget",
        "target_season",
    ]


def test_follow_up_asks_only_for_highest_priority_missing_field() -> None:
    intake = FarmerIntake(
        location="Rangpur",
        farm_size=FarmSize(value=Decimal("2"), unit=FarmSizeUnit.ACRE),
        soil_type="loam",
        water_availability="shallow tube well",
        target_season="Rabi",
    )
    missing = detect_missing_fields(intake)
    question = build_targeted_follow_up(missing)

    assert missing == ["budget"]
    assert question == ("What budget in BDT do you have (for example, 75,000 or one lakh)?")
    assert question is not None
    assert "location" not in question.lower()


def test_complete_intake_has_no_missing_fields() -> None:
    intake = FarmerIntake(
        location="Rangpur",
        farm_size=FarmSize(value=Decimal("2"), unit=FarmSizeUnit.ACRE),
        soil_type="loam",
        water_availability="shallow tube well",
        budget=Decimal("75000"),
        target_season="Rabi",
    )

    assert detect_missing_fields(intake) == []


def test_blank_required_string_is_missing() -> None:
    intake = FarmerIntake(location="   ")

    assert detect_missing_fields(intake)[0] == "location"


def test_budget_accepts_explicit_bdt_currency_words() -> None:
    intake = FarmerIntake(budget="BDT 300,000")  # type: ignore[arg-type]

    assert intake.budget == Decimal("300000")
