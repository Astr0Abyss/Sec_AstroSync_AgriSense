from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from httpx import AsyncClient

from agrisense_api.advanced.routes import crop_options
from agrisense_api.advanced.schemas import PestRiskRequest, ScenarioDeltas, ScenarioRequest
from agrisense_api.advanced.service import ScenarioService, assess_pest_risk, localize_text
from agrisense_api.engines.records import (
    CostRecord,
    CropBundle,
    FinancialBaselineRecord,
    PriceRecord,
    YieldRecord,
)
from agrisense_api.engines.repository import InMemoryCropDataRepository
from agrisense_api.engines.schemas import AreaUnit


def _crop() -> CropBundle:
    source_ids = ("source-1",)
    return CropBundle(
        crop_id="boro-rice",
        crop="Boro rice",
        primary_season="Rabi",
        risk_level="medium",
        growth_duration_days=Decimal("140"),
        growth_duration_days_max=Decimal("150"),
        master_unit="days",
        master_source_ids=source_ids,
        costs=(
            CostRecord(
                record_id="cost-total",
                category="current_total_production_cost",
                item_name="Total production cost",
                value=Decimal("50000"),
                unit="BDT_per_acre",
                source_ids=source_ids,
            ),
        ),
        expected_yield=YieldRecord(
            value=Decimal("2000"), unit="kg_per_acre", source_ids=source_ids
        ),
        price=PriceRecord(value=Decimal("35"), unit="BDT_per_kg", source_ids=source_ids),
        financial_baseline=FinancialBaselineRecord(
            total_cost_bdt_per_acre=Decimal("50000"), source_ids=source_ids
        ),
    )


@pytest.mark.asyncio
async def test_scenario_recalculates_from_structured_inputs() -> None:
    service = ScenarioService(InMemoryCropDataRepository([_crop()]))
    result = await service.simulate(
        ScenarioRequest(
            crop_id="boro-rice",
            farm_size=Decimal("1"),
            farm_size_unit=AreaUnit.ACRE,
            budget_bdt=Decimal("60000"),
            deltas=ScenarioDeltas(price_percent=Decimal("10")),
        )
    )

    assert result.baseline.net_profit_bdt == Decimal("20000")
    assert result.scenario.net_profit_bdt == Decimal("27000")
    assert result.comparison.net_profit_bdt == Decimal("7000.00")


def test_rainfall_does_not_silently_change_finance() -> None:
    assert ScenarioDeltas(rainfall_percent=-50).yield_percent == 0


def test_bengali_normalization() -> None:
    result = localize_text("আমার জমি ১ acre, মাটি দোআঁশ")

    assert result.language == "bn"
    assert "1 acre" in result.normalized_text
    assert "loam" in result.normalized_text


def test_banglish_is_identified_without_inventing_fields() -> None:
    result = localize_text("amar jomi one acre")

    assert result.language == "banglish"
    assert result.normalized_text == "amar jomi one acre"


def test_supported_pest_rule_is_cited() -> None:
    result = assess_pest_risk(
        PestRiskRequest(
            crop_id="potato",
            growth_stage="vegetative",
            temperature_c=Decimal("20"),
            humidity_percent=Decimal("90"),
            rainfall_3d_mm=Decimal("5"),
            rainfall_7d_mm=Decimal("15"),
        )
    )

    assert result.supported
    assert result.risks[0].source_url.startswith("https://")
    assert "not image diagnosis" in result.safety_note


@pytest.mark.asyncio
async def test_advanced_routes_are_registered_with_safe_boundaries(
    client: AsyncClient,
) -> None:
    capabilities = await client.get("/api/v1/advanced/capabilities")
    normalization = await client.post(
        "/api/v1/advanced/language/normalize",
        json={"text": "আমার জমি ২ acre"},
    )
    marketplace = await client.get("/api/v1/advanced/marketplace/offers")

    assert capabilities.status_code == 200
    assert capabilities.json()["crop_selection"] == "neon_vector_evidence_only"
    assert capabilities.json()["image_disease_detection"]["status"] == ("provider_not_configured")
    assert normalization.status_code == 200
    assert normalization.json()["normalized_text"] == "আমার জমি 2 acre"
    assert marketplace.status_code == 200
    assert all(offer["data_status"] == "seeded_demo" for offer in marketplace.json())


@pytest.mark.asyncio
async def test_paid_advanced_routes_require_farmer_authentication(
    client: AsyncClient,
) -> None:
    scenario = await client.post(
        "/api/v1/advanced/scenarios/simulate",
        json={
            "crop_id": "boro-rice",
            "farm_size": "1",
            "farm_size_unit": "acre",
            "budget_bdt": "60000",
            "deltas": {},
        },
    )
    pest_risk = await client.post(
        "/api/v1/advanced/pest-risk",
        json={
            "crop_id": "potato",
            "growth_stage": "vegetative",
            "temperature_c": "20",
            "humidity_percent": "90",
            "rainfall_3d_mm": "5",
            "rainfall_7d_mm": "15",
        },
    )

    assert scenario.status_code == 401
    assert pest_risk.status_code == 401
    assert scenario.json()["error"]["code"] == "AUTHENTICATION_REQUIRED"
    assert pest_risk.json()["error"]["code"] == "AUTHENTICATION_REQUIRED"


@pytest.mark.asyncio
async def test_crop_options_require_vectorized_validated_neon_evidence() -> None:
    session = AsyncMock()
    result = SimpleNamespace(
        all=lambda: [
            SimpleNamespace(
                crop_id="mustard",
                crop="Mustard",
                crop_name_bn="সরিষা",
                primary_season="Rabi",
                evidence_chunk_count=4,
            )
        ]
    )
    session.execute.return_value = result

    response = await crop_options(session)
    sql = str(session.execute.await_args.args[0])

    assert [crop.crop_id for crop in response.crops] == ["mustard"]
    assert response.source == "neon_pgvector"
    assert "rag_chunks.embedding IS NOT NULL" in sql
    assert "rag_chunks.embedding_dimensions" in sql
    assert "rag_chunks.validation_status" in sql
