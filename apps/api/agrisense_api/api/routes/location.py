"""Thin route for explicit Bangladesh district/upazila searches."""

from __future__ import annotations

from fastapi import APIRouter, Query, Request, status

from agrisense_api.core.errors import APIError
from agrisense_api.providers.nominatim import NominatimError
from agrisense_api.schemas.location import LocationSearchInput, LocationSearchResult
from agrisense_api.services.location import LocationSearchService

router = APIRouter(prefix="/location", tags=["location"])


@router.get(
    "/search",
    response_model=LocationSearchResult,
    summary="Search Bangladesh locations for farmer confirmation",
)
async def search_location(
    request: Request,
    district: str = Query(..., min_length=1, max_length=100),
    upazila: str = Query(..., min_length=1, max_length=100),
) -> LocationSearchResult:
    service: LocationSearchService = request.app.state.location_search_service
    try:
        tool_input = LocationSearchInput(
            district=district,
            upazila=upazila,
        )
        return await service.search(tool_input)
    except ValueError as exc:
        raise APIError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="VALIDATION_ERROR",
            message=str(exc),
            retryable=False,
        ) from exc
    except NominatimError as exc:
        raise APIError(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="LOCATION_SERVICE_UNAVAILABLE",
            message="Location search is temporarily unavailable. Please try again.",
            retryable=exc.retryable,
        ) from exc
