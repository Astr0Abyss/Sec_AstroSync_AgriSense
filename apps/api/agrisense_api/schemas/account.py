from __future__ import annotations

from decimal import Decimal
from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import ConfigDict, Field, field_validator

from agrisense_api.auth.security import MobileOperator, normalize_bd_mobile
from agrisense_api.schemas.common import APIModel
from agrisense_api.schemas.intake import (
    FarmSizeUnit,
    TargetSeason,
    normalize_soil_type,
    normalize_target_season,
    normalize_water_availability,
)


class SoilType(StrEnum):
    LOAM = "loam"
    CLAY_LOAM = "clay loam"
    SANDY_LOAM = "sandy loam"
    SILT_LOAM = "silt loam"
    CLAY = "clay"
    SILTY_CLAY = "silty clay"
    ORGANIC = "organic"
    LIGHT_CLAY = "light clay"


class WaterAvailability(StrEnum):
    RAINFED = "rainfed"
    LIMITED = "limited"
    MODERATE = "moderate"
    RELIABLE = "reliable"


class FarmProfileInput(APIModel):
    location: str = Field(min_length=2, max_length=500)
    farm_size_value: Decimal = Field(gt=0)
    farm_size_unit: FarmSizeUnit
    soil_type: SoilType
    water_availability: WaterAvailability
    budget_bdt: Decimal = Field(ge=0)
    target_season: TargetSeason

    @field_validator("soil_type", mode="before")
    @classmethod
    def normalize_soil(cls, value: object) -> object:
        return normalize_soil_type(value) if isinstance(value, str) else value

    @field_validator("water_availability", mode="before")
    @classmethod
    def normalize_water(cls, value: object) -> object:
        return normalize_water_availability(value) if isinstance(value, str) else value

    @field_validator("target_season", mode="before")
    @classmethod
    def normalize_season(cls, value: object) -> object:
        return normalize_target_season(value) if isinstance(value, str) else value


class SignUpRequest(FarmProfileInput):
    model_config = ConfigDict(extra="forbid")

    display_name: str = Field(min_length=2, max_length=160)
    phone: str = Field(min_length=10, max_length=24)
    password: str = Field(min_length=8, max_length=128)
    preferred_language: str = Field(default="en", min_length=2, max_length=16)

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        normalize_bd_mobile(value)
        return value


class SignInRequest(APIModel):
    phone: str = Field(min_length=10, max_length=24)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        normalize_bd_mobile(value)
        return value


class AccountProfile(APIModel):
    user_id: UUID
    farm_id: UUID
    display_name: str
    phone_e164: str
    mobile_operator: MobileOperator
    preferred_language: str
    location: str
    farm_size_value: Decimal
    farm_size_unit: FarmSizeUnit
    soil_type: SoilType
    water_availability: WaterAvailability
    budget_bdt: Decimal
    target_season: TargetSeason


class AuthSession(APIModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105 - OAuth token type, not a secret
    expires_in_seconds: int
    profile: AccountProfile


class ProfileUpdate(FarmProfileInput):
    display_name: str = Field(min_length=2, max_length=160)
    preferred_language: str = Field(default="en", min_length=2, max_length=16)


class SignOutResponse(APIModel):
    signed_out: bool = True
