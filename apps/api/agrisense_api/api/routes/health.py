import asyncio
import logging

from fastapi import APIRouter, Request, Response, status
from sqlalchemy import text

from agrisense_api.db.session import DatabaseManager
from agrisense_api.schemas.common import (
    HealthResponse,
    ReadinessCheckStatus,
    ReadinessResponse,
    ReadinessStatus,
)

router = APIRouter(tags=["system"])
logger = logging.getLogger(__name__)


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Process liveness",
)
async def health() -> HealthResponse:
    """Confirm only that the API process can serve requests."""
    return HealthResponse(status="ok")


async def _database_checks(
    database: DatabaseManager,
    *,
    timeout_seconds: float,
) -> tuple[ReadinessCheckStatus, ReadinessCheckStatus, ReadinessCheckStatus]:
    if database.engine is None:
        status_value = (
            ReadinessCheckStatus.INVALID
            if database.configuration_error
            else ReadinessCheckStatus.NOT_CONFIGURED
        )
        return (
            status_value,
            ReadinessCheckStatus.NOT_CHECKED,
            ReadinessCheckStatus.NOT_CHECKED,
        )

    try:
        async with asyncio.timeout(timeout_seconds):
            async with database.engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
                result = await connection.execute(
                    text("SELECT extname FROM pg_extension WHERE extname IN ('vector', 'pgcrypto')")
                )
                extensions = set(result.scalars().all())
    except Exception as exc:
        # Do not log driver messages: they can contain connection details.
        logger.warning(
            "readiness_database_check_failed",
            extra={"error_type": type(exc).__name__},
        )
        return (
            ReadinessCheckStatus.ERROR,
            ReadinessCheckStatus.NOT_CHECKED,
            ReadinessCheckStatus.NOT_CHECKED,
        )

    return (
        ReadinessCheckStatus.OK,
        (ReadinessCheckStatus.OK if "vector" in extensions else ReadinessCheckStatus.MISSING),
        (ReadinessCheckStatus.OK if "pgcrypto" in extensions else ReadinessCheckStatus.MISSING),
    )


@router.get(
    "/ready",
    response_model=ReadinessResponse,
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ReadinessResponse}},
    summary="Dependency readiness",
)
async def ready(request: Request, response: Response) -> ReadinessResponse:
    """Check database/extensions and required OpenAI language configuration."""
    settings = request.app.state.settings
    database: DatabaseManager = request.app.state.database

    database_status, vector_status, pgcrypto_status = await _database_checks(
        database,
        timeout_seconds=settings.readiness_timeout_seconds,
    )
    checks = {
        "api": ReadinessCheckStatus.OK,
        "configuration": (
            ReadinessCheckStatus.INVALID
            if database.configuration_error
            else ReadinessCheckStatus.OK
        ),
        "database": database_status,
        "vector": vector_status,
        "pgcrypto": pgcrypto_status,
        "openai": (
            ReadinessCheckStatus.OK
            if settings.openai_api_key is not None
            else ReadinessCheckStatus.NOT_CONFIGURED
        ),
    }
    is_ready = all(value is ReadinessCheckStatus.OK for value in checks.values())
    if not is_ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return ReadinessResponse(
        status=ReadinessStatus.READY if is_ready else ReadinessStatus.NOT_READY,
        checks=checks,
    )
