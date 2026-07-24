import type {
  AgentTrace,
  CropSelectionSafeOutput,
  FinanceProjection,
  RankedCrop,
  SeasonPlan,
} from "@/lib/agent-api";

const scoreBreakdown = {
  season: "18.00",
  soil: "17.00",
  water: "16.00",
  budget: "15.00",
  weather: "14.00",
  profitability: "12.00",
} as const;

export const rankedCrops: RankedCrop[] = ["mustard", "maize", "potato"].map(
  (crop, index) => ({
    rank: index + 1,
    crop_id: crop,
    crop: crop[0].toUpperCase() + crop.slice(1),
    suitability_score: String(92 - index * 6),
    score_breakdown: scoreBreakdown,
    water_need_mm: String(250 + index * 50),
    risk_level: index === 0 ? "low" : "moderate",
    weather_risk_codes: [],
    estimated_cost_bdt: String(50000 + index * 5000),
    estimated_profit_bdt: String(70000 - index * 5000),
    expected_yield_kg: String(900 + index * 100),
    assumptions: ["Uses confirmed farm inputs and structured crop records."],
    source_ids: [`crop-source-${index + 1}`],
  }),
);

export const cropSelectionOutput: CropSelectionSafeOutput = {
  type: "crop_selection",
  message: "Please select one of the ranked crops.",
  crops: rankedCrops,
  weather: {
    observed_at: "2026-07-24T08:00:00Z",
    temperature_c: "28.00",
    forecast_precipitation_mm: "12.00",
    max_daily_rain_mm: "7.00",
    max_wind_kph: "15.00",
    is_stale: false,
  },
  citations: [
    {
      chunk_id: "chunk-1",
      source_ids: ["rag-source-1"],
      source_title: "Official mustard production guide",
      organization: "BARI",
      source_url: "https://example.invalid/guide",
      similarity_score: 0.91,
    },
  ],
  evidence_warning: null,
};

export const seasonPlan: SeasonPlan = {
  crop_id: "mustard",
  crop: "Mustard",
  season: "Rabi",
  planting_date: "2026-11-15",
  harvest_date: "2027-02-20",
  normalized_area_acres: "1.00",
  activities: [
    {
      sequence: 1,
      activity_type: "preparation",
      title: "Prepare land",
      scheduled_date: "2026-11-08",
      quantity: null,
      unit: null,
      source_ids: ["calendar-source-1"],
      weather_affected: false,
      weather_risk_codes: [],
      assumptions: ["Seven days before planting."],
    },
    {
      sequence: 2,
      activity_type: "planting",
      title: "Plant mustard",
      scheduled_date: "2026-11-15",
      quantity: "3.00",
      unit: "kg",
      source_ids: ["calendar-source-2"],
      weather_affected: false,
      weather_risk_codes: [],
      assumptions: [],
    },
  ],
  source_ids: ["calendar-source-1", "calendar-source-2"],
  assumptions: ["Calendar dates come from structured schedule offsets."],
  deterministic_policy_version: "season-calendar-v1",
};

export const financeProjection: FinanceProjection = {
  crop_id: "mustard",
  crop: "Mustard",
  normalized_area_acres: "1.00",
  line_items: [
    {
      record_id: "cost-1",
      category: "seed",
      item_name: "Certified seed",
      amount_bdt_per_acre: "3500.00",
      amount_bdt: "3500.00",
      included_in_total: true,
      source_ids: ["finance-source-1"],
    },
  ],
  subtotal_bdt: "50000.00",
  total_cost_bdt: "50000.00",
  expected_yield_kg_per_acre: "900.00",
  expected_production_kg: "900.00",
  selling_price_bdt_per_kg: "120.00",
  revenue_bdt: "108000.00",
  net_profit_bdt: "58000.00",
  roi_percent: "116.00",
  break_even_price_bdt_per_kg: "55.56",
  break_even_yield_total_kg: "416.67",
  break_even_yield_kg_per_acre: "416.67",
  source_ids: ["finance-source-1"],
  assumptions: ["No missing structured numeric values were substituted."],
  formula_version: "deterministic-finance-v1",
};

export const agentTrace: AgentTrace = {
  run: {
    run_id: "11111111-1111-4111-8111-111111111111",
    conversation_id: "22222222-2222-4222-8222-222222222222",
    status: "completed",
    safe_output: {},
    error_code: null,
    error_message: null,
    provider: "test-provider",
    model: "test-model",
    fallback_reason: null,
  },
  steps: [
    {
      sequence: 0,
      step_type: "calculation",
      name: "rank_crops",
      status: "completed",
      safe_input: {},
      safe_output: { candidate_count: 3 },
      source_metadata: { source_ids: ["crop-source-1"] },
      duration_ms: 4,
      error_class: null,
      error_message: null,
    },
  ],
};
