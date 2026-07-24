from __future__ import annotations

import pytest
from pydantic import ValidationError

from agrisense_api.schemas.intake import (
    FarmerIntake,
    TargetSeason,
    season_matches,
)


@pytest.mark.parametrize(
    ("farmer_wording", "expected"),
    [
        ("Rabi season 2026", TargetSeason.RABI),
        ("winter / Boro", TargetSeason.RABI),
        ("Kharif-I", TargetSeason.KHARIF_1),
        ("Aus pre-monsoon", TargetSeason.KHARIF_1),
        ("Kharif-II", TargetSeason.KHARIF_2),
        ("Aman monsoon", TargetSeason.KHARIF_2),
    ],
)
def test_common_season_aliases_are_canonicalized(
    farmer_wording: str,
    expected: TargetSeason,
) -> None:
    intake = FarmerIntake(target_season=farmer_wording)

    assert intake.target_season is expected
    assert intake.model_dump(mode="json")["target_season"] == expected.value


def test_unknown_season_is_rejected_with_supported_choices() -> None:
    with pytest.raises(ValidationError, match="Rabi, Kharif 1, or Kharif 2"):
        FarmerIntake(target_season="whenever crops grow best")


def test_combined_structured_season_matches_each_supported_component() -> None:
    assert season_matches("Rabi / Kharif 1", TargetSeason.RABI)
    assert season_matches("Rabi / Kharif 1", TargetSeason.KHARIF_1)
    assert not season_matches("Rabi / Kharif 1", TargetSeason.KHARIF_2)
