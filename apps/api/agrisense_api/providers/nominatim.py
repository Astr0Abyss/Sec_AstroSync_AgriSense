"""Bounded async client for Bangladesh-only Nominatim searches."""

from __future__ import annotations

import logging
from types import TracebackType
from typing import Any

import httpx

logger = logging.getLogger(__name__)

_RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


class NominatimError(Exception):
    """Sanitized Nominatim provider failure."""

    def __init__(self, message: str, *, retryable: bool) -> None:
        super().__init__(message)
        self.retryable = retryable


class NominatimClient:
    """Issue one explicit geocoding search at a time.

    Caching, retry timing, and the public-service rate limit are owned by the
    location service so every actual provider request is accounted for.
    """

    def __init__(
        self,
        *,
        base_url: str,
        user_agent: str,
        connect_timeout: float,
        read_timeout: float,
    ) -> None:
        timeout = httpx.Timeout(
            connect=connect_timeout,
            read=read_timeout,
            write=5.0,
            pool=5.0,
        )
        self._client = httpx.AsyncClient(
            base_url=base_url.rstrip("/"),
            headers={
                "Accept": "application/json",
                "User-Agent": user_agent,
            },
            timeout=timeout,
            follow_redirects=False,
        )

    async def __aenter__(self) -> NominatimClient:
        await self._client.__aenter__()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await self._client.__aexit__(exc_type, exc_value, traceback)

    async def search(self, *, query: str, limit: int) -> list[dict[str, Any]]:
        """Return a raw Bangladesh-only candidate list or a sanitized error."""
        try:
            response = await self._client.get(
                "/search",
                params={
                    "q": query,
                    "format": "jsonv2",
                    "addressdetails": 1,
                    "countrycodes": "bd",
                    "dedupe": 1,
                    "limit": limit,
                },
            )
        except httpx.TimeoutException as exc:
            logger.warning("nominatim_timeout")
            raise NominatimError(
                "The location provider did not respond in time.",
                retryable=True,
            ) from exc
        except httpx.RequestError as exc:
            logger.warning("nominatim_request_error")
            raise NominatimError(
                "The location provider could not be reached.",
                retryable=True,
            ) from exc

        if response.status_code in _RETRYABLE_STATUS_CODES:
            logger.warning(
                "nominatim_temporary_failure",
                extra={"status_code": response.status_code},
            )
            raise NominatimError(
                "The location provider returned a temporary failure.",
                retryable=True,
            )
        if not response.is_success:
            logger.warning(
                "nominatim_unexpected_status",
                extra={"status_code": response.status_code},
            )
            raise NominatimError(
                "The location provider rejected the request.",
                retryable=False,
            )

        try:
            data = response.json()
        except ValueError as exc:
            logger.warning("nominatim_unreadable_response")
            raise NominatimError(
                "The location provider returned an unreadable response.",
                retryable=False,
            ) from exc

        if not isinstance(data, list) or not all(isinstance(item, dict) for item in data):
            logger.warning("nominatim_unexpected_response_shape")
            raise NominatimError(
                "The location provider returned an unexpected response.",
                retryable=False,
            )
        return data
