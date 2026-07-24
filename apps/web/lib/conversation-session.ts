import type { FarmerIntake } from "@/lib/agent-api";

export const TIER0_SESSION_KEY = "agrisense:tier0-conversation:v1";

export interface Tier0ConversationSession {
  version: 1;
  conversation_id: string | null;
  run_id: string | null;
  intake: FarmerIntake;
  planting_date: string;
}

export function loadTier0Session(
  storage: Storage = window.sessionStorage,
): Tier0ConversationSession | null {
  try {
    const raw = storage.getItem(TIER0_SESSION_KEY);
    if (!raw) {
      return null;
    }
    const value = JSON.parse(raw) as unknown;
    if (!isSession(value)) {
      storage.removeItem(TIER0_SESSION_KEY);
      return null;
    }
    return value;
  } catch {
    return null;
  }
}

export function saveTier0Session(
  session: Tier0ConversationSession,
  storage: Storage = window.sessionStorage,
): void {
  try {
    storage.setItem(TIER0_SESSION_KEY, JSON.stringify(session));
  } catch {
    // Private browsing or a storage policy may disable session persistence.
  }
}

export function clearTier0Session(
  storage: Storage = window.sessionStorage,
): void {
  try {
    storage.removeItem(TIER0_SESSION_KEY);
  } catch {
    // Private browsing or a storage policy may disable session persistence.
  }
}

function isSession(value: unknown): value is Tier0ConversationSession {
  if (!value || typeof value !== "object") {
    return false;
  }
  const candidate = value as Record<string, unknown>;
  return (
    candidate.version === 1 &&
    isNullableString(candidate.conversation_id) &&
    isNullableString(candidate.run_id) &&
    Boolean(candidate.intake) &&
    typeof candidate.intake === "object" &&
    !Array.isArray(candidate.intake) &&
    typeof candidate.planting_date === "string"
  );
}

function isNullableString(value: unknown): boolean {
  return value === null || typeof value === "string";
}
