import { API_BASE_URL } from "@/lib/agent-api";
import { getAccountToken } from "@/lib/auth-session";

export interface DiseasePrediction {
  label: string;
  display_name: string;
  crop: string;
  condition: string;
  confidence: number;
  confidence_percent: number;
}

export interface DiseaseScreeningResult {
  plan_id: string | null;
  expected_crop: string | null;
  crop_matches_plan: boolean | null;
  top_prediction: DiseasePrediction;
  alternatives: DiseasePrediction[];
  severity: "healthy" | "watch" | "urgent";
  summary: string;
  recommended_action: string;
  requires_another_photo: boolean;
  reply: string;
  safety_note: string;
  image_stored: false;
  model: {
    name: string;
    input_size: number;
    number_of_classes: number;
  };
}

export async function screenLeafImage(
  image: File,
  context: { planId?: string; conversationId?: string },
  signal?: AbortSignal,
): Promise<DiseaseScreeningResult> {
  const token = getAccountToken();
  if (!token) {
    throw new Error("Please sign in before checking a crop leaf.");
  }
  const body = new FormData();
  body.append("image", image);
  if (context.planId) body.append("plan_id", context.planId);
  if (context.conversationId) body.append("conversation_id", context.conversationId);
  const response = await fetch(`${API_BASE_URL}/api/v1/disease/screen`, {
    method: "POST",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${token}`,
    },
    body,
    signal,
  });
  if (!response.ok) {
    const fallback = `Leaf screening failed (${response.status}).`;
    try {
      const payload = (await response.json()) as {
        error?: { message?: string };
        detail?: string;
      };
      throw new Error(payload.error?.message || payload.detail || fallback);
    } catch (caught) {
      if (caught instanceof Error && caught.message !== fallback) throw caught;
      throw new Error(fallback);
    }
  }
  return (await response.json()) as DiseaseScreeningResult;
}
