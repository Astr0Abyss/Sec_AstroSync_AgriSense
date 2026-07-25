import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { AppShell } from "@/components/app-shell";
import AdvancedToolsPage from "@/app/advanced/page";
import { IntakeChat } from "@/components/chat/intake-chat";
import { PostPlanAssistant } from "@/components/chat/post-plan-assistant";
import { saveAccountToken } from "@/lib/auth-session";
import {
  financeProjection,
  seasonPlan,
} from "@/tests/fixtures/tier0-results";

const profile = {
  user_id: "00000000-0000-0000-0000-000000000001",
  farm_id: "00000000-0000-0000-0000-000000000002",
  display_name: "Test Farmer",
  phone_e164: "+8801812345678",
  mobile_operator: "robi",
  preferred_language: "en",
  location: "Mithapukur, Rangpur",
  farm_size_value: "2",
  farm_size_unit: "acre",
  soil_type: "loam",
  water_availability: "reliable",
  budget_bdt: "90000",
  target_season: "Rabi",
};

function jsonResponse(value: unknown): Response {
  return new Response(JSON.stringify(value), {
    status: 200,
    headers: { "Content-Type": "application/json" },
  });
}

beforeEach(() => {
  window.sessionStorage.clear();
  vi.restoreAllMocks();
});

afterEach(cleanup);

describe("authenticated farmer experience", () => {
  it("requires signup before showing the advanced planning tools", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    render(<AdvancedToolsPage />);

    expect(
      await screen.findByRole("heading", {
        name: "Please sign up to use the planning laboratory.",
      }),
    ).toBeVisible();
    expect(screen.getByRole("link", { name: "Sign up" })).toHaveAttribute(
      "href",
      "/signup",
    );
    expect(
      screen.queryByRole("button", { name: "Run finance scenario" }),
    ).toBeNull();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("runs an authenticated advanced scenario without OTP or payment", async () => {
    saveAccountToken("opaque-session-token");
    const fetchMock = vi.fn((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/api/v1/profile")) return Promise.resolve(jsonResponse(profile));
      if (url.endsWith("/api/v1/advanced/crops")) {
        return Promise.resolve(
          jsonResponse({
            crops: [
              {
                crop_id: "mustard",
                crop: "Mustard",
                crop_name_bn: null,
                primary_season: "Rabi",
                evidence_chunk_count: 1,
              },
            ],
            source: "neon_pgvector",
            selection_policy: "validated",
          }),
        );
      }
      return Promise.resolve(jsonResponse({
        baseline: {
          total_cost_bdt: "50000",
          revenue_bdt: "70000",
          net_profit_bdt: "20000",
          roi_percent: "40",
        },
        scenario: {
          total_cost_bdt: "55000",
          revenue_bdt: "73500",
          net_profit_bdt: "18500",
          roi_percent: "33.64",
        },
        comparison: {
          cost_bdt: "5000",
          production_kg: "0",
          revenue_bdt: "3500",
          net_profit_bdt: "-1500",
          roi_percentage_points: "-6.36",
          break_even_price_bdt_per_kg: "27.5",
        },
        advisories: ["Scenario calculated deterministically."],
        source_ids: ["finance-source-1"],
        formula_version: "deterministic-scenario-v1",
      }));
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<AdvancedToolsPage />);
    fireEvent.click(
      await screen.findByRole("button", {
        name: "Run finance scenario",
      }),
    );

    expect(await screen.findByText("Scenario result")).toBeVisible();
    expect(screen.getByText("BDT 18,500.00")).toBeVisible();
    expect(screen.queryByLabelText("OTP")).toBeNull();
    expect(screen.queryByRole("button", { name: /charge/i })).toBeNull();
  });

  it("replaces sign-in navigation as soon as an account session is saved", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse(profile)));
    render(
      <AppShell>
        <p>Workspace</p>
      </AppShell>,
    );

    expect(screen.getByRole("link", { name: "Sign in" })).toBeVisible();
    saveAccountToken("opaque-session-token");

    expect(
      await screen.findByRole("link", { name: "Test Farmer" }),
    ).toHaveAttribute("href", "/profile");
    expect(screen.queryByRole("link", { name: "Sign in" })).toBeNull();
  });

  it("loads all saved farm details into a new chatbot conversation", async () => {
    saveAccountToken("opaque-session-token");
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse(profile)));

    render(<IntakeChat />);

    expect(await screen.findByText("6 of 6 supplied")).toBeVisible();
    expect(screen.getByDisplayValue("Mithapukur, Rangpur")).toBeVisible();
    expect(screen.getByDisplayValue("2")).toBeVisible();
    expect(
      screen.getByText("Test Farmer's saved farm profile is loaded into this conversation."),
    ).toBeVisible();
  });
});

describe("post-plan conversation", () => {
  it("uses calendar activities for schedules and real farm values for scenarios", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({
        baseline: {
          total_cost_bdt: "50000",
          revenue_bdt: "108000",
          net_profit_bdt: "58000",
          roi_percent: "116",
        },
        scenario: {
          total_cost_bdt: "55000",
          revenue_bdt: "113400",
          net_profit_bdt: "58400",
          roi_percent: "106.18",
        },
        comparison: {
          cost_bdt: "5000",
          production_kg: "0",
          revenue_bdt: "5400",
          net_profit_bdt: "400",
          roi_percentage_points: "-9.82",
          break_even_price_bdt_per_kg: "6",
        },
        advisories: ["Rainfall sensitivity is included."],
        source_ids: ["finance-source-1"],
        formula_version: "deterministic-scenario-v1",
      }),
    );
    vi.stubGlobal("fetch", fetchMock);
    render(
      <PostPlanAssistant
        conversationId="22222222-2222-4222-8222-222222222222"
        finance={financeProjection}
        intake={{
          farm_size: { value: "2", unit: "acre" },
          budget: "90000",
        }}
        plan={{
          ...seasonPlan,
          activities: [
            ...seasonPlan.activities,
            {
              sequence: 3,
              activity_type: "fertilizer",
              title: "Apply validated top dressing",
              scheduled_date: "2026-12-01",
              timing_window: "16 days after planting",
              quantity: "20",
              unit: "kg",
              source_ids: ["calendar-source-3"],
              weather_affected: true,
              weather_risk_codes: ["fertilizer_avoidance"],
              assumptions: [],
            },
          ],
        }}
        selectedCropId="mustard"
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Fertilizer schedule" }));
    expect(screen.getByText(/Apply validated top dressing/)).toBeVisible();

    fireEvent.click(screen.getByRole("button", { name: "Run scenario" }));
    expect(await screen.findByText(/Scenario net profit: BDT 58,400\.00/)).toBeVisible();
    expect(screen.getByText(/scenario ROI is 106\.18%/)).toBeVisible();
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    const request = fetchMock.mock.calls[0]?.[1] as RequestInit;
    expect(JSON.parse(String(request.body))).toMatchObject({
      crop_id: "mustard",
      farm_size: "2",
      farm_size_unit: "acre",
      budget_bdt: "90000",
    });
  });
});
