export type AgentRunStatus =
  | "queued"
  | "running"
  | "waiting_for_input"
  | "completed"
  | "failed"
  | "cancelled";

export type AgentStepStatus =
  | "started"
  | "completed"
  | "failed"
  | "skipped"
  | "retrying";

export type WeatherRiskCode =
  | "heavy_rain"
  | "moderate_rain"
  | "irrigation_reduction"
  | "fertilizer_avoidance"
  | "high_wind"
  | "high_temperature"
  | "stale_weather_data";

export type CalendarActivityType =
  | "preparation"
  | "planting"
  | "fertilizer"
  | "irrigation"
  | "harvest";

export type ProgressEventType =
  | "intake_started"
  | "missing_fields_detected"
  | "location_confirmed"
  | "weather_fetched"
  | "rag_retrieved"
  | "crops_ranked"
  | "crop_selection_required"
  | "season_plan_created"
  | "finance_calculated"
  | "final_response_created"
  | "completed"
  | "failed"
  | "run.started"
  | "node.started"
  | "node.completed"
  | "node.failed"
  | "tool.started"
  | "tool.completed"
  | "tool.failed"
  | "input.required"
  | "run.completed"
  | "run.failed";

export type ApiDecimal = string | number;
export type DataOrigin =
  | "live"
  | "cached"
  | "fallback"
  | "estimated"
  | "unavailable";
export type IntakeField =
  | "location"
  | "farm_size"
  | "soil_type"
  | "water_availability"
  | "budget"
  | "target_season";

export interface FarmSizeInput {
  value: ApiDecimal;
  unit: "acre" | "hectare" | "bigha" | "decimal";
}

export interface FarmerIntake {
  location?: string | null;
  farm_size?: FarmSizeInput | null;
  soil_type?: string | null;
  water_availability?: string | null;
  budget?: ApiDecimal | null;
  target_season?: "Rabi" | "Kharif 1" | "Kharif 2" | null;
}

export interface LocationCandidate {
  display_name: string;
  latitude: number;
  longitude: number;
  place_type?: string | null;
  importance?: number | null;
}

export interface CropScoreBreakdown {
  season: ApiDecimal;
  soil: ApiDecimal;
  water: ApiDecimal;
  location: ApiDecimal;
  budget: ApiDecimal;
  weather: ApiDecimal;
  profitability: ApiDecimal;
}

export interface RankedCrop {
  rank: number;
  crop_id: string;
  crop: string;
  suitability_score: ApiDecimal;
  score_breakdown: CropScoreBreakdown;
  water_need_mm: ApiDecimal;
  risk_level: string;
  weather_risk_codes: WeatherRiskCode[];
  estimated_cost_bdt: ApiDecimal;
  estimated_profit_bdt: ApiDecimal;
  expected_yield_kg: ApiDecimal;
  cost_per_acre_bdt: ApiDecimal;
  budget_status: "WITHIN_BUDGET" | "OVER_BUDGET";
  budget_gap_bdt: ApiDecimal;
  affordable_area_acres: ApiDecimal;
  assumptions: string[];
  source_ids: string[];
  data_origin: DataOrigin;
}

export interface AgentCitation {
  chunk_id: string;
  source_ids: string[];
  source_title: string;
  organization: string;
  source_url?: string | null;
  similarity_score: number;
  data_origin: DataOrigin;
}

export interface SeasonActivity {
  sequence: number;
  activity_type: CalendarActivityType;
  title: string;
  scheduled_date: string | null;
  timing_window: string;
  quantity: ApiDecimal | null;
  unit: string | null;
  source_ids: string[];
  weather_affected: boolean;
  weather_risk_codes: WeatherRiskCode[];
  assumptions: string[];
}

export interface SeasonPlan {
  crop_id: string;
  crop: string;
  season: string;
  planting_date: string | null;
  harvest_date: string | null;
  planting_window_start: string;
  planting_window_end: string;
  planning_basis: string;
  normalized_area_acres: ApiDecimal;
  activities: SeasonActivity[];
  source_ids: string[];
  assumptions: string[];
  data_origin: DataOrigin;
  deterministic_policy_version: string;
}

export interface FinanceLineItem {
  record_id: string;
  category: string;
  item_name: string;
  amount_bdt_per_acre: ApiDecimal;
  amount_bdt: ApiDecimal;
  included_in_total: boolean;
  source_ids: string[];
}

export interface FinanceProjection {
  crop_id: string;
  crop: string;
  normalized_area_acres: ApiDecimal;
  line_items: FinanceLineItem[];
  subtotal_bdt: ApiDecimal;
  total_cost_bdt: ApiDecimal;
  expected_yield_kg_per_acre: ApiDecimal;
  expected_production_kg: ApiDecimal;
  selling_price_bdt_per_kg: ApiDecimal;
  revenue_bdt: ApiDecimal;
  net_profit_bdt: ApiDecimal;
  roi_percent: ApiDecimal;
  break_even_price_bdt_per_kg: ApiDecimal;
  break_even_yield_total_kg: ApiDecimal;
  break_even_yield_kg_per_acre: ApiDecimal;
  cost_per_acre_bdt: ApiDecimal;
  farmer_budget_bdt: ApiDecimal | null;
  budget_status: "WITHIN_BUDGET" | "OVER_BUDGET" | null;
  budget_gap_bdt: ApiDecimal | null;
  affordable_area_acres: ApiDecimal | null;
  source_ids: string[];
  assumptions: string[];
  data_origin: DataOrigin;
  formula_version: string;
}

export interface WeatherEvidence {
  observed_at: string;
  temperature_c: ApiDecimal;
  forecast_precipitation_mm: ApiDecimal;
  max_daily_rain_mm: ApiDecimal;
  max_wind_kph: ApiDecimal;
  is_stale: boolean;
  provider?: string;
  attribution?: string;
  data_origin: DataOrigin;
}

export interface FinanceRecalculationRequest {
  crop_id: string;
  farm_size: ApiDecimal;
  farm_size_unit: "acre";
  budget_bdt?: ApiDecimal | null;
  cost_overrides_bdt_per_acre: Record<string, ApiDecimal>;
  expected_yield_kg_per_acre: ApiDecimal;
  selling_price_bdt_per_kg: ApiDecimal;
}

export type EmptyAgentSafeOutput = Record<string, never>;

export interface IntakeFollowUpSafeOutput {
  message: string;
  missing_fields: string[];
  requested_field: IntakeField | null;
  collected_intake?: FarmerIntake;
  data_origins?: Record<string, DataOrigin>;
}

export interface LocationConfirmationSafeOutput {
  type: "location_confirmation";
  message: string;
  candidates: LocationCandidate[];
  collected_intake?: FarmerIntake;
  data_origins?: Record<string, DataOrigin>;
}

export interface CropSelectionSafeOutput {
  type: "crop_selection";
  message: string;
  crops: RankedCrop[];
  weather: WeatherEvidence;
  citations: AgentCitation[];
  evidence_warning: string | null;
  collected_intake?: FarmerIntake;
  data_origins?: Record<string, DataOrigin>;
}

export interface CropRankingResponse {
  evaluated_crop_count: number;
  ranked_crops: RankedCrop[];
  blocked_crops: Record<string, string>;
  deterministic_policy_version: string;
}

export interface CompletedAgentSafeOutput {
  message: string;
  highlights: string[];
  evidence_warning: string | null;
  selected_crop_id: string;
  crop_ranking: CropRankingResponse;
  season_plan: SeasonPlan;
  finance: FinanceProjection;
  weather: WeatherEvidence;
  citations: AgentCitation[];
  source_ids: string[];
  collected_intake?: FarmerIntake;
  data_origins?: Record<string, DataOrigin>;
}

export interface FailedAgentSafeOutput {
  message: string;
  retryable: boolean;
  error_code: string;
  collected_intake?: FarmerIntake;
  data_origins?: Record<string, DataOrigin>;
}

export type AgentSafeOutput =
  | EmptyAgentSafeOutput
  | IntakeFollowUpSafeOutput
  | LocationConfirmationSafeOutput
  | CropSelectionSafeOutput
  | CompletedAgentSafeOutput
  | FailedAgentSafeOutput;

export interface AgentRun {
  run_id: string;
  conversation_id: string;
  status: AgentRunStatus;
  safe_output: AgentSafeOutput;
  error_code: string | null;
  error_message: string | null;
  provider: string | null;
  model: string | null;
  fallback_reason: string | null;
}

export interface ProgressEvent {
  event: ProgressEventType;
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
  status: AgentStepStatus;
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

export interface AcceptedRun {
  run_id: string;
  status: AgentRunStatus;
  stream_url: string;
}

const configuredBase =
  process.env.NODE_ENV === "development"
    ? ""
    : process.env.NEXT_PUBLIC_API_URL?.trim();
export const API_BASE_URL = (configuredBase || "").replace(/\/$/, "");

export async function requestJson<T>(
  path: string,
  init?: RequestInit,
): Promise<T> {
  const accountToken = getAccountToken();
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      Accept: "application/json",
      "Content-Type": "application/json",
      ...(accountToken ? { Authorization: `Bearer ${accountToken}` } : {}),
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

export async function createConversation(signal?: AbortSignal): Promise<string> {
  const response = await requestJson<{
    conversation_id: string;
    thread_id: string;
  }>("/api/v1/conversations", {
    method: "POST",
    body: JSON.stringify({ language: "en" }),
    signal,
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
  signal?: AbortSignal,
  replyToField?: IntakeField,
): Promise<AcceptedRun> {
  return requestJson<AcceptedRun>("/api/v1/agent/runs", {
    method: "POST",
    body: JSON.stringify({
      conversation_id: conversationId,
      message,
      language: "en",
      intake,
      planting_date: plantingDate || undefined,
      reply_to_field: replyToField,
    }),
    signal,
  });
}

export function confirmLocation(
  conversationId: string,
  location: LocationCandidate,
  signal?: AbortSignal,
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
          provider: "Nominatim / OpenStreetMap",
        },
      }),
      signal,
    },
  );
}

export function selectCrop(
  conversationId: string,
  cropId: string,
  signal?: AbortSignal,
): Promise<AcceptedRun> {
  return requestJson<AcceptedRun>(
    `/api/v1/conversations/${conversationId}/select-crop`,
    {
      method: "POST",
      body: JSON.stringify({ crop_id: cropId }),
      signal,
    },
  );
}

export function getAgentRun(
  runId: string,
  signal?: AbortSignal,
): Promise<AgentRun> {
  return requestJson<AgentRun>(`/api/v1/agent/runs/${runId}`, { signal });
}

export function getAgentTrace(
  runId: string,
  signal?: AbortSignal,
): Promise<AgentTrace> {
  return requestJson<AgentTrace>(`/api/v1/agent/runs/${runId}/trace`, {
    signal,
  });
}

export function recalculateFinance(
  payload: FinanceRecalculationRequest,
  signal?: AbortSignal,
): Promise<FinanceProjection> {
  return requestJson<FinanceProjection>("/api/v1/finance/recalculate", {
    method: "POST",
    body: JSON.stringify(payload),
    signal,
  });
}

export interface StreamProgressOptions {
  signal?: AbortSignal;
  lastEventId?: number;
}

export async function streamProgress(
  streamUrl: string,
  onEvent: (event: ProgressEvent) => void,
  options: StreamProgressOptions = {},
): Promise<void> {
  const absoluteUrl = streamUrl.startsWith("http")
    ? streamUrl
    : `${API_BASE_URL}${streamUrl}`;
  const accountToken = getAccountToken();
  const response = await fetch(absoluteUrl, {
    headers: {
      Accept: "text/event-stream",
      ...(accountToken ? { Authorization: `Bearer ${accountToken}` } : {}),
      ...(options.lastEventId === undefined
        ? {}
        : { "Last-Event-ID": String(options.lastEventId) }),
    },
    signal: options.signal,
  });
  if (!response.ok || !response.body) {
    throw new Error(`Progress stream failed (${response.status}).`);
  }
  const contentType = response.headers.get("content-type") || "";
  if (!contentType.toLowerCase().startsWith("text/event-stream")) {
    throw new Error("Progress stream returned an invalid content type.");
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let finished = false;
  let aborted = false;
  const abortReader = () => {
    aborted = true;
    void reader.cancel(options.signal?.reason).catch(() => undefined);
  };
  options.signal?.addEventListener("abort", abortReader, { once: true });

  try {
    while (true) {
      const { value, done } = await reader.read();
      if (aborted || options.signal?.aborted) {
        throw (
          options.signal?.reason ||
          new DOMException("The progress stream was aborted.", "AbortError")
        );
      }
      buffer += decoder.decode(value, { stream: !done });
      buffer = normalizeSseNewlines(buffer, done);
      const frames = buffer.split("\n\n");
      buffer = frames.pop() || "";
      if (done && buffer.trim()) {
        frames.push(buffer);
        buffer = "";
      }
      for (const frame of frames) {
        const event = parseProgressFrame(frame);
        if (event) {
          onEvent(event);
        }
      }
      if (done) {
        finished = true;
        break;
      }
    }
  } finally {
    options.signal?.removeEventListener("abort", abortReader);
    if (!finished) {
      await reader.cancel().catch(() => undefined);
    }
    reader.releaseLock();
  }
}

function normalizeSseNewlines(value: string, final: boolean): string {
  const normalizedPairs = value.replaceAll("\r\n", "\n");
  return final
    ? normalizedPairs.replaceAll("\r", "\n")
    : normalizedPairs.replace(/\r(?!$)/g, "\n");
}

function parseProgressFrame(frame: string): ProgressEvent | null {
  const data = frame
    .split("\n")
    .filter((line) => line === "data" || line.startsWith("data:"))
    .map((line) => (line === "data" ? "" : line.slice(5).trimStart()))
    .join("\n");
  if (!data) {
    return null;
  }
  try {
    return JSON.parse(data) as ProgressEvent;
  } catch {
    throw new Error("Progress stream contained an invalid event.");
  }
}

export async function waitForAgentRun(
  runId: string,
  options: {
    signal?: AbortSignal;
    timeoutMs?: number;
    intervalMs?: number;
  } = {},
): Promise<AgentRun> {
  const timeoutMs = options.timeoutMs ?? 90_000;
  const intervalMs = options.intervalMs ?? 1_500;
  const deadline = Date.now() + timeoutMs;
  let run = await getAgentRun(runId, options.signal);
  while (run.status === "queued" || run.status === "running") {
    if (Date.now() >= deadline) {
      throw new Error("The agent run did not settle before the retry timeout.");
    }
    await abortableDelay(intervalMs, options.signal);
    run = await getAgentRun(runId, options.signal);
  }
  return run;
}

function abortableDelay(delayMs: number, signal?: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) {
      reject(signal.reason);
      return;
    }
    const onAbort = () => {
      clearTimeout(timer);
      reject(signal?.reason);
    };
    const timer = setTimeout(() => {
      signal?.removeEventListener("abort", onAbort);
      resolve();
    }, delayMs);
    signal?.addEventListener("abort", onAbort, { once: true });
  });
}

export function isAbortError(error: unknown): boolean {
  return (
    (error instanceof DOMException && error.name === "AbortError") ||
    (error instanceof Error && error.name === "AbortError")
  );
}
import { getAccountToken } from "@/lib/auth-session";
