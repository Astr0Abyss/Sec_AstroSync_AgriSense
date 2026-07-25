from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

import pytest

from agrisense_api.engines.errors import DeterministicEngineError, EngineErrorCode
from agrisense_api.engines.finance import DeterministicFinancialEngine
from agrisense_api.engines.repository import InMemoryCropDataRepository
from agrisense_api.engines.schemas import AreaUnit, FinanceRequest
from tests.support.crop_engines import crop_bundle


@pytest.mark.asyncio
async def test_finance_formulas_and_farm_size_scaling() -> None:
    repository = InMemoryCropDataRepository([crop_bundle("wheat")])
    engine = DeterministicFinancialEngine(repository)

    result = await engine.calculate(
        FinanceRequest(
            crop_id="wheat",
            farm_size=Decimal("2"),
            farm_size_unit=AreaUnit.ACRE,
        )
    )

    assert result.total_cost_bdt == Decimal("2000.00")
    assert result.expected_production_kg == Decimal("200.0000")
    assert result.revenue_bdt == Decimal("4000.00")
    assert result.net_profit_bdt == Decimal("2000.00")
    assert result.roi_percent == Decimal("100.00")
    assert result.break_even_price_bdt_per_kg == Decimal("10.00")
    assert result.break_even_yield_total_kg == Decimal("100.0000")
    assert result.break_even_yield_kg_per_acre == Decimal("50.0000")
    assert sum(item.amount_bdt for item in result.line_items if item.included_in_total) == (
        result.total_cost_bdt
    )
    assert {item.category for item in result.line_items if item.included_in_total} == {
        "seed",
        "fertilizer",
        "labor",
        "irrigation",
        "crop_protection",
        "machinery_land_preparation",
        "transport",
        "contingency",
    }


@pytest.mark.asyncio
async def test_farmer_edits_recalculate_all_finance_outputs_in_backend() -> None:
    engine = DeterministicFinancialEngine(InMemoryCropDataRepository([crop_bundle("wheat")]))
    result = await engine.calculate(
        FinanceRequest(
            crop_id="wheat",
            farm_size=Decimal("2"),
            farm_size_unit=AreaUnit.ACRE,
            budget_bdt=Decimal("5000"),
            cost_overrides_bdt_per_acre={
                "seed": Decimal("200"),
                "fertilizer": Decimal("300"),
                "labor": Decimal("400"),
                "irrigation": Decimal("100"),
                "crop_protection": Decimal("100"),
                "machinery_land_preparation": Decimal("200"),
                "transport": Decimal("100"),
                "contingency": Decimal("100"),
            },
            expected_yield_kg_per_acre=Decimal("150"),
            selling_price_bdt_per_kg=Decimal("25"),
        )
    )

    assert result.cost_per_acre_bdt == Decimal("1500")
    assert result.total_cost_bdt == Decimal("3000")
    assert result.expected_production_kg == Decimal("300")
    assert result.revenue_bdt == Decimal("7500")
    assert result.net_profit_bdt == Decimal("4500")
    assert result.roi_percent == Decimal("150")


@pytest.mark.asyncio
async def test_hectare_normalizes_to_one_acre() -> None:
    repository = InMemoryCropDataRepository([crop_bundle("wheat")])
    engine = DeterministicFinancialEngine(repository)

    result = await engine.calculate(
        FinanceRequest(
            crop_id="wheat",
            farm_size=Decimal("0.40468564224"),
            farm_size_unit=AreaUnit.HECTARE,
        )
    )

    assert result.normalized_area_acres == Decimal("1.0000")
    assert result.total_cost_bdt == Decimal("1000.00")


@pytest.mark.asyncio
async def test_budget_gap_and_affordable_area_use_confirmed_budget() -> None:
    engine = DeterministicFinancialEngine(
        InMemoryCropDataRepository([crop_bundle("wheat", cost_per_acre="1000")])
    )

    result = await engine.calculate(
        FinanceRequest(
            crop_id="wheat",
            farm_size=Decimal("2"),
            farm_size_unit=AreaUnit.ACRE,
            budget_bdt=Decimal("1500"),
        )
    )

    assert result.budget_status == "OVER_BUDGET"
    assert result.budget_gap_bdt == Decimal("500.00")
    assert result.affordable_area_acres == Decimal("1.5000")


@pytest.mark.asyncio
async def test_within_budget_gap_is_zero_and_affordable_area_is_capped_to_farm() -> None:
    engine = DeterministicFinancialEngine(
        InMemoryCropDataRepository([crop_bundle("wheat", cost_per_acre="1000")])
    )

    result = await engine.calculate(
        FinanceRequest(
            crop_id="wheat",
            farm_size=Decimal("2"),
            farm_size_unit=AreaUnit.ACRE,
            budget_bdt=Decimal("5000"),
        )
    )

    assert result.total_cost_bdt == Decimal("2000")
    assert result.budget_status == "WITHIN_BUDGET"
    assert result.budget_gap_bdt == Decimal("0")
    assert result.affordable_area_acres == Decimal("2")


@pytest.mark.asyncio
async def test_backend_preserves_decimal_precision_without_display_rounding() -> None:
    engine = DeterministicFinancialEngine(
        InMemoryCropDataRepository([crop_bundle("wheat", cost_per_acre="1234.56789")])
    )

    result = await engine.calculate(
        FinanceRequest(
            crop_id="wheat",
            farm_size=Decimal("0.3333"),
            farm_size_unit=AreaUnit.ACRE,
            budget_bdt=Decimal("1000"),
        )
    )

    assert result.total_cost_bdt == Decimal("1234.56789") * Decimal("0.3333")
    assert result.cost_per_acre_bdt == Decimal("1234.56789")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("farm_size", "unit", "expected_acres", "expected_cost"),
    [
        (
            Decimal("1"),
            AreaUnit.BIGHA,
            Decimal("0.3305785124"),
            Decimal("330.5785124000"),
        ),
        (Decimal("100"), AreaUnit.DECIMAL, Decimal("1.0000"), Decimal("1000.00")),
    ],
)
async def test_bigha_and_decimal_normalize_to_acres(
    farm_size: Decimal,
    unit: AreaUnit,
    expected_acres: Decimal,
    expected_cost: Decimal,
) -> None:
    engine = DeterministicFinancialEngine(InMemoryCropDataRepository([crop_bundle("wheat")]))

    result = await engine.calculate(
        FinanceRequest(
            crop_id="wheat",
            farm_size=farm_size,
            farm_size_unit=unit,
        )
    )

    assert result.normalized_area_acres == expected_acres
    assert result.total_cost_bdt == expected_cost


@pytest.mark.asyncio
async def test_identical_inputs_return_identical_financial_results() -> None:
    repository = InMemoryCropDataRepository([crop_bundle("wheat")])
    engine = DeterministicFinancialEngine(repository)
    request = FinanceRequest(
        crop_id="wheat",
        farm_size=Decimal("2.5"),
        farm_size_unit=AreaUnit.ACRE,
    )

    first = await engine.calculate(request)
    second = await engine.calculate(request)

    assert first.model_dump(mode="json") == second.model_dump(mode="json")


@pytest.mark.asyncio
async def test_missing_structured_value_blocks_calculation() -> None:
    crop = crop_bundle("wheat")
    assert crop.expected_yield is not None
    broken = replace(crop, expected_yield=replace(crop.expected_yield, value=None))
    engine = DeterministicFinancialEngine(InMemoryCropDataRepository([broken]))

    with pytest.raises(DeterministicEngineError) as raised:
        await engine.calculate(
            FinanceRequest(
                crop_id="wheat",
                farm_size=Decimal("1"),
                farm_size_unit=AreaUnit.ACRE,
            )
        )

    assert raised.value.code == EngineErrorCode.MISSING_DATA


@pytest.mark.asyncio
async def test_incompatible_structured_unit_blocks_calculation() -> None:
    crop = crop_bundle("wheat")
    assert crop.expected_yield is not None
    broken = replace(
        crop,
        expected_yield=replace(crop.expected_yield, unit="tonnes_per_hectare"),
    )
    engine = DeterministicFinancialEngine(InMemoryCropDataRepository([broken]))

    with pytest.raises(DeterministicEngineError) as raised:
        await engine.calculate(
            FinanceRequest(
                crop_id="wheat",
                farm_size=Decimal("1"),
                farm_size_unit=AreaUnit.ACRE,
            )
        )

    assert raised.value.code == EngineErrorCode.INCOMPATIBLE_UNIT
    assert "tonnes_per_hectare" not in str(raised.value)


@pytest.mark.asyncio
async def test_engine_output_has_no_secret_fields() -> None:
    engine = DeterministicFinancialEngine(InMemoryCropDataRepository([crop_bundle("wheat")]))
    result = await engine.calculate(
        FinanceRequest(
            crop_id="wheat",
            farm_size=Decimal("1"),
            farm_size_unit=AreaUnit.ACRE,
        )
    )
    serialized = result.model_dump_json().lower()

    assert "api_key" not in serialized
    assert "database_url" not in serialized
    assert "password" not in serialized
