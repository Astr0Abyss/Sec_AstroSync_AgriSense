import { requestJson, type ApiDecimal } from "@/lib/agent-api";

export interface CropOption {
  crop_id: string;
  crop: string;
  crop_name_bn: string | null;
  primary_season: string;
  evidence_chunk_count: number;
}

export interface CropOptionsResponse {
  crops: CropOption[];
  source: "neon_pgvector";
  selection_policy: string;
}

export interface ScenarioResult {
  baseline: {
    total_cost_bdt: ApiDecimal;
    revenue_bdt: ApiDecimal;
    net_profit_bdt: ApiDecimal;
    roi_percent: ApiDecimal;
  };
  scenario: {
    total_cost_bdt: ApiDecimal;
    revenue_bdt: ApiDecimal;
    net_profit_bdt: ApiDecimal;
    roi_percent: ApiDecimal;
  };
  comparison: {
    cost_bdt: ApiDecimal;
    production_kg: ApiDecimal;
    revenue_bdt: ApiDecimal;
    net_profit_bdt: ApiDecimal;
    roi_percentage_points: ApiDecimal;
    break_even_price_bdt_per_kg: ApiDecimal;
  };
  advisories: string[];
  source_ids: string[];
  formula_version: string;
}

export interface PestRiskResult {
  crop_id: string;
  supported: boolean;
  risks: Array<{
    rule_id: string;
    issue_name: string;
    risk_score: number;
    risk_level: string;
    symptoms: string;
    prevention: string;
    treatment: string;
    source_name: string;
    source_url: string;
  }>;
  safety_note: string;
}

export interface ScenarioInput {
  cropId: string;
  farmSize: ApiDecimal;
  farmSizeUnit: "acre" | "hectare" | "bigha" | "decimal";
  budgetBdt?: ApiDecimal | null;
  deltas: {
    costPercent: number;
    yieldPercent: number;
    pricePercent: number;
    rainfallPercent: number;
    budgetPercent: number;
  };
}

export function getAdvancedCropOptions(signal?: AbortSignal) {
  return requestJson<CropOptionsResponse>("/api/v1/advanced/crops", { signal });
}

export function simulateScenario(input: ScenarioInput, signal?: AbortSignal) {
  return requestJson<ScenarioResult>("/api/v1/advanced/scenarios/simulate", {
    method: "POST",
    body: JSON.stringify({
      crop_id: input.cropId,
      farm_size: input.farmSize,
      farm_size_unit: input.farmSizeUnit,
      budget_bdt: input.budgetBdt,
      deltas: {
        cost_percent: input.deltas.costPercent,
        yield_percent: input.deltas.yieldPercent,
        price_percent: input.deltas.pricePercent,
        rainfall_percent: input.deltas.rainfallPercent,
        budget_percent: input.deltas.budgetPercent,
      },
    }),
    signal,
  });
}

export function getPestRisk(cropId: string, signal?: AbortSignal) {
  return requestJson<PestRiskResult>("/api/v1/advanced/pest-risk", {
    method: "POST",
    body: JSON.stringify({
      crop_id: cropId,
      growth_stage: cropId === "potato" ? "vegetative" : "tillering",
      temperature_c: 24,
      humidity_percent: 90,
      rainfall_3d_mm: 8,
      rainfall_7d_mm: 18,
    }),
    signal,
  });
}
