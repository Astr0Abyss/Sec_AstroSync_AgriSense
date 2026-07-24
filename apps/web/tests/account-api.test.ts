import { beforeEach, describe, expect, it, vi } from "vitest";

import { signOut, signUp } from "@/lib/account-api";
import { getAccountToken, saveAccountToken } from "@/lib/auth-session";

const profile = {
  user_id: "00000000-0000-0000-0000-000000000001",
  farm_id: "00000000-0000-0000-0000-000000000002",
  display_name: "Test Farmer",
  phone_e164: "+8801812345678",
  mobile_operator: "robi" as const,
  preferred_language: "en",
  location: "Mithapukur, Rangpur",
  farm_size_value: "2",
  farm_size_unit: "acre" as const,
  soil_type: "loam" as const,
  water_availability: "reliable" as const,
  budget_bdt: "90000",
  target_season: "Rabi" as const,
};

describe("farmer account API", () => {
  beforeEach(() => {
    window.sessionStorage.clear();
    vi.restoreAllMocks();
  });

  it("stores only the opaque session token after signup", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          access_token: "opaque-session-token",
          token_type: "bearer",
          expires_in_seconds: 3600,
          profile,
        }),
        { status: 201, headers: { "Content-Type": "application/json" } },
      ),
    );
    vi.stubGlobal("fetch", fetchMock);

    await signUp({
      ...profile,
      phone: "01812345678",
      password: "strong-password",
    });

    expect(getAccountToken()).toBe("opaque-session-token");
    expect(window.sessionStorage.length).toBe(1);
  });

  it("sends the bearer token for signout and clears it", async () => {
    saveAccountToken("opaque-session-token");
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ signed_out: true }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await signOut();

    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/auth/signout",
      expect.objectContaining({
        headers: expect.objectContaining({
          Authorization: "Bearer opaque-session-token",
        }),
      }),
    );
    expect(getAccountToken()).toBeNull();
  });
});
