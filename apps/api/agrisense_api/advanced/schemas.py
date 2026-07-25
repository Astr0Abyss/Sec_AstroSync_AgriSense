from __future__ import annotations

from decimal import Decimal
from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from agrisense_api.engines.schemas import AreaUnit, FinancialProjectionResult
from agrisense_api.schemas.common import APIModel


class LanguageCode(StrEnum):
    EN = "en"
    BN = "bn"
    BANGLISH = "banglish"


class CropOption(APIModel):
    crop_id: str
    crop: str
    crop_name_bn: str | None
    primary_season: str
    evidence_chunk_count: int = Field(gt=0)


class CropOptionsResponse(APIModel):
    crops: list[CropOption]
    source: str = "neon_pgvector"
    selection_policy: str = "active_structured_crop_with_validated_vector_evidence"


class ScenarioDeltas(APIModel):
    cost_percent: Decimal = Field(default=Decimal("0"), ge=-90, le=500)
    yield_percent: Decimal = Field(default=Decimal("0"), ge=-90, le=500)
    price_percent: Decimal = Field(default=Decimal("0"), ge=-90, le=500)
    rainfall_percent: Decimal = Field(default=Decimal("0"), ge=-100, le=500)
    budget_percent: Decimal = Field(default=Decimal("0"), ge=-90, le=500)


class ScenarioRequest(APIModel):
    crop_id: str
    farm_size: Decimal = Field(gt=0)
    farm_size_unit: AreaUnit
    budget_bdt: Decimal | None = Field(default=None, ge=0)
    deltas: ScenarioDeltas = Field(default_factory=ScenarioDeltas)


class ScenarioComparison(APIModel):
    cost_bdt: Decimal
    production_kg: Decimal
    revenue_bdt: Decimal
    net_profit_bdt: Decimal
    roi_percentage_points: Decimal
    break_even_price_bdt_per_kg: Decimal


class ScenarioResponse(APIModel):
    baseline: FinancialProjectionResult
    scenario: FinancialProjectionResult
    comparison: ScenarioComparison
    advisories: list[str]
    source_ids: list[str]
    formula_version: str = "deterministic-scenario-v1"


class PestRiskRequest(APIModel):
    crop_id: str
    growth_stage: str
    temperature_c: Decimal
    humidity_percent: Decimal = Field(ge=0, le=100)
    rainfall_3d_mm: Decimal = Field(ge=0)
    rainfall_7d_mm: Decimal = Field(ge=0)


class PestRiskItem(APIModel):
    rule_id: str
    issue_type: str
    issue_name: str
    risk_score: int = Field(ge=0, le=100)
    risk_level: str
    symptoms: str
    prevention: str
    treatment: str
    source_name: str
    source_url: str
    verification_status: str


class PestRiskResponse(APIModel):
    crop_id: str
    risks: list[PestRiskItem]
    supported: bool
    safety_note: str


class SupplierOffer(APIModel):
    supplier_id: str
    supplier_name: str
    district: str
    item_name: str
    unit_price_bdt: Decimal | None
    unit: str
    stock_status: str
    data_status: str = "seeded_demo"


class LocalizationRequest(APIModel):
    text: str = Field(min_length=1, max_length=2000)


class LocalizationResponse(APIModel):
    language: LanguageCode
    normalized_text: str


class PaidActionOTPRequest(APIModel):
    action: Literal["finance_scenario", "pest_risk"]
    idempotency_key: str = Field(min_length=16, max_length=255)
    scenario: ScenarioRequest | None = None
    pest_risk: PestRiskRequest | None = None

    @model_validator(mode="after")
    def validate_action_payload(self) -> PaidActionOTPRequest:
        if self.action == "finance_scenario" and (
            self.scenario is None or self.pest_risk is not None
        ):
            raise ValueError("Finance scenario requires only the scenario payload")
        if self.action == "pest_risk" and (self.pest_risk is None or self.scenario is not None):
            raise ValueError("Pest risk requires only the pest_risk payload")
        return self


class PaidActionOTPResponse(APIModel):
    payment_intent_id: UUID
    status: Literal["otp_pending"]
    amount_bdt: Decimal = Decimal("2.00")
    currency: Literal["BDT"] = "BDT"
    masked_phone: str
    expires_at: str


class PaidActionVerifyRequest(APIModel):
    otp: str = Field(pattern=r"^\d{4,8}$")


class PaidActionResult(APIModel):
    payment_intent_id: UUID
    action: Literal["finance_scenario", "pest_risk"]
    charged_amount_bdt: Decimal = Decimal("2.00")
    currency: Literal["BDT"] = "BDT"
    receipt: dict[str, str]
    scenario: ScenarioResponse | None = None
    pest_risk: PestRiskResponse | None = None
