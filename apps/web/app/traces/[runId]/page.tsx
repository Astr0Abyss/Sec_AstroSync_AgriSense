import type { Metadata } from "next";

import { PageHeader } from "@/components/page-header";
import { LiveAgentTrace } from "@/components/trace/live-agent-trace";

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
        description="This live judge-facing timeline reads persisted graph nodes, sanitized tool outputs, source metadata, statuses, and timings from the existing trace API."
        eyebrow={`Judge view · ${runId}`}
        title="Inspect the work, not private reasoning."
      />
      <LiveAgentTrace runId={runId} />
    </div>
  );
}
