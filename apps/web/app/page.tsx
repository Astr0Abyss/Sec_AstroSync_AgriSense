"use client";

import type { HealthResponse, ReadinessResponse } from "@agrisense/shared";
import { useEffect, useState } from "react";

const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:3001"
).replace(/\/$/, "");

const plannedViews = [
  "Farmer Intake",
  "Crop Recommendations",
  "Season Plan",
  "Financial Projection",
  "Agent Trace",
] as const;

type RequestState<T> =
  | { state: "loading" }
  | { state: "available"; data: T }
  | { state: "unavailable"; message: string };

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
      throw new Error(`Request returned HTTP ${response.status}`);
    }

    return { state: "available", data: (await response.json()) as T };
  } catch (error) {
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
  const display =
    status.state === "loading"
      ? { className: "checking", label: "Checking..." }
      : status.state === "available"
        ? {
            className:
              status.data.status === "ok" || status.data.status === "ready"
                ? "available"
                : "unavailable",
            label: status.data.status.replaceAll("_", " "),
          }
        : { className: "unavailable", label: "Unavailable" };

  return (
    <article className="status-card" aria-busy={status.state === "loading"}>
      <div className="status-card__heading">
        <h3>{label}</h3>
        <span className={`status-pill status-pill--${display.className}`}>
          <span aria-hidden="true" className="status-pill__dot" />
          {display.label}
        </span>
      </div>
      <p>{description}</p>
      {status.state === "unavailable" ? (
        <p className="status-card__detail" role="status">
          The API could not be reached. Check the backend and
          {" NEXT_PUBLIC_API_URL"}.
        </p>
      ) : null}
      {status.state === "available" && "checks" in status.data ? (
        <dl className="check-list">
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

export default function HomePage() {
  const [health, setHealth] = useState<RequestState<HealthResponse>>({
    state: "loading",
  });
  const [readiness, setReadiness] = useState<RequestState<ReadinessResponse>>({
    state: "loading",
  });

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
  }, []);

  return (
    <main>
      <header className="site-header">
        <a className="brand" href="#overview" aria-label="AgriSense AI home">
          <span aria-hidden="true" className="brand__mark">
            A
          </span>
          <span>AgriSense AI</span>
        </a>
        <span className="phase-label">Phase 1 foundation</span>
      </header>

      <div className="page-shell">
        <aside className="side-panel">
          <p className="eyebrow">Workspace</p>
          <nav aria-label="Planned application views">
            <ul className="navigation-list">
              {plannedViews.map((view, index) => (
                <li key={view}>
                  <span aria-hidden="true" className="navigation-list__index">
                    {String(index + 1).padStart(2, "0")}
                  </span>
                  <span>{view}</span>
                  <span className="navigation-list__planned">Planned</span>
                </li>
              ))}
            </ul>
          </nav>
        </aside>

        <section className="content" id="overview">
          <div className="hero">
            <p className="eyebrow">Autonomous agricultural advisor</p>
            <h1>Clear farm decisions, grounded in real evidence.</h1>
            <p className="hero__description">
              AgriSense AI will guide farmers from a simple request to
              source-backed crop choices, a dated season plan, and transparent
              financial projections.
            </p>
          </div>

          <section aria-labelledby="system-status-heading">
            <div className="section-heading">
              <div>
                <p className="eyebrow">Connection check</p>
                <h2 id="system-status-heading">System status</h2>
              </div>
              <p>Live checks from the configured FastAPI service.</p>
            </div>

            <div className="status-grid" aria-live="polite">
              <StatusCard
                label="Backend health"
                description="Confirms the API process is running."
                status={health}
              />
              <StatusCard
                label="Backend readiness"
                description="Confirms required application services are ready."
                status={readiness}
              />
            </div>
          </section>

          <section className="foundation-note" aria-labelledby="next-heading">
            <div>
              <p className="eyebrow">Current scope</p>
              <h2 id="next-heading">A stable base for the Tier 0 workflow</h2>
            </div>
            <p>
              This page intentionally exposes only connectivity and planned
              product areas. Farmer intake, recommendations, planning, finance,
              and the safe agent trace arrive in later bounded phases.
            </p>
          </section>
        </section>
      </div>
    </main>
  );
}
