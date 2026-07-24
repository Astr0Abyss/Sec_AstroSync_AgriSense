import type { Metadata } from "next";

import { FixtureNotice } from "@/components/fixture-notice";
import { PageHeader } from "@/components/page-header";
import { CropComparison } from "@/components/crops/crop-comparison";

export const metadata: Metadata = {
  title: "Crop comparison",
};

export default function RecommendationsPage() {
  return (
    <div className="page">
      <PageHeader
        description="Three choices are ranked side by side so a farmer can compare fit, water demand, risk, yield, finances, evidence, and score components."
        eyebrow="Step 2 · Recommendation"
        title="Compare the trade-offs before choosing."
      />
      <FixtureNotice>
        Scores, ranges, reasons, source counts, and weather values are isolated
        UI fixtures. They are not outputs from the crop-ranking, finance,
        weather, or RAG services.
      </FixtureNotice>
      <CropComparison />
    </div>
  );
}
