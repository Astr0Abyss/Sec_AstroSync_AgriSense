"""Location-search business logic, caching, and Nominatim rate limiting."""

from __future__ import annotations

import asyncio
import logging
import re
import time
from datetime import UTC, datetime

from agrisense_api.core.config import Settings
from agrisense_api.providers.nominatim import NominatimClient, NominatimError
from agrisense_api.schemas.common import DataOrigin
from agrisense_api.schemas.location import (
    LocationCandidate,
    LocationProviderMeta,
    LocationSearchInput,
    LocationSearchResult,
)

logger = logging.getLogger(__name__)

_ATTRIBUTION = "Location data © OpenStreetMap contributors"
_INVALID_COMPONENT = re.compile(r"[,\r\n\x00-\x1f\x7f]")


def _normalize_component(value: str, *, field_name: str) -> str:
    normalized = " ".join(value.split())
    if not normalized or _INVALID_COMPONENT.search(normalized):
        raise ValueError(f"{field_name} must be a valid Bangladesh place name.")
    return normalized


def build_location_query(*, district: str, upazila: str) -> str:
    """Build the exact Bangladesh-targeted query from separate farmer fields."""
    normalized_district = _normalize_component(district, field_name="District")
    normalized_upazila = _normalize_component(upazila, field_name="Upazila")
    return f"{normalized_upazila}, {normalized_district}, Bangladesh"


def _optional_float(value: object) -> float | None:
    if value is None or isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _candidate_from_raw(item: dict[str, object]) -> LocationCandidate | None:
    address = item.get("address")
    if isinstance(address, dict):
        country_code = str(address.get("country_code", "")).casefold()
        if country_code and country_code != "bd":
            return None

    display_name = str(item.get("display_name", "")).strip()
    latitude = _optional_float(item.get("lat"))
    longitude = _optional_float(item.get("lon"))
    if not display_name or latitude is None or longitude is None:
        return None
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        return None

    place_type_value = item.get("type") or item.get("category")
    place_type = str(place_type_value).strip() if place_type_value else None
    return LocationCandidate(
        display_name=display_name,
        latitude=latitude,
        longitude=longitude,
        place_type=place_type,
        importance=_optional_float(item.get("importance")),
    )


class LocationSearchService:
    """Per-application Nominatim cache and public-service request limiter."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._cache: dict[str, tuple[float, LocationSearchResult]] = {}
        self._request_lock = asyncio.Lock()
        self._last_request_started: float | None = None

    async def search(self, tool_input: LocationSearchInput) -> LocationSearchResult:
        query = build_location_query(
            district=tool_input.district,
            upazila=tool_input.upazila,
        )
        cache_key = query.casefold()
        cached = self._get_cached(cache_key)
        if cached is not None:
            return cached.model_copy(update={"cached": True, "data_origin": DataOrigin.CACHED})

        async with self._request_lock:
            cached = self._get_cached(cache_key)
            if cached is not None:
                return cached.model_copy(update={"cached": True, "data_origin": DataOrigin.CACHED})

            raw_items = await self._search_with_retries(query)
            candidates = [
                candidate
                for raw_item in raw_items
                if (candidate := _candidate_from_raw(raw_item)) is not None
            ]
            result = LocationSearchResult(
                query=query,
                candidates=candidates,
                retrieved_at=datetime.now(UTC),
                cached=False,
                data_origin=DataOrigin.LIVE,
                attribution=_ATTRIBUTION,
                provider_meta=LocationProviderMeta(
                    provider="Nominatim / OpenStreetMap",
                    country_code="bd",
                    result_limit=self._settings.nominatim_search_limit,
                ),
            )
            if self._settings.nominatim_cache_ttl_seconds > 0:
                expires_at = time.monotonic() + self._settings.nominatim_cache_ttl_seconds
                self._cache[cache_key] = (expires_at, result)

            logger.info(
                "location_search_completed",
                extra={"candidate_count": len(candidates), "cached": False},
            )
            return result

    def _get_cached(self, cache_key: str) -> LocationSearchResult | None:
        cached = self._cache.get(cache_key)
        if cached is None:
            return None
        expires_at, result = cached
        if time.monotonic() >= expires_at:
            self._cache.pop(cache_key, None)
            return None
        return result

    async def _search_with_retries(self, query: str) -> list[dict[str, object]]:
        last_error: NominatimError | None = None
        async with NominatimClient(
            base_url=self._settings.nominatim_base_url,
            user_agent=self._settings.nominatim_user_agent,
            connect_timeout=self._settings.http_connect_timeout_seconds,
            read_timeout=self._settings.http_read_timeout_seconds,
        ) as client:
            for attempt in range(1, self._settings.provider_max_attempts + 1):
                await self._respect_rate_limit()
                try:
                    return await client.search(
                        query=query,
                        limit=self._settings.nominatim_search_limit,
                    )
                except NominatimError as exc:
                    last_error = exc
                    if not exc.retryable or attempt == self._settings.provider_max_attempts:
                        raise
                    backoff = self._settings.provider_retry_backoff_seconds * attempt
                    if backoff:
                        await asyncio.sleep(backoff)

        if last_error is None:
            raise NominatimError("The location provider failed.", retryable=False)
        raise last_error

    async def _respect_rate_limit(self) -> None:
        now = time.monotonic()
        if self._last_request_started is not None:
            elapsed = now - self._last_request_started
            wait_seconds = self._settings.nominatim_min_interval_seconds - elapsed
            if wait_seconds > 0:
                await asyncio.sleep(wait_seconds)
        self._last_request_started = time.monotonic()
