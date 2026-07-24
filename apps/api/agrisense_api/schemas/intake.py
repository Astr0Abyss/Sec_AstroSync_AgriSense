from __future__ import annotations

import re
from decimal import Decimal
from enum import StrEnum
from typing import Final

from pydantic import BaseModel, ConfigDict, Field, field_validator

_BDT_AMOUNT = re.compile(
    r"(?i)^\s*(?:bdt|tk\.?)?\s*(\d+(?:,\d{3})*(?:\.\d+)?)\s*(?:bdt|tk\.?)?\s*$"
)


class FarmSizeUnit(StrEnum):
    ACRE = "acre"
    HECTARE = "hectare"
    BIGHA = "bigha"
    DECIMAL = "decimal"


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
    target_season: str | None = Field(default=None, max_length=100)

    @field_validator(
        "location",
        "soil_type",
        "water_availability",
        "target_season",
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


REQUIRED_INTAKE_FIELDS: Final[tuple[str, ...]] = (
    "location",
    "farm_size",
    "soil_type",
    "water_availability",
    "budget",
    "target_season",
)
