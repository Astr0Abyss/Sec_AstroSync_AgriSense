"use client";

import type { HealthResponse, ReadinessResponse } from "@agrisense/shared";
import { useCallback, useEffect, useState } from "react";

type RequestState<T> =
  | { state: "loading" }
  | { state: "available"; data: T }
  | { state: "unavailable"; message: string };

const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:3001"
).replace(/\/$/, "");

async function requestStatus<T>(
  path: string,
  signal: AbortSignal,
): Promise<RequestState<T>> {
  try {
    const response = await fetch(`${API_BASE_URL}${path}`, {
      cache: "no-store",
      headers: { Accept: "application/json" },
      signal,
    });

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }

    return { state: "available", data: (await response.json()) as T };
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      return { state: "loading" };
    }

    return {
      state: "unavailable",
      message: error instanceof Error ? error.message : "Request failed",
    };
  }
}

function StatusCard({
  description,
  label,
  status,
}: {
  description: string;
  label: string;
  status: RequestState<HealthResponse | ReadinessResponse>;
}) {
  const isReady =
    status.state === "available" &&
    (status.data.status === "ok" || status.data.status === "ready");
  const stateLabel =
    status.state === "loading"
      ? "Checking"
      : status.state === "unavailable"
        ? "Unavailable"
        : status.data.status.replaceAll("_", " ");

  return (
    <article className="system-card" aria-busy={status.state === "loading"}>
      <div className="system-card__heading">
        <span
          aria-hidden="true"
          className={`system-icon ${
            status.state === "loading"
              ? "system-icon--loading"
              : isReady
                ? "system-icon--ready"
                : "system-icon--unavailable"
          }`}
        >
          {status.state === "loading" ? "…" : isReady ? "✓" : "!"}
        </span>
        <span
          className={`status-pill ${
            status.state === "loading"
              ? "status-pill--checking"
              : isReady
                ? "status-pill--available"
                : "status-pill--unavailable"
          }`}
        >
          {stateLabel}
        </span>
      </div>
      <h2>{label}</h2>
      <p>{description}</p>
      {status.state === "loading" ? (
        <div className="status-skeleton" aria-label="Loading system status">
          <span />
          <span />
          <span />
        </div>
      ) : null}
      {status.state === "unavailable" ? (
        <div className="status-error" role="status">
          <strong>The API could not be reached.</strong>
          <span>
            {status.message}. Confirm the backend and NEXT_PUBLIC_API_URL.
          </span>
        </div>
      ) : null}
      {status.state === "available" && "checks" in status.data ? (
        <dl className="readiness-checks">
          {Object.entries(status.data.checks).map(([name, value]) => (
            <div key={name}>
              <dt>{name.replaceAll("_", " ")}</dt>
              <dd>{value.replaceAll("_", " ")}</dd>
            </div>
          ))}
        </dl>
      ) : null}
    </article>
  );
}
export function SystemStatus() {
  const [health, setHealth] = useState<RequestState<HealthResponse>>({
    state: "loading",
  });
  const [readiness, setReadiness] = useState<RequestState<ReadinessResponse>>({
    state: "loading",
  });
  const [refreshKey, setRefreshKey] = useState(0);

  const refresh = useCallback(() => {
    setHealth({ state: "loading" });
    setReadiness({ state: "loading" });
    setRefreshKey((current) => current + 1);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    let active = true;

    void Promise.all([
      requestStatus<HealthResponse>("/health", controller.signal),
      requestStatus<ReadinessResponse>("/ready", controller.signal),
    ]).then(([healthResult, readinessResult]) => {
      if (active) {
        setHealth(healthResult);
        setReadiness(readinessResult);
      }
    });

    return () => {
      active = false;
      controller.abort();
    };
  }, [refreshKey]);

  return (
    <section aria-labelledby="live-status-heading">
      <div className="inline-section-heading">
        <div>
          <p className="eyebrow">Existing shared contracts</p>
          <h2 id="live-status-heading">Live API checks</h2>
        </div>
        <button className="secondary-button" onClick={refresh} type="button">
          Check again
        </button>
      </div>
      <div className="system-grid" aria-live="polite">
        <StatusCard
          description="Confirms only that the FastAPI process is alive."
          label="Backend health"
          status={health}
        />
        <StatusCard
          description="Reports safe database, model, graph, and checkpointer readiness."
          label="Application readiness"
          status={readiness}
        />
      </div>
    </section>
  );
}
