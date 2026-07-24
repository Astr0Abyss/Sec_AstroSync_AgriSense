import type { Metadata } from "next";

import { PageHeader } from "@/components/page-header";
import { StateGallery } from "@/components/states/state-gallery";
import { SystemStatus } from "@/components/system/system-status";

export const metadata: Metadata = {
  title: "System status",
};

export default function SystemPage() {
  return (
    <div className="page">
      <PageHeader
        description="Health and readiness use the existing stable shared contracts. Product screens also have clear loading, empty, error, and unavailable patterns."
        eyebrow="Operations & resilience"
        title="Know what is ready—and what is not."
      />
      <SystemStatus />
      <StateGallery />
    </div>
  );
}
