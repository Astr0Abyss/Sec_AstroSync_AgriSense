"use client";

import { FormEvent, useMemo, useState } from "react";
import Link from "next/link";

import {
  type AgentRun,
  type AgentSafeOutput,
  type AgentTrace,
  type ApiDecimal,
  type CompletedAgentSafeOutput,
  type CropSelectionSafeOutput,
  type FarmerIntake,
  type FinanceProjection,
  type LocationCandidate,
  type LocationConfirmationSafeOutput,
  type ProgressEvent,
  type RankedCrop,
  type SeasonPlan,
  type WeatherEvidence,
  createAgentRun,
  createConversation,
  confirmLocation,
  getAgentRun,
  getAgentTrace,
  selectCrop,
  streamProgress,
} from "@/lib/agent-api";

type Message = {
  id: string;
  sender: "advisor" | "farmer";
  body: string;
};

const fieldLabels: Record<string, string> = {
  location: "Location",
  farm_size: "Farm size",
  soil_type: "Soil type",
  water_availability: "Water availability",
  budget: "Budget (BDT)",
  target_season: "Target season",
};

const milestones = [
  "intake_started",
  "missing_fields_detected",
  "location_confirmed",
  "weather_fetched",
  "rag_retrieved",
  "crops_ranked",
  "crop_selection_required",
  "season_plan_created",
  "finance_calculated",
  "completed",
] as const;

const initialIntake: FarmerIntake = {};

function formatNumber(value: ApiDecimal | undefined | null): string {
  if (value === undefined || value === null || value === "") {
    return "—";
  }
  const numeric = Number(value);
  return Number.isFinite(numeric)
    ? new Intl.NumberFormat("en-BD", { maximumFractionDigits: 2 }).format(numeric)
    : String(value);
}

function formatBdt(value: ApiDecimal | undefined | null): string {
  return value === undefined || value === null
    ? "—"
    : `BDT ${formatNumber(value)}`;
}

function eventKey(event: ProgressEvent): string {
  return `${event.run_id}:${event.sequence}:${event.event}`;
}

function mergeEvent(current: ProgressEvent[], event: ProgressEvent): ProgressEvent[] {
  const key = eventKey(event);
  return current.some((item) => eventKey(item) === key)
    ? current
    : [...current, event];
}

function isLocationConfirmation(
  output: AgentSafeOutput | undefined,
): output is LocationConfirmationSafeOutput {
  return Boolean(output && "type" in output && output.type === "location_confirmation");
}

function isCropSelection(
  output: AgentSafeOutput | undefined,
): output is CropSelectionSafeOutput {
  return Boolean(output && "type" in output && output.type === "crop_selection");
}

function isCompletedOutput(
  output: AgentSafeOutput | undefined,
): output is CompletedAgentSafeOutput {
  return Boolean(output && "crop_ranking" in output);
}

function answerIntoIntake(
  current: FarmerIntake,
  field: string,
  answer: string,
): FarmerIntake {
  const value = answer.trim();
  if (!value) {
    throw new Error("Enter the requested farm detail.");
  }
  if (field === "farm_size") {
    const match = value.match(
      /^(\d+(?:\.\d+)?)\s*(acre|acres|hectare|hectares|bigha|decimal|decimals)?$/i,
    );
    if (!match) {
      throw new Error("Use a value and unit, for example: 2 acres.");
    }
    const rawUnit = (match[2] || "acre").toLowerCase().replace(/s$/, "");
    return {
      ...current,
      farm_size: {
        value: Number(match[1]),
        unit: rawUnit as "acre" | "hectare" | "bigha" | "decimal",
      },
    };
  }
  if (field === "budget") {
    const amount = Number(value.replaceAll(",", ""));
    if (!Number.isFinite(amount) || amount < 0) {
      throw new Error("Enter a non-negative budget in BDT.");
    }
    return { ...current, budget: amount };
  }
  if (field === "location") return { ...current, location: value };
  if (field === "soil_type") return { ...current, soil_type: value };
  if (field === "water_availability") {
    return { ...current, water_availability: value };
  }
  if (field === "target_season") return { ...current, target_season: value };
  return current;
}

export function IntakeChat() {
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [runId, setRunId] = useState<string | null>(null);
  const [intake, setIntake] = useState<FarmerIntake>(initialIntake);
  const [plantingDate, setPlantingDate] = useState("");
  const [request, setRequest] = useState("");
  const [draft, setDraft] = useState("");
  const [requestedField, setRequestedField] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([
    {
      id: "welcome",
      sender: "advisor",
      body: "Tell me what you know about your farm. I will ask for one missing fact at a time.",
    },
  ]);
  const [events, setEvents] = useState<ProgressEvent[]>([]);
  const [run, setRun] = useState<AgentRun | null>(null);
  const [trace, setTrace] = useState<AgentTrace | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const output = run?.safe_output;
  const locationOutput = isLocationConfirmation(output) ? output : null;
  const cropSelectionOutput = isCropSelection(output) ? output : null;
  const completedOutput = isCompletedOutput(output) ? output : null;
  const evidenceOutput = completedOutput || cropSelectionOutput;
  const rankedCrops =
    completedOutput?.crop_ranking.ranked_crops || cropSelectionOutput?.crops || [];
  const confirmedFields = Object.values(intake).filter(
    (value) => value !== undefined && value !== null && value !== "",
  ).length;
  const milestoneEvents = useMemo(
    () =>
      milestones.filter((name) =>
        events.some((event) => event.event === name),
      ),
    [events],
  );

  async function consumeAccepted(
    accepted: { run_id: string; stream_url: string },
  ): Promise<AgentRun> {
    setRunId(accepted.run_id);
    await streamProgress(accepted.stream_url, (event) => {
      setEvents((current) => mergeEvent(current, event));
    });
    const currentRun = await getAgentRun(accepted.run_id);
    setRun(currentRun);
    setTrace(await getAgentTrace(accepted.run_id));
    handleRunMessage(currentRun);
    return currentRun;
  }

  function handleRunMessage(currentRun: AgentRun) {
    const safe = currentRun.safe_output;
    if ("message" in safe && safe.message) {
      setMessages((current) => {
        const body = safe.message || "The run is waiting for your input.";
        return [
          ...current,
          {
            id: `${currentRun.run_id}:advisor:${current.length}`,
            sender: "advisor",
            body,
          },
        ];
      });
    }
    setRequestedField(
      "requested_field" in safe ? safe.requested_field : null,
    );
  }

  async function beginOrContinue(message: string, nextIntake: FarmerIntake) {
    setBusy(true);
    setError(null);
    try {
      const activeConversation = conversationId || (await createConversation());
      setConversationId(activeConversation);
      const accepted = await createAgentRun(
        activeConversation,
        message,
        nextIntake,
        plantingDate,
      );
      await consumeAccepted(accepted);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "The request failed.");
    } finally {
      setBusy(false);
    }
  }

  async function submitInitial(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const message = request.trim();
    if (!message) {
      setError("Describe what you want help with.");
      return;
    }
    setMessages((current) => [
      ...current,
      { id: `farmer:${Date.now()}`, sender: "farmer", body: message },
    ]);
    await beginOrContinue(message, intake);
  }

  async function submitFollowUp(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!requestedField) return;
    try {
      const nextIntake = answerIntoIntake(intake, requestedField, draft);
      const answer = draft.trim();
      setIntake(nextIntake);
      setDraft("");
      setMessages((current) => [
        ...current,
        { id: `farmer:${Date.now()}`, sender: "farmer", body: answer },
      ]);
      await beginOrContinue(answer, nextIntake);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Check this value.");
    }
  }

  async function chooseLocation(candidate: LocationCandidate) {
    if (!conversationId) return;
    setBusy(true);
    setError(null);
    try {
      setMessages((current) => [
        ...current,
        {
          id: `location:${Date.now()}`,
          sender: "farmer",
          body: `Use ${candidate.display_name}.`,
        },
      ]);
      await consumeAccepted(await confirmLocation(conversationId, candidate));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Location confirmation failed.");
    } finally {
      setBusy(false);
    }
  }

  async function chooseCrop(crop: RankedCrop) {
    if (!conversationId) return;
    setBusy(true);
    setError(null);
    try {
      setMessages((current) => [
        ...current,
        {
          id: `crop:${Date.now()}`,
          sender: "farmer",
          body: `Choose ${crop.crop}.`,
        },
      ]);
      await consumeAccepted(await selectCrop(conversationId, crop.crop_id));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Crop selection failed.");
    } finally {
      setBusy(false);
    }
  }

  async function retryStream() {
    if (!runId) return;
    setBusy(true);
    setError(null);
    try {
      await consumeAccepted({
        run_id: runId,
        stream_url: `/api/v1/agent/runs/${runId}/events`,
      });
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Retry failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="tier0-flow">
      <div className="intake-layout">
        <section className="chat-card" aria-labelledby="conversation-heading">
          <div className="chat-card__header">
            <div>
              <span className="live-indicator">
                <span aria-hidden="true" />
                {busy ? "Agent working" : "Real API connected"}
              </span>
              <h2 id="conversation-heading">Tell me about your farm</h2>
            </div>
            <span className="conversation-id">
              {conversationId ? `THREAD · ${conversationId.slice(0, 8)}` : "NEW THREAD"}
            </span>
            {runId ? (
              <Link className="conversation-id" href={`/traces/${runId}`}>
                TRACE · {runId}
              </Link>
            ) : null}
          </div>

          <div className="messages" aria-live="polite">
            {messages.map((message) => (
              <article
                className={`message message--${message.sender}`}
                key={message.id}
              >
                <div className="message__meta">
                  <strong>{message.sender === "advisor" ? "AgriSense" : "You"}</strong>
                  <time>{message.sender === "advisor" ? "Agent" : "Farmer"}</time>
                </div>
                <p>{message.body}</p>
              </article>
            ))}
          </div>

          {!conversationId ? (
            <form className="tier0-start-form" onSubmit={submitInitial}>
              <label htmlFor="farm-request">Farm request</label>
              <textarea
                id="farm-request"
                onChange={(event) => setRequest(event.target.value)}
                rows={3}
                value={request}
              />
              <div className="starter-fields">
                <label>
                  Location
                  <input
                    onChange={(event) =>
                      setIntake((current) => ({
                        ...current,
                        location: event.target.value || undefined,
                      }))
                    }
                    value={intake.location || ""}
                  />
                </label>
                <label>
                  Farm size
                  <input
                    min="0.01"
                    onChange={(event) =>
                      setIntake((current) => ({
                        ...current,
                        farm_size: event.target.value
                          ? {
                              value: Number(event.target.value),
                              unit: current.farm_size?.unit || "acre",
                            }
                          : undefined,
                      }))
                    }
                    step="0.01"
                    type="number"
                    value={intake.farm_size?.value || ""}
                  />
                </label>
                <label>
                  Unit
                  <select
                    onChange={(event) =>
                      setIntake((current) => ({
                        ...current,
                        farm_size: current.farm_size
                          ? {
                              ...current.farm_size,
                              unit: event.target.value as
                                | "acre"
                                | "hectare"
                                | "bigha"
                                | "decimal",
                            }
                          : undefined,
                      }))
                    }
                    value={intake.farm_size?.unit || "acre"}
                  >
                    <option value="acre">acre</option>
                    <option value="hectare">hectare</option>
                    <option value="bigha">bigha</option>
                    <option value="decimal">decimal</option>
                  </select>
                </label>
                <label>
                  Target season
                  <input
                    onChange={(event) =>
                      setIntake((current) => ({
                        ...current,
                        target_season: event.target.value || undefined,
                      }))
                    }
                    value={intake.target_season || ""}
                  />
                </label>
                <label>
                  Planting date
                  <input
                    onChange={(event) => setPlantingDate(event.target.value)}
                    type="date"
                    value={plantingDate}
                  />
                </label>
              </div>
              <button className="primary-button" disabled={busy} type="submit">
                {busy ? "Starting…" : "Start real advice"}
              </button>
            </form>
          ) : requestedField ? (
            <form className="message-composer" onSubmit={submitFollowUp}>
              <label htmlFor="farmer-reply">
                {fieldLabels[requestedField] || "Your reply"}
              </label>
              <div>
                <textarea
                  autoFocus
                  id="farmer-reply"
                  onChange={(event) => setDraft(event.target.value)}
                  placeholder={
                    requestedField === "farm_size"
                      ? "For example: 2 acres"
                      : requestedField === "budget"
                        ? "For example: 75000"
                        : "Enter the requested detail"
                  }
                  rows={2}
                  value={draft}
                />
                <button className="primary-button" disabled={busy} type="submit">
                  Send
                </button>
              </div>
              <p>Only this confirmed value is added; missing values remain null.</p>
            </form>
          ) : (
            <div className="flow-waiting" role="status">
              {busy
                ? "The controlled graph is processing the next step…"
                : run?.status === "completed"
                  ? "Tier 0 plan completed."
                  : "Use the action below to continue the same conversation."}
            </div>
          )}

          {error ? (
            <div className="runtime-error" role="alert">
              <p>{error}</p>
              {runId ? (
                <button className="secondary-button" onClick={retryStream} type="button">
                  Retry safely
                </button>
              ) : null}
            </div>
          ) : null}
        </section>

        <aside className="profile-card" aria-labelledby="profile-heading">
          <div className="profile-card__heading">
            <div>
              <p className="eyebrow">Persistent farm profile</p>
              <h2 id="profile-heading">{confirmedFields} of 6 supplied</h2>
            </div>
            <span className="progress-ring">{Math.round((confirmedFields / 6) * 100)}%</span>
          </div>
          <div className="progress-bar" role="progressbar" aria-valuemax={6} aria-valuemin={0} aria-valuenow={confirmedFields}>
            <span style={{ width: `${(confirmedFields / 6) * 100}%` }} />
          </div>
          <dl className="farm-fields">
            {Object.entries(fieldLabels).map(([field, label]) => {
              const value =
                field === "farm_size"
                  ? intake.farm_size
                    ? `${intake.farm_size.value} ${intake.farm_size.unit}`
                    : undefined
                  : field === "budget"
                    ? intake.budget
                    : intake[field as keyof FarmerIntake];
              return (
                <div key={field}>
                  <dt>{label}</dt>
                  <dd>{value === undefined ? "Still needed" : String(value)}</dd>
                </div>
              );
            })}
          </dl>
        </aside>
      </div>

      <ProgressPanel events={events} active={busy} />
      {locationOutput ? (
        <LocationChoices
          candidates={locationOutput.candidates}
          disabled={busy}
          onChoose={chooseLocation}
        />
      ) : null}
      {rankedCrops.length > 0 ? (
        <CropChoices
          crops={rankedCrops}
          disabled={busy || !cropSelectionOutput}
          onChoose={chooseCrop}
          selectedCropId={completedOutput?.selected_crop_id}
          weather={evidenceOutput?.weather}
        />
      ) : null}
      {evidenceOutput ? <EvidencePanel output={evidenceOutput} /> : null}
      {completedOutput ? <SeasonPanel plan={completedOutput.season_plan} /> : null}
      {completedOutput ? <FinancePanel finance={completedOutput.finance} /> : null}
      {trace ? <TracePanel trace={trace} /> : null}
      <span className="sr-only" aria-live="polite">
        {milestoneEvents.length} of {milestones.length} workflow milestones received.
      </span>
    </div>
  );
}

function ProgressPanel({
  events,
  active,
}: {
  events: ProgressEvent[];
  active: boolean;
}) {
  const received = milestones.filter((name) =>
    events.some((event) => event.event === name),
  );
  return (
    <section className="section-card progress-panel" aria-labelledby="progress-heading">
      <div className="section-card__heading">
        <div>
          <p className="eyebrow">Live SSE progress</p>
          <h2 id="progress-heading">Controlled graph milestones</h2>
        </div>
        <span className={`stream-status stream-status--${active ? "streaming" : "completed"}`}>
          <span aria-hidden="true" />
          {active ? "Streaming" : `${received.length} milestones`}
        </span>
      </div>
      <ol className="milestone-grid" aria-live="polite">
        {milestones.map((name) => (
          <li className={received.includes(name) ? "received" : undefined} key={name}>
            <span aria-hidden="true">{received.includes(name) ? "✓" : "·"}</span>
            {name.replaceAll("_", " ")}
          </li>
        ))}
      </ol>
    </section>
  );
}

function LocationChoices({
  candidates,
  disabled,
  onChoose,
}: {
  candidates: LocationCandidate[];
  disabled: boolean;
  onChoose: (candidate: LocationCandidate) => void;
}) {
  return (
    <section className="section-card" aria-labelledby="location-heading">
      <div className="section-card__heading">
        <div>
          <p className="eyebrow">Location confirmation required</p>
          <h2 id="location-heading">Which farm location is correct?</h2>
        </div>
      </div>
      <div className="choice-list">
        {candidates.map((candidate) => (
          <button
            className="location-choice"
            disabled={disabled}
            key={`${candidate.latitude}:${candidate.longitude}`}
            onClick={() => onChoose(candidate)}
            type="button"
          >
            <strong>{candidate.display_name}</strong>
            <span>{candidate.latitude}, {candidate.longitude}</span>
          </button>
        ))}
      </div>
    </section>
  );
}

export function CropChoices({
  crops,
  disabled,
  onChoose,
  selectedCropId,
  weather,
}: {
  crops: RankedCrop[];
  disabled: boolean;
  onChoose: (crop: RankedCrop) => void;
  selectedCropId?: string;
  weather?: WeatherEvidence;
}) {
  return (
    <section className="section-card" aria-labelledby="crops-heading">
      <div className="section-card__heading">
        <div>
          <p className="eyebrow">Deterministic crop ranking</p>
          <h2 id="crops-heading">Choose from the top three crops</h2>
        </div>
        {weather ? (
          <span className="calculation-pill">
            {formatNumber(weather.temperature_c)} °C · {formatNumber(weather.forecast_precipitation_mm)} mm rain
          </span>
        ) : null}
      </div>
      <div className="crop-grid">
        {crops.map((crop) => (
          <article className={`crop-card${crop.rank === 1 ? " crop-card--best" : ""}`} key={crop.crop_id}>
            <div className="crop-card__topline">
              <span className="rank">#{crop.rank}</span>
              <span className="recommended-pill">{crop.risk_level || "Ranked"}</span>
            </div>
            <div className="crop-card__identity">
              <h2>{crop.crop}</h2>
              <div className="score">
                <strong>{formatNumber(crop.suitability_score)}</strong>
                <span>/ 100</span>
              </div>
            </div>
            <div className="crop-metrics">
              <div><span>Water need</span><strong>{formatNumber(crop.water_need_mm)} mm</strong></div>
              <div><span>Estimated cost</span><strong>{formatBdt(crop.estimated_cost_bdt)}</strong></div>
              <div><span>Estimated profit</span><strong>{formatBdt(crop.estimated_profit_bdt)}</strong></div>
              <div><span>Expected yield</span><strong>{formatNumber(crop.expected_yield_kg)} kg</strong></div>
            </div>
            <details className="explanation">
              <summary>Inspect score breakdown</summary>
              <dl className="compact-details">
                {Object.entries(crop.score_breakdown).map(([key, value]) => (
                  <div key={key}><dt>{key}</dt><dd>{formatNumber(value)}</dd></div>
                ))}
              </dl>
            </details>
            <details className="explanation">
              <summary>Inspect ranking assumptions</summary>
              <ul>
                {crop.assumptions.map((assumption) => (
                  <li key={assumption}>{assumption}</li>
                ))}
              </ul>
            </details>
            <p className="source-line">{crop.source_ids.length} structured source IDs</p>
            <button
              className="primary-button"
              disabled={disabled || selectedCropId === crop.crop_id}
              onClick={() => onChoose(crop)}
              type="button"
            >
              {selectedCropId === crop.crop_id ? "Selected" : `Choose ${crop.crop}`}
            </button>
          </article>
        ))}
      </div>
    </section>
  );
}

export function EvidencePanel({
  output,
}: {
  output: CropSelectionSafeOutput | CompletedAgentSafeOutput;
}) {
  const citations = output.citations;
  if (!citations.length && !output.evidence_warning) return null;
  return (
    <section className="section-card" aria-labelledby="evidence-heading">
      <div className="section-card__heading">
        <div>
          <p className="eyebrow">RAG evidence</p>
          <h2 id="evidence-heading">Agricultural explanations and citations</h2>
        </div>
      </div>
      {output.evidence_warning ? <p className="runtime-warning">{output.evidence_warning}</p> : null}
      <div className="citation-grid">
        {citations.map((citation) => (
          <article key={`${citation.chunk_id}:${citation.source_title}`}>
            <strong>{citation.source_title}</strong>
            <span>{citation.organization} · similarity {citation.similarity_score.toFixed(3)}</span>
            <p>{citation.source_ids.join(", ")}</p>
            {citation.source_url ? (
              <a href={citation.source_url} rel="noreferrer" target="_blank">Open source</a>
            ) : null}
          </article>
        ))}
      </div>
    </section>
  );
}

export function SeasonPanel({ plan }: { plan: SeasonPlan }) {
  return (
    <section className="section-card" aria-labelledby="season-heading">
      <div className="section-card__heading">
        <div>
          <p className="eyebrow">Dated season calendar</p>
          <h2 id="season-heading">{plan.crop}: planting through harvest</h2>
        </div>
        <span className="calculation-pill">{plan.planting_date} → {plan.harvest_date}</span>
      </div>
      <ol className="timeline">
        {plan.activities.map((activity) => (
          <li key={`${activity.sequence}:${activity.title}`}>
            <div className="timeline__date"><span>{String(activity.sequence).padStart(2, "0")}</span><time>{activity.scheduled_date}</time></div>
            <div className="timeline__marker" aria-hidden="true"><span /></div>
            <article className="timeline__content">
              <div className="timeline__topline"><span className="activity-tag">{activity.activity_type}</span></div>
              <h3>{activity.title}</h3>
              <p>{activity.quantity === null ? "No quantity required" : `${formatNumber(activity.quantity)} ${activity.unit || ""}`}</p>
              {activity.weather_affected ? <p className="weather-note">Weather affected: {activity.weather_risk_codes.join(", ")}</p> : null}
              <p className="source-line">Sources: {activity.source_ids.join(", ")}</p>
            </article>
          </li>
        ))}
      </ol>
    </section>
  );
}

export function FinancePanel({ finance }: { finance: FinanceProjection }) {
  return (
    <section className="section-card" aria-labelledby="finance-heading">
      <div className="section-card__heading">
        <div>
          <p className="eyebrow">Deterministic financial projection</p>
          <h2 id="finance-heading">{finance.crop} projection for {formatNumber(finance.normalized_area_acres)} acres</h2>
        </div>
        <span className="calculation-pill">{finance.formula_version}</span>
      </div>
      <div className="finance-layout">
        <div className="finance-table-wrap">
          <table className="finance-table">
            <thead><tr><th>Cost item</th><th>Per acre</th><th>Total</th><th>Source</th></tr></thead>
            <tbody>
              {finance.line_items.map((item) => (
                <tr key={item.record_id}>
                  <th>{item.item_name}<span>{item.category}</span></th>
                  <td>{formatBdt(item.amount_bdt_per_acre)}</td>
                  <td>{formatBdt(item.amount_bdt)}</td>
                  <td>{item.source_ids.join(", ")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <aside className="projection-summary">
          <dl>
            <div><dt>Total cost</dt><dd>{formatBdt(finance.total_cost_bdt)}</dd></div>
            <div><dt>Expected production</dt><dd>{formatNumber(finance.expected_production_kg)} kg</dd></div>
            <div><dt>Revenue</dt><dd>{formatBdt(finance.revenue_bdt)}</dd></div>
            <div className="projection-summary__primary"><dt>Net profit</dt><dd>{formatBdt(finance.net_profit_bdt)}</dd></div>
            <div><dt>ROI</dt><dd>{formatNumber(finance.roi_percent)}%</dd></div>
            <div><dt>Break-even price</dt><dd>{formatBdt(finance.break_even_price_bdt_per_kg)}/kg</dd></div>
          </dl>
        </aside>
      </div>
      <div className="explanation">
        <strong>Calculation assumptions</strong>
        <ul>
          {finance.assumptions.map((assumption) => (
            <li key={assumption}>{assumption}</li>
          ))}
        </ul>
      </div>
    </section>
  );
}

export function TracePanel({ trace }: { trace: AgentTrace }) {
  return (
    <section className="section-card" aria-labelledby="trace-heading">
      <div className="section-card__heading">
        <div>
          <p className="eyebrow">Judge-visible safe trace</p>
          <h2 id="trace-heading">Persisted graph and tool steps</h2>
        </div>
        <div>
          <span className="calculation-pill">{trace.run.status} · {trace.steps.length} steps</span>
          <p className="source-line">Trace ID: <code>{trace.run.run_id}</code></p>
        </div>
      </div>
      <ol className="trace-list">
        {trace.steps.map((step) => (
          <li key={`${step.sequence}:${step.name}`}>
            <div className="trace-list__rail"><span>{String(step.sequence + 1).padStart(2, "0")}</span><i /></div>
            <article>
              <div className="trace-list__meta"><code>{step.step_type}</code><span>{step.duration_ms ?? 0} ms</span></div>
              <h3>{step.name}</h3>
              <p>{step.status}</p>
              <details>
                <summary>Inspect sanitized metadata</summary>
                <pre>{JSON.stringify({ source_metadata: step.source_metadata, safe_output: step.safe_output }, null, 2)}</pre>
              </details>
            </article>
          </li>
        ))}
      </ol>
    </section>
  );
}
