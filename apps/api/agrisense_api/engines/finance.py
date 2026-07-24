from __future__ import annotations

from decimal import Decimal

from agrisense_api.engines.errors import DeterministicEngineError, EngineErrorCode
from agrisense_api.engines.interfaces import CropDataRepository
from agrisense_api.engines.records import CropBundle
from agrisense_api.engines.schemas import (
    BudgetStatus,
    FinanceRequest,
    FinancialLineItem,
    FinancialProjectionResult,
)
from agrisense_api.engines.units import normalize_area_to_acres

MONEY_TOLERANCE = Decimal("0.01")


def _require(
    value: Decimal | None,
    *,
    crop_id: str,
    field: str,
) -> Decimal:
    if value is None:
        raise DeterministicEngineError(
            code=EngineErrorCode.MISSING_DATA,
            message="A required structured financial value is missing.",
            details={"crop_id": crop_id, "field": field},
        )
    if value <= 0:
        raise DeterministicEngineError(
            code=EngineErrorCode.INVALID_INPUT,
            message="A required structured financial value must be positive.",
            details={"crop_id": crop_id, "field": field},
        )
    return value


def _require_unit(actual: str | None, expected: str, *, crop_id: str, field: str) -> None:
    if actual != expected:
        raise DeterministicEngineError(
            code=EngineErrorCode.INCOMPATIBLE_UNIT,
            message="A structured financial record uses an incompatible unit.",
            details={
                "crop_id": crop_id,
                "field": field,
                "unit": actual,
                "expected_unit": expected,
            },
        )


def calculate_finance(
    crop: CropBundle,
    request: FinanceRequest,
) -> FinancialProjectionResult:
    area_acres = normalize_area_to_acres(request.farm_size, request.farm_size_unit)
    baseline = crop.financial_baseline
    if baseline is None:
        raise DeterministicEngineError(
            code=EngineErrorCode.MISSING_DATA,
            message="The crop has no structured financial baseline.",
            details={"crop_id": crop.crop_id},
        )
    expected_yield = crop.expected_yield
    price = crop.price
    if expected_yield is None or price is None:
        raise DeterministicEngineError(
            code=EngineErrorCode.MISSING_DATA,
            message="The crop is missing a structured yield or price record.",
            details={"crop_id": crop.crop_id},
        )

    total_cost_per_acre = _require(
        baseline.total_cost_bdt_per_acre,
        crop_id=crop.crop_id,
        field="total_cost_bdt_per_acre",
    )
    yield_per_acre = _require(
        expected_yield.value,
        crop_id=crop.crop_id,
        field="expected_yield_kg_per_acre",
    )
    selling_price = _require(
        price.value,
        crop_id=crop.crop_id,
        field="selling_price_bdt_per_kg",
    )
    _require_unit(
        expected_yield.unit,
        "kg_per_acre",
        crop_id=crop.crop_id,
        field="expected_yield",
    )
    _require_unit(
        price.unit,
        "BDT_per_kg",
        crop_id=crop.crop_id,
        field="selling_price",
    )

    total_rows = [row for row in crop.costs if row.category == "current_total_production_cost"]
    if len(total_rows) != 1:
        raise DeterministicEngineError(
            code=EngineErrorCode.MISSING_DATA,
            message="Exactly one current structured production-cost record is required.",
            details={"crop_id": crop.crop_id},
        )
    total_row = total_rows[0]
    _require_unit(
        total_row.unit,
        "BDT_per_acre",
        crop_id=crop.crop_id,
        field="current_total_production_cost",
    )
    total_row_value = _require(
        total_row.value,
        crop_id=crop.crop_id,
        field="current_total_production_cost",
    )
    if abs(total_row_value - total_cost_per_acre) > MONEY_TOLERANCE:
        raise DeterministicEngineError(
            code=EngineErrorCode.INVALID_INPUT,
            message="Structured total-cost records disagree.",
            details={"crop_id": crop.crop_id},
        )

    full_cost = total_cost_per_acre * area_acres
    production = yield_per_acre * area_acres
    revenue = production * selling_price
    net_profit = revenue - full_cost
    roi = (net_profit / full_cost) * Decimal("100")
    break_even_price = full_cost / production
    break_even_yield_total = full_cost / selling_price
    break_even_yield_per_acre = break_even_yield_total / area_acres
    budget_gap = (
        max(Decimal("0"), full_cost - request.budget_bdt)
        if request.budget_bdt is not None
        else None
    )
    affordable_area = (
        min(area_acres, request.budget_bdt / total_cost_per_acre)
        if request.budget_bdt is not None
        else None
    )
    budget_status = (
        BudgetStatus.WITHIN_BUDGET
        if request.budget_bdt is not None and full_cost <= request.budget_bdt
        else BudgetStatus.OVER_BUDGET
        if request.budget_bdt is not None
        else None
    )

    line_items = [
        FinancialLineItem(
            record_id=total_row.record_id,
            category=total_row.category,
            item_name=total_row.item_name,
            amount_bdt_per_acre=total_row_value,
            amount_bdt=total_row_value * area_acres,
            included_in_total=True,
            source_ids=list(total_row.source_ids),
        )
    ]
    for row in crop.costs:
        if row.record_id == total_row.record_id:
            continue
        _require_unit(
            row.unit,
            "BDT_per_acre",
            crop_id=crop.crop_id,
            field=f"cost:{row.record_id}",
        )
        value = _require(row.value, crop_id=crop.crop_id, field=f"cost:{row.record_id}")
        line_items.append(
            FinancialLineItem(
                record_id=row.record_id,
                category=row.category,
                item_name=row.item_name,
                amount_bdt_per_acre=value,
                amount_bdt=value * area_acres,
                included_in_total=False,
                source_ids=list(row.source_ids),
            )
        )

    source_ids = sorted(
        {
            *baseline.source_ids,
            *expected_yield.source_ids,
            *price.source_ids,
            *(source for item in line_items for source in item.source_ids),
        }
    )
    return FinancialProjectionResult(
        crop_id=crop.crop_id,
        crop=crop.crop,
        normalized_area_acres=area_acres,
        line_items=line_items,
        subtotal_bdt=full_cost,
        total_cost_bdt=full_cost,
        expected_yield_kg_per_acre=yield_per_acre,
        expected_production_kg=production,
        selling_price_bdt_per_kg=selling_price,
        revenue_bdt=revenue,
        net_profit_bdt=net_profit,
        roi_percent=roi,
        break_even_price_bdt_per_kg=break_even_price,
        break_even_yield_total_kg=break_even_yield_total,
        break_even_yield_kg_per_acre=break_even_yield_per_acre,
        cost_per_acre_bdt=total_cost_per_acre,
        farmer_budget_bdt=request.budget_bdt,
        budget_status=budget_status,
        budget_gap_bdt=budget_gap,
        affordable_area_acres=affordable_area,
        source_ids=source_ids,
        assumptions=[
            "The current complete production-cost baseline is the additive total.",
            "Supporting fertilizer cost rows are shown for inspection and are not added twice.",
            (
                "No contingency is added because the structured baseline already "
                "represents total cost."
            ),
        ],
    )


class DeterministicFinancialEngine:
    def __init__(self, repository: CropDataRepository) -> None:
        self._repository = repository

    async def calculate(self, request: FinanceRequest) -> FinancialProjectionResult:
        crop = await self._repository.get_crop(request.crop_id)
        if crop is None:
            raise DeterministicEngineError(
                code=EngineErrorCode.MISSING_DATA,
                message="The requested crop has no active structured record.",
                details={"crop_id": request.crop_id},
            )
        return calculate_finance(crop, request)
