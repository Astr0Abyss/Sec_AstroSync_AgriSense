from decimal import Decimal

import pytest

from agrisense_api.agent.intake import build_targeted_follow_up, detect_missing_fields
from agrisense_api.agent.model_routing import IntakeExtraction
from agrisense_api.agent.workflow import (
    _analyze_season_mentions,
    _apply_positive_season,
    _merge_extracted_intake,
)
from agrisense_api.schemas.intake import (
    FarmerIntake,
    FarmSize,
    FarmSizeUnit,
    TargetSeason,
)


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


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("I want winter crops", TargetSeason.RABI),
        ("Aus is my preferred season", TargetSeason.KHARIF_1),
        ("I want Aman crops during monsoon", TargetSeason.KHARIF_2),
        ("Not winter, I want Aman", TargetSeason.KHARIF_2),
    ],
)
def test_season_analyzer_uses_positive_aliases(
    message: str,
    expected: TargetSeason,
) -> None:
    analysis = _analyze_season_mentions(message)

    assert analysis.positive_season is expected


@pytest.mark.parametrize(
    "message",
    [
        "I do not want winter crops",
        "I don't want Aman",
        "I dont want rainy season crops",
        "Avoid Aus crops",
        "No Rabi crops",
        "Never Boro crops",
        "Exclude Kharif 1 crops",
        "Excluding monsoon crops",
        "Grow crops without the dry season",
    ],
)
def test_season_analyzer_rejects_negated_only_mentions(message: str) -> None:
    analysis = _analyze_season_mentions(message)

    assert analysis.positive_season is None
    assert analysis.has_negated_season


def test_confirmed_season_is_not_overwritten() -> None:
    current = FarmerIntake(target_season=TargetSeason.KHARIF_1)
    analysis = _analyze_season_mentions("I want winter crops")

    merged = _apply_positive_season(current, analysis.positive_season)

    assert merged.target_season is TargetSeason.KHARIF_1


def test_model_season_is_blocked_for_negated_only_message() -> None:
    extraction = IntakeExtraction(
        intake=FarmerIntake(target_season=TargetSeason.KHARIF_2),
        explicit_fields=["target_season"],
    )

    merged = _merge_extracted_intake(
        FarmerIntake(),
        extraction,
        block_target_season=True,
    )

    assert merged.target_season is None


def test_negated_season_preserves_other_explicit_model_fields() -> None:
    extraction = IntakeExtraction(
        intake=FarmerIntake(
            location="Rangpur",
            soil_type="loam",
            water_availability="reliable",
            budget=Decimal("300000"),
            target_season=TargetSeason.KHARIF_2,
        ),
        explicit_fields=[
            "location",
            "soil_type",
            "water_availability",
            "budget",
            "target_season",
        ],
    )

    merged = _merge_extracted_intake(
        FarmerIntake(),
        extraction,
        block_target_season=True,
    )

    assert merged.location == "Rangpur"
    assert merged.soil_type == "loam"
    assert merged.water_availability == "reliable"
    assert merged.budget == Decimal("300000")
    assert merged.target_season is None
