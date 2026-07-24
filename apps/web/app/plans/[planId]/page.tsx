import type { Metadata } from "next";
import Link from "next/link";

import { SeasonCalendar } from "@/components/calendar/season-calendar";
import { FinancialProjection } from "@/components/finance/financial-projection";
import { FixtureNotice } from "@/components/fixture-notice";
import { PageHeader } from "@/components/page-header";

export const metadata: Metadata = {
  title: "Season plan",
};

export default async function PlanPage({
  params,
}: {
  params: Promise<{ planId: string }>;
}) {
  const { planId } = await params;

  return (
    <div className="page">
      <PageHeader
        actions={
          <Link className="secondary-button" href="/traces/demo-run">
            Inspect supporting trace
          </Link>
        }
        description="The selected crop becomes a dated, sourced season timeline and an itemized financial projection that keeps backend-owned calculations visible."
        eyebrow={`Step 3 · Plan ${planId}`}
        title="Mustard · Rabi 2026–27"
      />
      <FixtureNotice>
        Dates, quantities, costs, citations, formulas, and outcomes are
        illustrative fixtures. The UI performs no authoritative agronomic,
        date, or financial calculation.
      </FixtureNotice>
      <div className="plan-summary">
        <div>
          <span>Selected crop</span>
          <strong>Mustard · সরিষা</strong>
        </div>
        <div>
          <span>Farm area</span>
          <strong>1.00 acre</strong>
        </div>
        <div>
          <span>Sowing window</span>
          <strong>02–07 Nov 2026</strong>
        </div>
        <div>
          <span>Evidence</span>
          <strong>3 fixture sources</strong>
        </div>
      </div>
      <SeasonCalendar />
      <FinancialProjection />
    </div>
  );
}
