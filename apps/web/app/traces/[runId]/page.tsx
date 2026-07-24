import type { Metadata } from "next";

import { FixtureNotice } from "@/components/fixture-notice";
import { PageHeader } from "@/components/page-header";
import { AgentTrace } from "@/components/trace/agent-trace";

export const metadata: Metadata = {
  title: "Agent trace",
};

export default async function TracePage({
  params,
}: {
  params: Promise<{ runId: string }>;
}) {
  const { runId } = await params;

  return (
    <div className="page">
      <PageHeader
        description="A judge-facing run timeline exposes graph nodes, sanitized tool inputs, preserved weather values, retrieval metadata, calculations, timings, and the final provider."
        eyebrow={`Judge view · ${runId}`}
        title="Inspect the work, not private reasoning."
      />
      <FixtureNotice>
        This route replays contract-shaped progress events with local timers. It
        does not open the planned SSE endpoint or claim that a graph run
        occurred.
      </FixtureNotice>
      <AgentTrace />
    </div>
  );
}
