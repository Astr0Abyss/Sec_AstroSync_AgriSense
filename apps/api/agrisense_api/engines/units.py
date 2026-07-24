from __future__ import annotations

from decimal import Decimal

from agrisense_api.engines.errors import DeterministicEngineError, EngineErrorCode
from agrisense_api.engines.schemas import AreaUnit

HECTARES_PER_ACRE = Decimal("0.40468564224")
ACRES_PER_BIGHA = Decimal("0.3305785124")
ACRES_PER_DECIMAL = Decimal("0.01")


def normalize_area_to_acres(value: Decimal, unit: AreaUnit) -> Decimal:
    if value <= 0:
        raise DeterministicEngineError(
            code=EngineErrorCode.INVALID_INPUT,
            message="Farm size must be greater than zero.",
        )
    if unit == AreaUnit.ACRE:
        return value
    if unit == AreaUnit.HECTARE:
        return value / HECTARES_PER_ACRE
    if unit == AreaUnit.BIGHA:
        return value * ACRES_PER_BIGHA
    if unit == AreaUnit.DECIMAL:
        return value * ACRES_PER_DECIMAL
    raise DeterministicEngineError(
        code=EngineErrorCode.INCOMPATIBLE_UNIT,
        message="Farm-size unit is incompatible with the deterministic engine.",
        details={"unit": str(unit)},
    )
