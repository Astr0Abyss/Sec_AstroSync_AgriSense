"""Typed location candidates for explicit farmer confirmation."""

from __future__ import annotations

from datetime import datetime

from pydantic import Field

from agrisense_api.schemas.common import APIModel, DataOrigin


class LocationSearchInput(APIModel):
    district: str = Field(min_length=1, max_length=100)
    upazila: str = Field(min_length=1, max_length=100)


class LocationCandidate(APIModel):
    display_name: str
    latitude: float
    longitude: float
    place_type: str | None = None
    importance: float | None = None


class LocationProviderMeta(APIModel):
    provider: str
    country_code: str
    result_limit: int


class LocationSearchResult(APIModel):
    query: str
    candidates: list[LocationCandidate] = Field(default_factory=list)
    retrieved_at: datetime
    cached: bool
    data_origin: DataOrigin = DataOrigin.LIVE
    attribution: str
    provider_meta: LocationProviderMeta
