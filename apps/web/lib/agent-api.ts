export type AgentRunStatus =
  | "queued"
  | "running"
  | "waiting_for_input"
  | "completed"
  | "failed"
  | "cancelled";

export interface FarmSizeInput {
  value: number;
  unit: "acre" | "hectare" | "bigha" | "decimal";
}

export interface FarmerIntake {
  location?: string;
  farm_size?: FarmSizeInput;
  soil_type?: string;
  water_availability?: string;
  budget?: number;
  target_season?: string;
}

export interface LocationCandidate {
  display_name: string;
  latitude: string | number;
  longitude: string | number;
  provider?: string;
}

export interface RankedCrop {
  rank: number;
  crop_id: string;
  crop: string;
  suitability_score: string | number;
  score_breakdown?: Record<string, string | number>;
  water_need_mm?: string | number;
  risk_level?: string;
  weather_risk_codes?: string[];
  estimated_cost_bdt?: string | number;
  estimated_profit_bdt?: string | number;
  expected_yield_kg?: string | number;
  assumptions?: string[];
  source_ids?: string[];
}

export interface Citation {
  chunk_id: string;
  source_ids: string[];
  source_title: string;
  organization: string;
  source_url?: string | null;
  similarity_score: number;
}

export interface SeasonActivity {
  sequence: number;
  activity_type: string;
  title: string;
  scheduled_date: string;
  quantity?: string | number | null;
  unit?: string | null;
  source_ids: string[];
  weather_affected: boolean;
  weather_risk_codes: string[];
  assumptions: string[];
}

export interface SeasonPlan {
  crop_id: string;
  crop: string;
  season: string;
  planting_date: string;
  harvest_date: string;
  normalized_area_acres: string | number;
  activities: SeasonActivity[];
  source_ids: string[];
  assumptions: string[];
  deterministic_policy_version: string;
}

export interface FinanceLineItem {
  record_id: string;
  category: string;
  item_name: string;
  amount_bdt_per_acre: string | number;
  amount_bdt: string | number;
  included_in_total: boolean;
  source_ids: string[];
}

export interface FinanceProjection {
  crop_id: string;
  crop: string;
  normalized_area_acres: string | number;
  line_items: FinanceLineItem[];
  total_cost_bdt: string | number;
  expected_yield_kg_per_acre: string | number;
  expected_production_kg: string | number;
  selling_price_bdt_per_kg: string | number;
  revenue_bdt: string | number;
  net_profit_bdt: string | number;
  roi_percent: string | number;
  break_even_price_bdt_per_kg: string | number;
  break_even_yield_total_kg: string | number;
  source_ids: string[];
  assumptions: string[];
  formula_version: string;
}

export interface WeatherEvidence {
  observed_at?: string;
  temperature_c?: string | number;
  forecast_precipitation_mm?: string | number;
  max_daily_rain_mm?: string | number;
  max_wind_kph?: string | number;
  is_stale?: boolean;
}

export interface AgentSafeOutput {
  type?: "location_confirmation" | "crop_selection";
  message?: string;
  missing_fields?: string[];
  requested_field?: string;
  candidates?: LocationCandidate[];
  crops?: RankedCrop[];
  weather?: WeatherEvidence;
  citations?: Citation[];
  evidence_warning?: string | null;
  highlights?: string[];
  selected_crop_id?: string;
  crop_ranking?: {
    evaluated_crop_count: number;
    ranked_crops: RankedCrop[];
    deterministic_policy_version: string;
  };
  season_plan?: SeasonPlan;
  finance?: FinanceProjection;
  source_ids?: string[];
}

export interface AgentRun {
  run_id: string;
  conversation_id: string;
  status: AgentRunStatus;
  safe_output: AgentSafeOutput;
  error_code?: string | null;
  error_message?: string | null;
  provider?: string | null;
  model?: string | null;
  fallback_reason?: string | null;
}

export interface ProgressEvent {
  event: string;
  run_id: string;
  sequence: number;
  occurred_at: string;
  name: string;
  status: string;
  payload: Record<string, unknown>;
}

export interface TraceStep {
  sequence: number;
  step_type: string;
  name: string;
  status: string;
  safe_input: Record<string, unknown>;
  safe_output: Record<string, unknown>;
  source_metadata: Record<string, unknown>;
  duration_ms?: number | null;
  error_class?: string | null;
  error_message?: string | null;
}

export interface AgentTrace {
  run: AgentRun;
  steps: TraceStep[];
}

interface AcceptedRun {
  run_id: string;
  status: AgentRunStatus;
  stream_url: string;
}

const configuredBase = process.env.NEXT_PUBLIC_API_URL?.trim();
export const API_BASE_URL = (configuredBase || "http://127.0.0.1:3001").replace(
  /\/$/,
  "",
);

async function requestJson<T>(
  path: string,
  init?: RequestInit,
): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      Accept: "application/json",
      "Content-Type": "application/json",
      ...init?.headers,
    },
  });
  if (!response.ok) {
    let message = `Request failed (${response.status}).`;
    try {
      const payload = (await response.json()) as {
        error?: { message?: string };
        detail?: string;
      };
      message = payload.error?.message || payload.detail || message;
    } catch {
      // The status remains useful when an intermediary returns non-JSON.
    }
    throw new Error(message);
  }
  return (await response.json()) as T;
}

export async function createConversation(): Promise<string> {
  const response = await requestJson<{
    conversation_id: string;
    thread_id: string;
  }>("/api/v1/conversations", {
    method: "POST",
    body: JSON.stringify({ language: "en" }),
  });
  if (response.conversation_id !== response.thread_id) {
    throw new Error("Conversation and graph thread identifiers do not match.");
  }
  return response.conversation_id;
}

export function createAgentRun(
  conversationId: string,
  message: string,
  intake: FarmerIntake,
  plantingDate: string,
): Promise<AcceptedRun> {
  return requestJson<AcceptedRun>("/api/v1/agent/runs", {
    method: "POST",
    body: JSON.stringify({
      conversation_id: conversationId,
      message,
      language: "en",
      intake,
      planting_date: plantingDate || undefined,
    }),
  });
}

export function confirmLocation(
  conversationId: string,
  location: LocationCandidate,
): Promise<AcceptedRun> {
  return requestJson<AcceptedRun>(
    `/api/v1/conversations/${conversationId}/confirm-location`,
    {
      method: "POST",
      body: JSON.stringify({
        location: {
          display_name: location.display_name,
          latitude: location.latitude,
          longitude: location.longitude,
          provider: location.provider || "Nominatim / OpenStreetMap",
        },
      }),
    },
  );
}

export function selectCrop(
  conversationId: string,
  cropId: string,
): Promise<AcceptedRun> {
  return requestJson<AcceptedRun>(
    `/api/v1/conversations/${conversationId}/select-crop`,
    {
      method: "POST",
      body: JSON.stringify({ crop_id: cropId }),
    },
  );
}

export function getAgentRun(runId: string): Promise<AgentRun> {
  return requestJson<AgentRun>(`/api/v1/agent/runs/${runId}`);
}

export function getAgentTrace(runId: string): Promise<AgentTrace> {
  return requestJson<AgentTrace>(`/api/v1/agent/runs/${runId}/trace`);
}

export async function streamProgress(
  streamUrl: string,
  onEvent: (event: ProgressEvent) => void,
): Promise<void> {
  const absoluteUrl = streamUrl.startsWith("http")
    ? streamUrl
    : `${API_BASE_URL}${streamUrl}`;
  const response = await fetch(absoluteUrl, {
    headers: { Accept: "text/event-stream" },
  });
  if (!response.ok || !response.body) {
    throw new Error(`Progress stream failed (${response.status}).`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    buffer += decoder.decode(value, { stream: !done }).replaceAll("\r\n", "\n");
    const frames = buffer.split("\n\n");
    buffer = frames.pop() || "";
    for (const frame of frames) {
      const data = frame
        .split("\n")
        .filter((line) => line.startsWith("data:"))
        .map((line) => line.slice(5).trim())
        .join("\n");
      if (data) {
        onEvent(JSON.parse(data) as ProgressEvent);
      }
    }
    if (done) {
      break;
    }
  }
}
