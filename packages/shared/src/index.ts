/**
 * Small, stable Phase 1 contracts shared by the web foundation.
 *
 * FastAPI's OpenAPI document remains canonical. Complex application contracts
 * should be generated from that document instead of being duplicated here.
 */

export interface HealthResponse {
  status: "ok";
}

export type ReadinessStatus = "ready" | "not_ready";

export type ReadinessCheckStatus =
  | "ok"
  | "missing"
  | "not_configured"
  | "not_checked"
  | "invalid"
  | "error";

export interface ReadinessResponse {
  status: ReadinessStatus;
  checks: Record<string, ReadinessCheckStatus>;
}

export interface ApiErrorDetail {
  code: string;
  message: string;
  retryable: boolean;
  details: Record<string, unknown>;
}

export interface StandardApiError {
  error: ApiErrorDetail;
  request_id: string;
}

export const AGENT_STATUSES = [
  "queued",
  "running",
  "waiting_for_input",
  "completed",
  "failed",
] as const;

export type AgentStatus = (typeof AGENT_STATUSES)[number];

export const TOOL_CALL_TRACE_STATUSES = [
  "success",
  "partial",
  "failed",
] as const;

export type ToolCallTraceStatus =
  (typeof TOOL_CALL_TRACE_STATUSES)[number];
