import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import {
  CropChoices,
  EvidencePanel,
  FinancePanel,
  SeasonPanel,
  TracePanel,
} from "@/components/chat/intake-chat";
import {
  agentTrace,
  cropSelectionOutput,
  financeProjection,
  rankedCrops,
  seasonPlan,
} from "@/tests/fixtures/tier0-results";

afterEach(cleanup);

describe("Tier 0 backend result views", () => {
  it("shows three ranked crops and their deterministic score breakdown", () => {
    render(
      <CropChoices
        crops={rankedCrops}
        disabled={false}
        onChoose={vi.fn()}
        weather={cropSelectionOutput.weather}
      />,
    );

    expect(screen.getAllByText(/Choose (Mustard|Maize|Potato)/)).toHaveLength(3);
    const mustardCard = screen.getByRole("heading", { name: "Mustard" }).closest("article");
    expect(mustardCard).not.toBeNull();
    expect(within(mustardCard!).getByText("Inspect score breakdown")).toBeVisible();
    expect(within(mustardCard!).getByText("profitability")).toBeInTheDocument();
  });

  it("shows dated calendar, finance values and assumptions, citations, and trace ID", () => {
    render(
      <>
        <EvidencePanel output={cropSelectionOutput} />
        <SeasonPanel plan={seasonPlan} />
        <FinancePanel finance={financeProjection} />
        <TracePanel trace={agentTrace} />
      </>,
    );

    expect(screen.getAllByText("Nov 8, 2026")).not.toHaveLength(0);
    expect(screen.getByText("Feb 20, 2027", { exact: false })).toBeVisible();
    expect(screen.getByText("BDT 50,000.00")).toBeVisible();
    expect(screen.getByText("116.00%")).toBeVisible();
    expect(
      screen.getByText("No missing structured numeric values were substituted."),
    ).toBeVisible();
    expect(screen.getByText("Official mustard production guide")).toBeVisible();
    expect(
      screen.getByText("11111111-1111-4111-8111-111111111111"),
    ).toBeVisible();
  });

  it("keeps an over-budget crop visible with gap and affordable area", () => {
    const crops = rankedCrops.map((crop) =>
      crop.crop_id === "potato"
        ? {
            ...crop,
            budget_status: "OVER_BUDGET" as const,
            budget_gap_bdt: "25000.00",
            affordable_area_acres: "0.75",
          }
        : crop,
    );

    render(
      <CropChoices
        crops={crops}
        disabled={false}
        onChoose={vi.fn()}
        weather={cropSelectionOutput.weather}
      />,
    );

    const potatoCard = screen.getByRole("heading", { name: "Potato" }).closest("article");
    expect(potatoCard).not.toBeNull();
    expect(within(potatoCard!).getByText("OVER_BUDGET")).toBeVisible();
    expect(within(potatoCard!).getByText("BDT 25,000.00")).toBeVisible();
    expect(within(potatoCard!).getByText("0.75 acres")).toBeVisible();
    expect(within(potatoCard!).getByRole("button", { name: "Over budget" })).toBeDisabled();
  });

  it("shows a planting window when no supported exact date exists", () => {
    render(
      <SeasonPanel
        plan={{
          ...seasonPlan,
          planting_date: null,
          harvest_date: null,
          planning_basis: "structured_planting_window",
          activities: seasonPlan.activities.map((activity) => ({
            ...activity,
            scheduled_date: null,
            timing_window: "14 days before the supported planting window",
          })),
        }}
      />,
    );

    expect(screen.getByText("Dated calendar from sourced planting window")).toBeVisible();
    expect(screen.getByText("November 1 → November 30")).toBeVisible();
    expect(screen.queryByText("2027-02-20", { exact: false })).not.toBeInTheDocument();
  });

  it("rounds only displayed values and labels result origins accurately", () => {
    render(
      <>
        <CropChoices
          crops={[
            {
              ...rankedCrops[0],
              estimated_cost_bdt: "1234.56789",
              affordable_area_acres: "0.333333333333",
            },
          ]}
          disabled={false}
          onChoose={vi.fn()}
          weather={{
            ...cropSelectionOutput.weather,
            data_origin: "fallback",
            temperature_c: "28.4567",
          }}
        />
        <EvidencePanel output={cropSelectionOutput} />
        <FinancePanel
          finance={{
            ...financeProjection,
            total_cost_bdt: "1234.56789",
          }}
        />
      </>,
    );

    expect(screen.getAllByText("BDT 1,234.57")).not.toHaveLength(0);
    expect(screen.getByText("0.33 acres")).toBeVisible();
    expect(screen.getByText(/fallback · 28.46 °C/)).toBeVisible();
    expect(screen.getByText(/cached · BARI/)).toBeVisible();
    expect(screen.getAllByText(/estimated ·/)).not.toHaveLength(0);
  });
});
