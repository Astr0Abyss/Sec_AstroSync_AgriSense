import { render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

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

    expect(screen.getByText("2026-11-08")).toBeVisible();
    expect(screen.getByText("2027-02-20", { exact: false })).toBeVisible();
    expect(screen.getAllByText("BDT 50,000")).toHaveLength(2);
    expect(
      screen.getByText("No missing structured numeric values were substituted."),
    ).toBeVisible();
    expect(screen.getByText("Official mustard production guide")).toBeVisible();
    expect(
      screen.getByText("11111111-1111-4111-8111-111111111111"),
    ).toBeVisible();
  });
});
