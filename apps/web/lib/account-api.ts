import { API_BASE_URL } from "@/lib/agent-api";
import {
  clearAccountToken,
  getAccountToken,
  saveAccountToken,
} from "@/lib/auth-session";

export const SOIL_TYPES = [
  "loam",
  "clay loam",
  "sandy loam",
  "silt loam",
  "clay",
  "silty clay",
  "organic",
  "light clay",
] as const;
export const WATER_OPTIONS = [
  "rainfed",
  "limited",
  "moderate",
  "reliable",
] as const;
export const SEASON_OPTIONS = ["Rabi", "Kharif 1", "Kharif 2"] as const;
export const FARM_UNITS = ["acre", "hectare", "bigha", "decimal"] as const;

export interface AccountProfileInput {
  display_name: string;
  preferred_language: string;
  location: string;
  farm_size_value: string;
  farm_size_unit: (typeof FARM_UNITS)[number];
  soil_type: (typeof SOIL_TYPES)[number];
  water_availability: (typeof WATER_OPTIONS)[number];
  budget_bdt: string;
  target_season: (typeof SEASON_OPTIONS)[number];
}

export interface AccountProfile extends AccountProfileInput {
  user_id: string;
  farm_id: string;
  phone_e164: string;
  mobile_operator: "robi" | "airtel";
}

interface AuthSession {
  access_token: string;
  token_type: "bearer";
  expires_in_seconds: number;
  profile: AccountProfile;
}

async function accountRequest<T>(
  path: string,
  init: RequestInit,
  authenticated = false,
): Promise<T> {
  const token = authenticated ? getAccountToken() : null;
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      Accept: "application/json",
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...init.headers,
    },
  });
  if (!response.ok) {
    const fallback = `Request failed (${response.status}).`;
    try {
      const payload = (await response.json()) as {
        error?: { message?: string };
        detail?: string;
      };
      throw new Error(payload.error?.message || payload.detail || fallback);
    } catch (error) {
      if (error instanceof Error && error.message !== fallback) throw error;
      throw new Error(fallback);
    }
  }
  return (await response.json()) as T;
}

export async function signUp(
  input: AccountProfileInput & { phone: string; password: string },
): Promise<AccountProfile> {
  const session = await accountRequest<AuthSession>("/api/v1/auth/signup", {
    method: "POST",
    body: JSON.stringify(input),
  });
  saveAccountToken(session.access_token);
  return session.profile;
}

export async function signIn(phone: string, password: string): Promise<AccountProfile> {
  const session = await accountRequest<AuthSession>("/api/v1/auth/signin", {
    method: "POST",
    body: JSON.stringify({ phone, password }),
  });
  saveAccountToken(session.access_token);
  return session.profile;
}

export function getProfile(signal?: AbortSignal): Promise<AccountProfile> {
  return accountRequest<AccountProfile>(
    "/api/v1/profile",
    { method: "GET", signal },
    true,
  );
}

export function updateProfile(input: AccountProfileInput): Promise<AccountProfile> {
  return accountRequest<AccountProfile>(
    "/api/v1/profile",
    { method: "PUT", body: JSON.stringify(input) },
    true,
  );
}

export async function signOut(): Promise<void> {
  try {
    await accountRequest("/api/v1/auth/signout", { method: "POST" }, true);
  } finally {
    clearAccountToken();
  }
}
