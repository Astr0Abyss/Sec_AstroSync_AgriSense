"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";

import { PageHeader } from "@/components/page-header";
import {
  getAdvancedCropOptions,
  getPestRisk,
  simulateScenario,
  type CropOption,
  type PestRiskResult,
  type ScenarioResult,
} from "@/lib/advanced-api";
import { getProfile } from "@/lib/account-api";
import { hasAccountSession } from "@/lib/auth-session";
import { formatBdt, formatPercent } from "@/lib/display-format";

type ToolResult =
  | { type: "scenario"; value: ScenarioResult }
  | { type: "pest"; value: PestRiskResult };

export default function AdvancedToolsPage() {
  const [access, setAccess] = useState<"checking" | "authenticated" | "anonymous">(
    "checking",
  );
  const [crops, setCrops] = useState<CropOption[]>([]);
  const [cropId, setCropId] = useState("");
  const [result, setResult] = useState<ToolResult | null>(null);
  const [error, setError] = useState("");
  const [loadingCrops, setLoadingCrops] = useState(true);
  const [running, setRunning] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    if (!hasAccountSession()) {
      queueMicrotask(() => {
        if (!controller.signal.aborted) {
          setAccess("anonymous");
          setLoadingCrops(false);
        }
      });
      return () => controller.abort();
    }

    async function loadAuthenticatedTools() {
      try {
        await getProfile(controller.signal);
      } catch {
        if (!controller.signal.aborted) {
          setAccess("anonymous");
          setLoadingCrops(false);
        }
        return;
      }
      if (controller.signal.aborted) return;
      setAccess("authenticated");

      try {
        const response = await getAdvancedCropOptions(controller.signal);
        setCrops(response.crops);
        setCropId((current) => current || response.crops[0]?.crop_id || "");
      } catch (caught: unknown) {
        if (!controller.signal.aborted) {
          setError(
            caught instanceof Error
              ? caught.message
              : "Crop data could not be loaded.",
          );
        }
      } finally {
        if (!controller.signal.aborted) {
          setLoadingCrops(false);
        }
      }
    }

    void loadAuthenticatedTools();
    return () => controller.abort();
  }, []);

  async function runScenario(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!cropId) return;
    setRunning(true);
    setError("");
    try {
      setResult({
        type: "scenario",
        value: await simulateScenario({
          cropId,
          farmSize: 1,
          farmSizeUnit: "acre",
          budgetBdt: 100000,
          deltas: {
            costPercent: 10,
            yieldPercent: 0,
            pricePercent: 5,
            rainfallPercent: -20,
            budgetPercent: 0,
          },
        }),
      });
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Scenario could not be calculated.");
    } finally {
      setRunning(false);
    }
  }

  async function runPestRisk() {
    if (!cropId) return;
    setRunning(true);
    setError("");
    try {
      setResult({ type: "pest", value: await getPestRisk(cropId) });
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Pest risk could not be checked.");
    } finally {
      setRunning(false);
    }
  }

  const selected = crops.find((crop) => crop.crop_id === cropId);

  if (access === "checking") {
    return (
      <div className="page">
        <PageHeader
          description="Confirming your farmer account before loading planning tools."
          eyebrow="Account verification"
          title="Checking access…"
        />
      </div>
    );
  }

  if (access === "anonymous") {
    return (
      <div className="page">
        <PageHeader
          description="Finance scenarios and weather-based pest-risk checks are available only to signed-in farmers."
          eyebrow="Farmer account required"
          title="Please sign up to use the planning laboratory."
        />
        <section className="section-card advanced-lab" aria-labelledby="signup-required">
          <div className="section-card__heading">
            <div>
              <p className="eyebrow">Signup required</p>
              <h2 id="signup-required">Create your farmer account first</h2>
            </div>
          </div>
          <p>Create your farmer profile and sign in to use the advanced planning tools.</p>
          <div className="advanced-lab__actions">
            <Link className="primary-button" href="/signup">Sign up</Link>
            <Link className="secondary-button" href="/signin">Sign in</Link>
          </div>
        </section>
      </div>
    );
  }

  return (
    <div className="page">
      <PageHeader
        description="Run deterministic finance scenarios and sourced weather-risk checks using crops that have both structured calculation records and validated vector evidence."
        eyebrow="Tier 1 and Tier 2"
        title="Planning laboratory"
      />

      <section className="section-card advanced-lab" aria-labelledby="advanced-tools">
        <div className="section-card__heading">
          <div>
            <p className="eyebrow">Neon-backed selection</p>
            <h2 id="advanced-tools">Choose from available evidence</h2>
          </div>
          <p>Hardcoded crops are excluded from this screen.</p>
        </div>

        <form className="tier0-start-form" onSubmit={runScenario}>
          <label htmlFor="advanced-crop">Crop</label>
          <select
            disabled={loadingCrops || running || crops.length === 0}
            id="advanced-crop"
            onChange={(event) => {
              setCropId(event.target.value);
              setResult(null);
            }}
            value={cropId}
          >
            {loadingCrops ? <option value="">Loading Neon crop data…</option> : null}
            {!loadingCrops && crops.length === 0 ? (
              <option value="">No vector-backed crops available</option>
            ) : null}
            {crops.map((crop) => (
              <option key={crop.crop_id} value={crop.crop_id}>
                {crop.crop} · {crop.primary_season}
              </option>
            ))}
          </select>
          {selected ? (
            <p>
              {selected.evidence_chunk_count} validated vector chunks
              {selected.crop_name_bn ? ` · ${selected.crop_name_bn}` : ""}
            </p>
          ) : null}
          <div className="advanced-lab__actions">
            <button className="primary-button" disabled={!cropId || running} type="submit">
              {running ? "Running scenario…" : "Run finance scenario"}
            </button>
            <button
              className="secondary-button"
              disabled={!cropId || running}
              onClick={runPestRisk}
              type="button"
            >
              Check weather-based pest risk
            </button>
          </div>
          <p>
            No OTP or payment is required. Results come from deterministic calculations
            and validated rules.
          </p>
        </form>

        {error ? <p className="runtime-error" role="alert">{error}</p> : null}
        {result?.type === "scenario" ? (
          <div className="advanced-result" aria-live="polite">
            <h3>Scenario result</h3>
            <dl className="projection-summary">
              <div><dt>Scenario cost</dt><dd>{formatBdt(result.value.scenario.total_cost_bdt)}</dd></div>
              <div><dt>Scenario profit</dt><dd>{formatBdt(result.value.scenario.net_profit_bdt)}</dd></div>
              <div><dt>ROI</dt><dd>{formatPercent(result.value.scenario.roi_percent)}</dd></div>
            </dl>
            {result.value.advisories.map((advisory) => <p key={advisory}>{advisory}</p>)}
            <details>
              <summary>Inspect deterministic result</summary>
              <pre>{JSON.stringify(result.value, null, 2)}</pre>
            </details>
          </div>
        ) : null}
        {result?.type === "pest" ? (
          <div className="advanced-result" aria-live="polite">
            <h3>Weather-based risk screen</h3>
            {result.value.risks.length ? (
              result.value.risks.map((risk) => (
                <article key={risk.rule_id}>
                  <strong>{risk.issue_name} · {risk.risk_level} ({risk.risk_score}/100)</strong>
                  <p>{risk.prevention}</p>
                  <a href={risk.source_url} rel="noreferrer" target="_blank">
                    {risk.source_name} source
                  </a>
                </article>
              ))
            ) : (
              <p>No validated rule is loaded for this crop and growth stage.</p>
            )}
            <p>{result.value.safety_note}</p>
          </div>
        ) : null}
      </section>
    </div>
  );
}
