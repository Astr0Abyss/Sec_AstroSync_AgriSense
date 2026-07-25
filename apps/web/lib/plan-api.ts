import { requestJson, type ApiDecimal } from "@/lib/agent-api";

export interface SavedPlanSummary {
  plan_id: string;
  conversation_id: string;
  crop_id: string;
  crop: string;
  status: string;
  planting_date: string | null;
  harvest_date: string | null;
  total_cost_bdt: ApiDecimal;
  net_profit_bdt: ApiDecimal;
  roi_percent: ApiDecimal | null;
  created_at: string;
}

export interface SavedPlanActivity {
  sequence: number;
  activity_type: string;
  title: string;
  description: string;
  scheduled_date: string | null;
  timing_window: string;
  quantity: ApiDecimal | null;
  unit: string | null;
  weather_constraints: Record<string, unknown>;
  source_ids: string[];
}

export interface SavedPlanDetail extends SavedPlanSummary {
  planting_window_start: string | null;
  planting_window_end: string | null;
  planning_basis: string | null;
  source_ids: string[];
  activities: SavedPlanActivity[];
  finance: {
    area_acres: ApiDecimal;
    line_items: Array<Record<string, unknown>>;
    total_cost_bdt: ApiDecimal;
    expected_production_kg: ApiDecimal;
    selling_price_bdt_per_kg: ApiDecimal;
    revenue_bdt: ApiDecimal;
    net_profit_bdt: ApiDecimal;
    roi_percent: ApiDecimal | null;
    break_even_price_bdt_per_kg: ApiDecimal | null;
    break_even_yield_kg: ApiDecimal | null;
    assumptions: string[];
    formula_version: string;
  };
}

export async function getSavedPlans(signal?: AbortSignal): Promise<SavedPlanSummary[]> {
  const response = await requestJson<{ plans: SavedPlanSummary[] }>("/api/v1/plans", {
    signal,
  });
  return response.plans;
}

export function getSavedPlan(planId: string, signal?: AbortSignal) {
  return requestJson<SavedPlanDetail>(`/api/v1/plans/${encodeURIComponent(planId)}`, {
    signal,
  });
}
