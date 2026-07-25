from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from agrisense_api.core.errors import APIError
from agrisense_api.db.session import get_db_session
from agrisense_api.engines.errors import DeterministicEngineError
from agrisense_api.engines.finance import DeterministicFinancialEngine
from agrisense_api.engines.repository import SqlAlchemyCropDataRepository
from agrisense_api.engines.schemas import FinanceRequest, FinancialProjectionResult

router = APIRouter(prefix="/finance", tags=["deterministic finance"])
SessionDependency = Annotated[AsyncSession, Depends(get_db_session)]


@router.post("/recalculate", response_model=FinancialProjectionResult)
async def recalculate_finance(
    payload: FinanceRequest,
    session: SessionDependency,
) -> FinancialProjectionResult:
    """Recalculate farmer-edited projection inputs without browser arithmetic."""

    engine = DeterministicFinancialEngine(SqlAlchemyCropDataRepository(session))
    try:
        return await engine.calculate(payload)
    except DeterministicEngineError as exc:
        raise APIError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code=exc.code.value,
            message=exc.safe_message,
        ) from exc
