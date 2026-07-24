"use client";

import { useEffect, useState } from "react";

import { TracePanel } from "@/components/chat/intake-chat";
import {
  type AgentTrace,
  getAgentTrace,
} from "@/lib/agent-api";

type TraceState =
  | { state: "loading" }
  | { state: "available"; trace: AgentTrace }
  | { state: "unavailable"; message: string };

export function LiveAgentTrace({ runId }: { runId: string }) {
  const [traceState, setTraceState] = useState<TraceState>({ state: "loading" });
  const [refreshKey, setRefreshKey] = useState(0);

  function retry() {
    setTraceState({ state: "loading" });
    setRefreshKey((current) => current + 1);
  }

  useEffect(() => {
    let active = true;
    void getAgentTrace(runId)
      .then((trace) => {
        if (active) {
          setTraceState({ state: "available", trace });
        }
      })
      .catch((error: unknown) => {
        if (active) {
          setTraceState({
            state: "unavailable",
            message: error instanceof Error ? error.message : "Trace request failed.",
          });
        }
      });

    return () => {
      active = false;
    };
  }, [refreshKey, runId]);

  if (traceState.state === "loading") {
    return (
      <section className="section-card" aria-busy="true" aria-live="polite">
        <p className="eyebrow">Live trace</p>
        <h2>Loading persisted graph steps…</h2>
      </section>
    );
  }

  if (traceState.state === "unavailable") {
    return (
      <section className="section-card runtime-error" role="alert">
        <p>{traceState.message}</p>
        <button className="secondary-button" onClick={retry} type="button">
          Retry trace
        </button>
      </section>
    );
  }

  return <TracePanel trace={traceState.trace} />;
}
