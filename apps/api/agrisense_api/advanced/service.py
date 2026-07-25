from __future__ import annotations

import csv
from dataclasses import replace
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from agrisense_api.engines.errors import DeterministicEngineError, EngineErrorCode
from agrisense_api.engines.finance import calculate_finance
from agrisense_api.engines.interfaces import CropDataRepository
from agrisense_api.engines.schemas import FinanceRequest

from .schemas import (
    LanguageCode,
    LocalizationResponse,
    PestRiskItem,
    PestRiskRequest,
    PestRiskResponse,
    ScenarioComparison,
    ScenarioRequest,
    ScenarioResponse,
    SupplierOffer,
)

MONEY = Decimal("0.01")
DATA_DIR = Path(__file__).resolve().parent / "data"


def _factor(percent: Decimal) -> Decimal:
    return Decimal("1") + percent / Decimal("100")


def _money(value: Decimal) -> Decimal:
    return value.quantize(MONEY, rounding=ROUND_HALF_UP)


class ScenarioService:
    def __init__(self, repository: CropDataRepository) -> None:
        self._repository = repository

    async def simulate(self, request: ScenarioRequest) -> ScenarioResponse:
        crop = await self._repository.get_crop(request.crop_id)
        if crop is None:
            raise DeterministicEngineError(
                code=EngineErrorCode.MISSING_DATA,
                message="The requested crop has no active structured record.",
                details={"crop_id": request.crop_id},
            )
        baseline = calculate_finance(
            crop,
            FinanceRequest(
                crop_id=request.crop_id,
                farm_size=request.farm_size,
                farm_size_unit=request.farm_size_unit,
                budget_bdt=request.budget_bdt,
            ),
        )
        if crop.expected_yield is None or crop.price is None or crop.financial_baseline is None:
            raise DeterministicEngineError(
                code=EngineErrorCode.MISSING_DATA,
                message="Scenario calculation requires compatible cost, yield and price records.",
                details={"crop_id": request.crop_id},
            )
        deltas = request.deltas
        scenario_crop = replace(
            crop,
            expected_yield=replace(
                crop.expected_yield,
                value=(
                    crop.expected_yield.value * _factor(deltas.yield_percent)
                    if crop.expected_yield.value is not None
                    else None
                ),
            ),
            price=replace(
                crop.price,
                value=(
                    crop.price.value * _factor(deltas.price_percent)
                    if crop.price.value is not None
                    else None
                ),
            ),
            financial_baseline=replace(
                crop.financial_baseline,
                total_cost_bdt_per_acre=(
                    crop.financial_baseline.total_cost_bdt_per_acre * _factor(deltas.cost_percent)
                    if crop.financial_baseline.total_cost_bdt_per_acre is not None
                    else None
                ),
            ),
            costs=tuple(
                (
                    replace(row, value=row.value * _factor(deltas.cost_percent))
                    if row.value is not None
                    else row
                )
                for row in crop.costs
            ),
        )
        budget = (
            request.budget_bdt * _factor(deltas.budget_percent)
            if request.budget_bdt is not None
            else None
        )
        scenario = calculate_finance(
            scenario_crop,
            FinanceRequest(
                crop_id=request.crop_id,
                farm_size=request.farm_size,
                farm_size_unit=request.farm_size_unit,
                budget_bdt=budget,
            ),
        )
        advisories = [
            "Rainfall change is advisory-only; it never changes yield or profit without an "
            "explicit yield input."
        ]
        if deltas.rainfall_percent <= Decimal("-20"):
            advisories.append(
                "Rainfall stress: review structured irrigation checkpoints and water access."
            )
        elif deltas.rainfall_percent >= Decimal("30"):
            advisories.append(
                "Heavy-rain scenario: delay fertilizer near rain and inspect drainage."
            )
        return ScenarioResponse(
            baseline=baseline,
            scenario=scenario,
            comparison=ScenarioComparison(
                cost_bdt=_money(scenario.total_cost_bdt - baseline.total_cost_bdt),
                production_kg=_money(
                    scenario.expected_production_kg - baseline.expected_production_kg
                ),
                revenue_bdt=_money(scenario.revenue_bdt - baseline.revenue_bdt),
                net_profit_bdt=_money(scenario.net_profit_bdt - baseline.net_profit_bdt),
                roi_percentage_points=_money(scenario.roi_percent - baseline.roi_percent),
                break_even_price_bdt_per_kg=_money(
                    scenario.break_even_price_bdt_per_kg - baseline.break_even_price_bdt_per_kg
                ),
            ),
            advisories=advisories,
            source_ids=baseline.source_ids,
        )


_BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_ALIASES = {
    "বেলে দোআঁশ": "sandy loam",
    "এঁটেল দোআঁশ": "clay loam",
    "দোআঁশ": "loam",
    "সীমিত": "limited",
    "নির্ভরযোগ্য": "reliable",
    "খরিফ ১": "Kharif 1",
    "খরিফ ২": "Kharif 2",
    "রবি": "Rabi",
    "এক লাখ": "100000",
}


def localize_text(text: str) -> LocalizationResponse:
    normalized = text.translate(_BN_DIGITS).strip()
    has_bn = any("\u0980" <= char <= "\u09ff" for char in normalized)
    language = LanguageCode.BN if has_bn else LanguageCode.EN
    for source, target in sorted(_ALIASES.items(), key=lambda item: len(item[0]), reverse=True):
        normalized = normalized.replace(source, target)
    if not has_bn and any(
        word in normalized.casefold() for word in ("ami", "amar", "jomi", "pani")
    ):
        language = LanguageCode.BANGLISH
    return LocalizationResponse(language=language, normalized_text=" ".join(normalized.split()))


def assess_pest_risk(request: PestRiskRequest) -> PestRiskResponse:
    results: list[PestRiskItem] = []
    with (DATA_DIR / "pest_disease_rules.csv").open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if row["crop_id"] != request.crop_id:
                continue
            stages = {stage.casefold() for stage in row["growth_stages"].split("|")}
            if request.growth_stage.casefold() not in stages:
                continue
            score = int(row["base_score"])
            if Decimal(row["temp_min_c"]) <= request.temperature_c <= Decimal(row["temp_max_c"]):
                score += 20
            if request.humidity_percent >= Decimal(row["humidity_min_pct"]):
                score += 25
            if request.rainfall_3d_mm >= Decimal(row["rain_3d_min_mm"]):
                score += 15
            if request.rainfall_7d_mm >= Decimal(row["rain_7d_min_mm"]):
                score += 15
            score = min(score, 100)
            results.append(
                PestRiskItem(
                    rule_id=row["rule_id"],
                    issue_type=row["issue_type"],
                    issue_name=row["issue_name"],
                    risk_score=score,
                    risk_level="high" if score >= 70 else "medium" if score >= 40 else "low",
                    symptoms=row["symptoms"],
                    prevention=row["prevention"],
                    treatment=row["treatment"],
                    source_name=row["source_name"],
                    source_url=row["source_url"],
                    verification_status=row["verification_status"],
                )
            )
    results.sort(key=lambda item: (-item.risk_score, item.rule_id))
    return PestRiskResponse(
        crop_id=request.crop_id,
        risks=results,
        supported=bool(results),
        safety_note=(
            "This is weather-based risk screening, not image diagnosis. Confirm symptoms with "
            "DAE/SAAO before pesticide use and follow the registered label."
        ),
    )


def supplier_offers() -> list[SupplierOffer]:
    return [
        SupplierOffer(
            supplier_id="demo-bogura-01",
            supplier_name="Bogura Agro Input Demo",
            district="Bogura",
            item_name="Certified seed",
            unit_price_bdt=None,
            unit="quote_required",
            stock_status="verify_with_supplier",
        ),
        SupplierOffer(
            supplier_id="demo-jashore-01",
            supplier_name="Jashore Farm Supply Demo",
            district="Jashore",
            item_name="Fertilizer bundle",
            unit_price_bdt=None,
            unit="quote_required",
            stock_status="verify_with_supplier",
        ),
    ]
