from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from agrisense_api.auth.dependencies import require_account, require_bearer_header
from agrisense_api.core.errors import APIError
from agrisense_api.db.models.crop_data import CropMaster
from agrisense_api.db.models.entities import (
    Farm,
    FarmProfile,
    RagChunk,
    User,
    UserSession,
)
from agrisense_api.db.session import get_db_session
from agrisense_api.engines.errors import DeterministicEngineError
from agrisense_api.engines.repository import SqlAlchemyCropDataRepository

from .schemas import (
    CropOption,
    CropOptionsResponse,
    LocalizationRequest,
    LocalizationResponse,
    PestRiskRequest,
    PestRiskResponse,
    ScenarioRequest,
    ScenarioResponse,
    SupplierOffer,
)
from .service import ScenarioService, assess_pest_risk, localize_text, supplier_offers

router = APIRouter(prefix="/advanced", tags=["tier1-tier2"])
SessionDependency = Annotated[AsyncSession, Depends(get_db_session)]
AccountDependency = Annotated[tuple[User, Farm, FarmProfile, UserSession], Depends(require_account)]
ACCEPTED_EVIDENCE_STATUSES = ("validated", "accepted_by_project_owner", "cross_checked")


@router.get("/crops", response_model=CropOptionsResponse)
async def crop_options(session: SessionDependency) -> CropOptionsResponse:
    """Return only active crops that have validated vector evidence in Neon."""

    chunk_count = func.count(RagChunk.id).label("evidence_chunk_count")
    rows = (
        await session.execute(
            select(
                CropMaster.crop_id,
                CropMaster.crop,
                CropMaster.crop_name_bn,
                CropMaster.primary_season,
                chunk_count,
            )
            .join(RagChunk, RagChunk.crop_id == CropMaster.crop_id)
            .where(
                CropMaster.is_active.is_(True),
                RagChunk.embedding.is_not(None),
                RagChunk.embedding_dimensions == 1536,
                or_(
                    RagChunk.validation_status.in_(ACCEPTED_EVIDENCE_STATUSES),
                    RagChunk.validation_status.like("validated%"),
                ),
            )
            .group_by(
                CropMaster.crop_id,
                CropMaster.crop,
                CropMaster.crop_name_bn,
                CropMaster.primary_season,
            )
            .order_by(CropMaster.crop)
        )
    ).all()
    return CropOptionsResponse(
        crops=[
            CropOption(
                crop_id=row.crop_id,
                crop=row.crop,
                crop_name_bn=row.crop_name_bn,
                primary_season=row.primary_season,
                evidence_chunk_count=row.evidence_chunk_count,
            )
            for row in rows
        ]
    )


@router.post(
    "/scenarios/simulate",
    response_model=ScenarioResponse,
    dependencies=[Depends(require_bearer_header), Depends(require_account)],
)
async def simulate_scenario(
    payload: ScenarioRequest, session: SessionDependency
) -> ScenarioResponse:
    try:
        return await ScenarioService(SqlAlchemyCropDataRepository(session)).simulate(payload)
    except DeterministicEngineError as exc:
        raise APIError(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            code=exc.code.value,
            message=exc.safe_message,
            details=exc.details,
        ) from exc


@router.post(
    "/pest-risk",
    response_model=PestRiskResponse,
    dependencies=[Depends(require_bearer_header), Depends(require_account)],
)
async def pest_risk(payload: PestRiskRequest) -> PestRiskResponse:
    return assess_pest_risk(payload)


@router.get("/marketplace/offers", response_model=list[SupplierOffer])
async def marketplace_offers() -> list[SupplierOffer]:
    return supplier_offers()


@router.post("/language/normalize", response_model=LocalizationResponse)
async def normalize_language(payload: LocalizationRequest) -> LocalizationResponse:
    return localize_text(payload.text)


@router.get("/capabilities", response_model=dict[str, object])
async def advanced_capabilities() -> dict[str, object]:
    return {
        "scenario_finance": "ready",
        "pest_weather_screening": "ready_with_supported_rules",
        "bengali_text": "ready",
        "browser_voice": "frontend_browser_dependent",
        "crop_selection": "neon_vector_evidence_only",
        "marketplace": "seeded_demo_only",
        "image_disease_detection": {
            "status": "provider_not_configured",
            "reason": "A validated vision model and evaluation set are required.",
        },
        "bdapps": "not_used",
    }
