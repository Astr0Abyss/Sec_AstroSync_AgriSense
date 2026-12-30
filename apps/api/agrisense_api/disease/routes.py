from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agrisense_api.auth.dependencies import optional_account
from agrisense_api.core.errors import APIError
from agrisense_api.db.models.entities import (
    Farm,
    FarmProfile,
    SeasonPlan,
    User,
    UserSession,
)
from agrisense_api.db.session import get_db_session
from agrisense_api.disease.schemas import DiseaseScreeningResult
from agrisense_api.disease.service import classifier

router = APIRouter(prefix="/disease", tags=["disease screening"])
MAX_IMAGE_BYTES = 10 * 1024 * 1024
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
SessionDependency = Annotated[AsyncSession, Depends(get_db_session)]
AccountDependency = Annotated[
    tuple[User, Farm, FarmProfile, UserSession] | None,
    Depends(optional_account),
]


@router.post("/screen", response_model=DiseaseScreeningResult)
async def screen_leaf_image(
    session: SessionDependency,
    account: AccountDependency,
    image: Annotated[UploadFile, File()],
    plan_id: Annotated[UUID | None, Form()] = None,
    conversation_id: Annotated[UUID | None, Form()] = None,
) -> DiseaseScreeningResult:
    """Screen one leaf image without retaining its bytes."""

    if image.content_type not in ALLOWED_IMAGE_TYPES:
        raise APIError(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            code="UNSUPPORTED_IMAGE_TYPE",
            message="Please upload a JPG, PNG, or WEBP leaf image.",
        )
    if account is None and (plan_id is not None or conversation_id is not None):
        raise APIError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="AUTH_REQUIRED",
            message="Sign in to compare a leaf with a saved plan.",
        )
    expected_crop: str | None = None
    resolved_plan_id = plan_id
    if account is not None and plan_id is not None:
        plan = await session.scalar(
            select(SeasonPlan).where(SeasonPlan.id == plan_id, SeasonPlan.farm_id == account[1].id)
        )
        if plan is None:
            raise APIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="PLAN_NOT_FOUND",
                message="This saved farm plan was not found.",
            )
        expected_crop = plan.crop_name
    elif account is not None and conversation_id is not None:
        plan = await session.scalar(
            select(SeasonPlan)
            .where(
                SeasonPlan.conversation_id == conversation_id,
                SeasonPlan.farm_id == account[1].id,
            )
            .order_by(SeasonPlan.created_at.desc())
            .limit(1)
        )
        if plan is None:
            raise APIError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="PLAN_NOT_FOUND",
                message="The completed plan for this conversation was not found.",
            )
        resolved_plan_id = plan.id
        expected_crop = plan.crop_name
    try:
        image_bytes = await image.read(MAX_IMAGE_BYTES + 1)
    finally:
        await image.close()
    if not image_bytes:
        raise APIError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="EMPTY_IMAGE",
            message="Please select a leaf image to analyze.",
        )
    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise APIError(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            code="IMAGE_TOO_LARGE",
            message="The leaf image must be smaller than 10 MB.",
        )
    try:
        return await run_in_threadpool(
            classifier.classify,
            image_bytes,
            plan_id=resolved_plan_id,
            expected_crop=expected_crop,
        )
    except ValueError as exc:
        raise APIError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="INVALID_IMAGE",
            message=str(exc),
        ) from exc
    except RuntimeError as exc:
        raise APIError(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="DISEASE_MODEL_UNAVAILABLE",
            message="Leaf screening is temporarily unavailable.",
            retryable=True,
        ) from exc
