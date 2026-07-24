from __future__ import annotations

import re
from decimal import Decimal
from difflib import get_close_matches
from enum import StrEnum
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

_BDT_AMOUNT = re.compile(
    r"(?i)^\s*(?:bdt|tk\.?)?\s*(\d+(?:,\d{3})*(?:\.\d+)?)\s*(?:bdt|tk\.?)?\s*$"
)
_NORMALIZED_SEASON = re.compile(r"[^a-z0-9]+")

type RequiredIntakeField = Literal[
    "location",
    "farm_size",
    "soil_type",
    "water_availability",
    "budget",
    "target_season",
]


class FarmSizeUnit(StrEnum):
    ACRE = "acre"
    HECTARE = "hectare"
    BIGHA = "bigha"
    DECIMAL = "decimal"


class TargetSeason(StrEnum):
    RABI = "Rabi"
    KHARIF_1 = "Kharif 1"
    KHARIF_2 = "Kharif 2"


SOIL_TYPE_CHOICES: Final[tuple[str, ...]] = (
    "loam",
    "clay loam",
    "sandy loam",
    "silt loam",
    "clay",
    "silty clay",
    "organic",
    "light clay",
)
WATER_AVAILABILITY_CHOICES: Final[tuple[str, ...]] = (
    "rainfed",
    "limited",
    "moderate",
    "reliable",
)


def _closest_choice(value: str, choices: tuple[str, ...], label: str) -> str:
    normalized = _NORMALIZED_SEASON.sub(" ", value.casefold()).strip()
    matches = get_close_matches(normalized, choices, n=1, cutoff=0.72)
    if matches:
        return matches[0]
    formatted = ", ".join(choices[:-1]) + f", or {choices[-1]}"
    raise ValueError(f"Available {label} values are {formatted}. Please choose one.")


def normalize_soil_type(value: str) -> str:
    return _closest_choice(value, SOIL_TYPE_CHOICES, "soil type")


def normalize_water_availability(value: str) -> str:
    normalized = _NORMALIZED_SEASON.sub(" ", value.casefold()).strip()
    aliases = {
        "rain fed": "rainfed",
        "rain only": "rainfed",
        "scarce": "limited",
        "low": "limited",
        "some": "moderate",
        "reliable tube well": "reliable",
        "tube well": "reliable",
        "irrigation available": "reliable",
    }
    if normalized in aliases:
        return aliases[normalized]
    return _closest_choice(normalized, WATER_AVAILABILITY_CHOICES, "water availability")


def normalize_target_season(value: str | TargetSeason) -> TargetSeason:
    """Map common farmer wording to one structured Bangladesh crop season."""
    if isinstance(value, TargetSeason):
        return value
    normalized = _NORMALIZED_SEASON.sub(" ", value.casefold()).strip()
    compact = normalized.replace(" ", "")

    if (
        "rabi" in normalized
        or "winter" in normalized
        or "dry season" in normalized
        or "boro" in normalized
    ):
        return TargetSeason.RABI
    if (
        "kharif 2" in normalized
        or "kharif ii" in normalized
        or compact in {"kharif2", "kharifii"}
        or "aman" in normalized
        or ("monsoon" in normalized and "pre monsoon" not in normalized)
        or "rainy season" in normalized
    ):
        return TargetSeason.KHARIF_2
    if (
        "kharif 1" in normalized
        or "kharif i" in normalized
        or compact in {"kharif1", "kharifi"}
        or "pre monsoon" in normalized
        or "aus" in normalized
    ):
        return TargetSeason.KHARIF_1
    fuzzy = get_close_matches(
        compact,
        ("rabi", "kharif1", "kharif2"),
        n=1,
        cutoff=0.65,
    )
    if fuzzy:
        return {
            "rabi": TargetSeason.RABI,
            "kharif1": TargetSeason.KHARIF_1,
            "kharif2": TargetSeason.KHARIF_2,
        }[fuzzy[0]]
    raise ValueError("Use one of these target seasons: Rabi, Kharif 1, or Kharif 2.")


def season_matches(structured_season: str, requested_season: str | TargetSeason) -> bool:
    """Return whether a structured single/combined season includes the request."""
    requested = normalize_target_season(requested_season)
    for part in re.split(r"[/,]", structured_season):
        try:
            if normalize_target_season(part) is requested:
                return True
        except ValueError:
            continue
    return False


class FarmSize(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: Decimal = Field(gt=0)
    unit: FarmSizeUnit


class FarmerIntake(BaseModel):
    """Validated intake values explicitly supplied or previously confirmed."""

    model_config = ConfigDict(extra="forbid")

    location: str | None = Field(default=None, max_length=500)
    farm_size: FarmSize | None = None
    soil_type: str | None = Field(default=None, max_length=100)
    water_availability: str | None = Field(default=None, max_length=100)
    budget: Decimal | None = Field(default=None, ge=0)
    target_season: TargetSeason | None = None

    @field_validator(
        "location",
        "soil_type",
        "water_availability",
        mode="before",
    )
    @classmethod
    def blank_strings_are_missing(cls, value: object) -> object:
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value

    @field_validator("budget", mode="before")
    @classmethod
    def normalize_bdt_budget(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        match = _BDT_AMOUNT.fullmatch(value)
        if match is None:
            return value
        return Decimal(match.group(1).replace(",", ""))

    @field_validator("target_season", mode="before")
    @classmethod
    def normalize_season(cls, value: object) -> object:
        if value is None or value == "":
            return None
        if not isinstance(value, (str, TargetSeason)):
            return value
        return normalize_target_season(value)


REQUIRED_INTAKE_FIELDS: Final[tuple[RequiredIntakeField, ...]] = (
    "location",
    "farm_size",
    "soil_type",
    "water_availability",
    "budget",
    "target_season",
)
