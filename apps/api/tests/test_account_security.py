from __future__ import annotations

import pytest
from pydantic import ValidationError

from agrisense_api.agent.workflow import _merge_constrained_reply, _merge_explicit_season
from agrisense_api.auth.security import (
    hash_password,
    hash_session_token,
    issue_session_token,
    normalize_bd_mobile,
    verify_password,
)
from agrisense_api.schemas.account import SignUpRequest
from agrisense_api.schemas.intake import FarmerIntake


@pytest.mark.parametrize(
    ("phone", "expected", "operator"),
    [
        ("01812345678", "+8801812345678", "robi"),
        ("+880 16 1234 5678", "+8801612345678", "airtel"),
    ],
)
def test_robi_airtel_numbers_are_normalized(
    phone: str,
    expected: str,
    operator: str,
) -> None:
    normalized, actual_operator = normalize_bd_mobile(phone)
    assert normalized == expected
    assert actual_operator.value == operator


def test_other_mobile_operator_is_rejected() -> None:
    with pytest.raises(ValueError, match="Only Robi"):
        normalize_bd_mobile("01712345678")


def test_password_and_session_tokens_are_not_stored_as_plaintext() -> None:
    password_hash, salt = hash_password("strong-password")
    assert "strong-password" not in password_hash
    assert verify_password("strong-password", password_hash, salt)
    assert not verify_password("wrong-password", password_hash, salt)

    token, token_hash = issue_session_token()
    assert token != token_hash
    assert hash_session_token(token) == token_hash


def test_signup_accepts_close_categorical_spelling_and_rejects_unknown_value() -> None:
    payload = {
        "display_name": "Test Farmer",
        "phone": "01812345678",
        "password": "strong-password",
        "location": "Mithapukur, Rangpur",
        "farm_size_value": "2",
        "farm_size_unit": "acre",
        "soil_type": "clay lom",
        "water_availability": "relibale",
        "budget_bdt": "90000",
        "target_season": "Rabby",
    }
    signup = SignUpRequest.model_validate(payload)
    assert signup.soil_type.value == "clay loam"
    assert signup.water_availability.value == "reliable"
    assert signup.target_season.value == "Rabi"

    payload["target_season"] = "summer forever"
    with pytest.raises(ValidationError):
        SignUpRequest.model_validate(payload)


def test_invalid_categorical_reply_remains_missing_for_follow_up_loop() -> None:
    intake = FarmerIntake(location="Rangpur")
    invalid = _merge_constrained_reply(intake, "target_season", "summer forever")
    assert invalid is not None
    unchanged, warning = invalid
    assert unchanged.target_season is None
    assert warning == "Use one of these target seasons: Rabi, Kharif 1, or Kharif 2."

    corrected = _merge_constrained_reply(intake, "target_season", "Rabby")
    assert corrected is not None
    accepted, warning = corrected
    assert accepted.target_season is not None
    assert accepted.target_season.value == "Rabi"
    assert warning is None


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("I want a winter crop.", "Rabi"),
        ("Planning Aus cultivation.", "Kharif 1"),
        ("My Aman crop should suit the monsoon.", "Kharif 2"),
    ],
)
def test_explicit_farmer_season_aliases_are_preserved(
    message: str,
    expected: str,
) -> None:
    intake = _merge_explicit_season(FarmerIntake(), message)

    assert intake.target_season is not None
    assert intake.target_season.value == expected
