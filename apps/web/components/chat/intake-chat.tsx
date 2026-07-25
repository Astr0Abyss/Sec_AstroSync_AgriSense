"use client";

import { FormEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import {
  getProfile,
  SEASON_OPTIONS,
  SOIL_TYPES,
  WATER_OPTIONS,
  type AccountProfile,
} from "@/lib/account-api";
import { getAccountToken } from "@/lib/auth-session";
import {
  formatBdt as formatDisplayedBdt,
  formatCalendarDate,
  formatMonthDay,
  formatPercent,
  formatTimingWindow,
} from "@/lib/display-format";

import {
  type AgentRun,
  type AgentSafeOutput,
  type AgentTrace,
  type ApiDecimal,
  type CompletedAgentSafeOutput,
  type CropSelectionSafeOutput,
  type FarmerIntake,
  type FinanceProjection,
  type IntakeField,
  type LocationCandidate,
  type LocationConfirmationSafeOutput,
  type ProgressEvent,
  type ProgressEventType,
  type RankedCrop,
  type SeasonPlan,
  type WeatherEvidence,
  createAgentRun,
  createConversation,
  confirmLocation,
  getAgentRun,
  getAgentTrace,
  isAbortError,
  recalculateFinance,
  selectCrop,
  streamProgress,
  waitForAgentRun,
} from "@/lib/agent-api";
import {
  clearTier0Session,
  loadTier0Session,
  saveTier0Session,
} from "@/lib/conversation-session";
import { VoiceInputButton } from "@/components/chat/voice-input-button";
import { PostPlanAssistant } from "@/components/chat/post-plan-assistant";

type Message = {
  id: string;
  sender: "advisor" | "farmer";
  body: string;
};

const fieldLabels: Record<IntakeField, string> = {
  location: "Location",
  farm_size: "Farm size",
  soil_type: "Soil type",
  water_availability: "Water availability",
  budget: "Budget (BDT)",
  target_season: "Target season",
};

const fieldPlaceholders: Record<IntakeField, string> = {
  location: "For example: Mithapukur, Rangpur",
  farm_size: "For example: around two bigha",
  soil_type: "For example: loam or clay",
  water_availability: "For example: shallow pump irrigation is available",
  budget: "For example: one lakh taka",
  target_season: "For example: Rabi, winter, Aman, or Aus",
};

const welcomeMessage: Message = {
  id: "welcome",
  sender: "advisor",
  body: "Tell me anything you know about your farm. Plain language is fine; I will ask for only one missing detail at a time.",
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
  "final_response_created",
  "completed",
] as const;

const initialIntake: FarmerIntake = {};
const uniqueProgressEvents = new Set<ProgressEventType>([
  ...milestones,
  "failed",
  "crop_selection_required",
]);
const terminalProgressEvents = new Set<ProgressEventType>([
  "input.required",
  "completed",
  "failed",
  "run.completed",
  "run.failed",
]);

const categoricalOptions: Partial<Record<IntakeField, readonly string[]>> = {
  soil_type: SOIL_TYPES,
  water_availability: WATER_OPTIONS,
  target_season: SEASON_OPTIONS,
};

type StreamState =
  | "idle"
  | "connecting"
  | "streaming"
  | "reconnecting"
  | "waiting"
  | "completed"
  | "failed";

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
    : formatDisplayedBdt(value);
}

export function progressEventKey(event: ProgressEvent): string {
  if (uniqueProgressEvents.has(event.event)) {
    return `${event.run_id}:milestone:${event.event}`;
  }
  return `${event.run_id}:${event.event}:${event.name}:${event.status}`;
}

export function mergeProgressEvent(
  current: ProgressEvent[],
  event: ProgressEvent,
): ProgressEvent[] {
  const key = progressEventKey(event);
  return current.some((item) => progressEventKey(item) === key)
    ? current
    : [...current, event];
}

function streamStateForRun(run: AgentRun): StreamState {
  if (run.status === "completed") return "completed";
  if (run.status === "failed" || run.status === "cancelled") return "failed";
  if (run.status === "waiting_for_input") return "waiting";
  return "streaming";
}

function runErrorMessage(run: AgentRun): string | null {
  if (run.status !== "failed" && run.status !== "cancelled") {
    return null;
  }
  const safe = run.safe_output;
  return (
    run.error_message ||
    ("message" in safe ? safe.message : null) ||
    "The agent run failed safely."
  );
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
  field: IntakeField,
  answer: string,
): FarmerIntake {
  const value = answer.trim();
  if (!value) {
    throw new Error("Enter the requested farm detail.");
  }
  if (field === "farm_size") {
    const match = value.match(
      /^(\d+(?:\.\d+)?)\s*(acre|acres|hectare|hectares|bigha|decimal|decimals)$/i,
    );
    if (!match) {
      return current;
    }
    const rawUnit = match[2].toLowerCase().replace(/s$/, "");
    return {
      ...current,
      farm_size: {
        value: Number(match[1]),
        unit: rawUnit as "acre" | "hectare" | "bigha" | "decimal",
      },
    };
  }
  if (field === "budget") {
    const normalized = value.toLowerCase().replaceAll(",", "");
    const numericMatch = normalized.match(
      /^(\d+(?:\.\d+)?)\s*(?:bdt|taka|tk|lakh|lac)?$/,
    );
    if (!numericMatch) {
      return current;
    }
    const amount =
      Number(numericMatch[1]) *
      (/\b(?:lakh|lac)\b/.test(normalized) ? 100_000 : 1);
    return { ...current, budget: amount };
  }
  // Free-text location, soil, and water replies need structured extraction.
  // Keeping them absent here lets the backend validate the explicit answer
  // without the browser guessing that nuanced text is already canonical.
  if (
    field === "location" ||
    field === "soil_type" ||
    field === "water_availability"
  ) {
    return current;
  }
  if (field === "target_season") {
    const normalized = value.toLowerCase().replace(/[_-]+/g, " ").trim();
    if (
      normalized.includes("kharif 2") ||
      normalized.includes("kharif ii") ||
      normalized.includes("aman") ||
      (normalized.includes("monsoon") &&
        !normalized.includes("pre monsoon")) ||
      normalized.includes("rainy")
    ) {
      return { ...current, target_season: "Kharif 2" };
    }
    if (
      normalized.includes("kharif 1") ||
      normalized.includes("kharif i") ||
      normalized.includes("aus") ||
      normalized.includes("pre monsoon")
    ) {
      return { ...current, target_season: "Kharif 1" };
    }
    if (
      normalized.includes("rabi") ||
      normalized.includes("winter") ||
      normalized.includes("dry season") ||
      normalized.includes("boro")
    ) {
      return { ...current, target_season: "Rabi" };
    }
    return current;
  }
  return current;
}

function normalizeCollectedIntake(collected: FarmerIntake): FarmerIntake {
  const normalized: FarmerIntake = {};
  if (collected.location) normalized.location = collected.location;
  if (collected.farm_size) normalized.farm_size = collected.farm_size;
  if (collected.soil_type) normalized.soil_type = collected.soil_type;
  if (collected.water_availability) {
    normalized.water_availability = collected.water_availability;
  }
  if (collected.budget !== undefined && collected.budget !== null) {
    normalized.budget = collected.budget;
  }
  if (collected.target_season) {
    normalized.target_season = collected.target_season;
  }
  return normalized;
}

function profileToIntake(profile: AccountProfile): FarmerIntake {
  return {
    location: profile.location,
    farm_size: {
      value: profile.farm_size_value,
      unit: profile.farm_size_unit,
    },
    soil_type: profile.soil_type,
    water_availability: profile.water_availability,
    budget: profile.budget_bdt,
    target_season: profile.target_season,
  };
}

export function IntakeChat() {
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [runId, setRunId] = useState<string | null>(null);
  const [intake, setIntake] = useState<FarmerIntake>(initialIntake);
  const [plantingDate, setPlantingDate] = useState("");
  const [request, setRequest] = useState("");
  const [draft, setDraft] = useState("");
  const [requestedField, setRequestedField] = useState<IntakeField | null>(null);
  const [messages, setMessages] = useState<Message[]>([welcomeMessage]);
  const [events, setEvents] = useState<ProgressEvent[]>([]);
  const [run, setRun] = useState<AgentRun | null>(null);
  const [trace, setTrace] = useState<AgentTrace | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sessionReady, setSessionReady] = useState(false);
  const [profileName, setProfileName] = useState<string | null>(null);
  const [streamState, setStreamState] = useState<StreamState>("idle");
  const activeStream = useRef<AbortController | null>(null);
  const activeTrace = useRef<AbortController | null>(null);
  const cropSelectionInFlight = useRef<string | null>(null);

  const output = run?.safe_output;
  const locationOutput = isLocationConfirmation(output) ? output : null;
  const cropSelectionOutput = isCropSelection(output) ? output : null;
  const completedOutput = isCompletedOutput(output) ? output : null;
  const evidenceOutput = completedOutput || cropSelectionOutput;
  const rankedCrops =
    completedOutput?.crop_ranking.ranked_crops || cropSelectionOutput?.crops || [];
  const dataOrigins =
    output && "data_origins" in output ? output.data_origins || {} : {};
  const hasLiveProviderResult = Object.values(dataOrigins).includes("live");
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

  const handleRunMessage = useCallback((currentRun: AgentRun) => {
    const safe = currentRun.safe_output;
    if ("collected_intake" in safe && safe.collected_intake) {
      setIntake(normalizeCollectedIntake(safe.collected_intake));
    }
    if ("message" in safe && safe.message) {
      setMessages((current) => {
        const boundary = "type" in safe ? safe.type : currentRun.status;
        const messageId = `${currentRun.run_id}:advisor:${boundary}:${safe.message}`;
        if (current.some((message) => message.id === messageId)) {
          return current;
        }
        return [
          ...current,
          {
            id: messageId,
            sender: "advisor",
            body: safe.message,
          },
        ];
      });
    }
    setRequestedField(
      "requested_field" in safe ? safe.requested_field : null,
    );
    setStreamState(streamStateForRun(currentRun));
    setError(runErrorMessage(currentRun));
  }, []);

  const refreshTrace = useCallback((traceRunId: string) => {
    activeTrace.current?.abort();
    const controller = new AbortController();
    activeTrace.current = controller;
    void getAgentTrace(traceRunId, controller.signal)
      .then((currentTrace) => {
        if (!controller.signal.aborted) {
          setTrace(currentTrace);
        }
      })
      .catch(() => {
        // Trace loading must not block the farmer-visible result.
      })
      .finally(() => {
        if (activeTrace.current === controller) {
          activeTrace.current = null;
        }
      });
  }, []);

  useEffect(() => {
    const stored = loadTier0Session();
    const controller = new AbortController();
    activeStream.current = controller;
    void (async () => {
      await Promise.resolve();
      if (controller.signal.aborted) {
        return;
      }
      if (!stored) {
        if (getAccountToken()) {
          try {
            const profile = await getProfile(controller.signal);
            if (!controller.signal.aborted) {
              setIntake(profileToIntake(profile));
              setProfileName(profile.display_name);
              setMessages((current) => [
                ...current,
                {
                  id: "saved-profile-loaded",
                  sender: "advisor",
                  body: `Welcome back, ${profile.display_name}. Your saved farm details are ready, so you can start with what you want to plan.`,
                },
              ]);
            }
          } catch (caught) {
            if (!isAbortError(caught) && !controller.signal.aborted) {
              setError(
                "Your account is signed in, but the saved farm profile could not be loaded. You can still provide details in this conversation.",
              );
            }
          }
        }
        if (!controller.signal.aborted) {
          setSessionReady(true);
        }
        return;
      }
      setSessionReady(true);
      setConversationId(stored.conversation_id);
      setRunId(stored.run_id);
      setIntake(stored.intake);
      setPlantingDate(stored.planting_date);
      if (!stored.run_id) {
        return;
      }
      setBusy(true);
      setStreamState("reconnecting");
      try {
        let currentRun = await getAgentRun(stored.run_id!, controller.signal);
        if (currentRun.status === "queued") {
          setStreamState("streaming");
          await streamProgress(
            `/api/v1/agent/runs/${stored.run_id}/events`,
            (event) => {
              setEvents((current) => mergeProgressEvent(current, event));
            },
            { signal: controller.signal },
          );
          currentRun = await getAgentRun(stored.run_id!, controller.signal);
        } else if (currentRun.status === "running") {
          currentRun = await waitForAgentRun(stored.run_id!, {
            signal: controller.signal,
          });
        }
        if (
          currentRun.status === "waiting_for_input" ||
          currentRun.status === "completed" ||
          currentRun.status === "failed" ||
          currentRun.status === "cancelled"
        ) {
          await streamProgress(
            `/api/v1/agent/runs/${stored.run_id}/events`,
            (event) => {
              setEvents((current) => mergeProgressEvent(current, event));
            },
            { signal: controller.signal },
          );
          currentRun = await getAgentRun(stored.run_id!, controller.signal);
        }
        setRun(currentRun);
        handleRunMessage(currentRun);
        refreshTrace(stored.run_id!);
      } catch (caught) {
        if (!isAbortError(caught)) {
          setError(
            caught instanceof Error
              ? caught.message
              : "The saved conversation could not be restored.",
          );
          setStreamState("failed");
        }
      } finally {
        if (!controller.signal.aborted) {
          setBusy(false);
        }
        if (activeStream.current === controller) {
          activeStream.current = null;
        }
      }
    })();

    return () => {
      controller.abort();
      activeStream.current?.abort();
      activeStream.current = null;
      activeTrace.current?.abort();
      activeTrace.current = null;
    };
  }, [handleRunMessage, refreshTrace]);

  useEffect(() => {
    if (!sessionReady) {
      return;
    }
    if (!conversationId && !runId) {
      clearTier0Session();
      return;
    }
    saveTier0Session({
      version: 1,
      conversation_id: conversationId,
      run_id: runId,
      intake,
      planting_date: plantingDate,
    });
  }, [
    conversationId,
    intake,
    plantingDate,
    runId,
    sessionReady,
  ]);

  async function consumeAccepted(
    accepted: { run_id: string; stream_url: string },
  ): Promise<AgentRun> {
    activeStream.current?.abort();
    const controller = new AbortController();
    activeStream.current = controller;
    setRunId(accepted.run_id);
    setStreamState("connecting");
    let streamFailure: unknown = null;
    let reachedSemanticBoundary = false;
    let lastLiveEventId: number | undefined;
    const recordEvent = (event: ProgressEvent) => {
      if (terminalProgressEvents.has(event.event)) {
        reachedSemanticBoundary = true;
      }
      setEvents((current) => mergeProgressEvent(current, event));
    };
    const recordLiveEvent = (event: ProgressEvent) => {
      lastLiveEventId =
        lastLiveEventId === undefined
          ? event.sequence
          : Math.max(lastLiveEventId, event.sequence);
      recordEvent(event);
    };
    try {
      setStreamState("streaming");
      await streamProgress(accepted.stream_url, recordLiveEvent, {
        signal: controller.signal,
      });
    } catch (caught) {
      if (isAbortError(caught)) {
        throw caught;
      }
      streamFailure = caught;
      setStreamState("reconnecting");
    }

    try {
      let currentRun = await getAgentRun(accepted.run_id, controller.signal);
      let replayAfterWait = false;
      if (currentRun.status === "queued" || currentRun.status === "running") {
        replayAfterWait = true;
        currentRun = await waitForAgentRun(accepted.run_id, {
          signal: controller.signal,
        });
      }
      if (streamFailure || replayAfterWait || !reachedSemanticBoundary) {
        await streamProgress(accepted.stream_url, recordEvent, {
          lastEventId: lastLiveEventId,
          signal: controller.signal,
        });
        currentRun = await getAgentRun(accepted.run_id, controller.signal);
      }
      setRun(currentRun);
      handleRunMessage(currentRun);
      refreshTrace(accepted.run_id);
      return currentRun;
    } catch (caught) {
      if (!isAbortError(caught)) {
        setStreamState("failed");
      }
      throw caught;
    } finally {
      if (activeStream.current === controller) {
        activeStream.current = null;
      }
    }
  }

  function beginActionRequest(): AbortController {
    activeStream.current?.abort();
    activeTrace.current?.abort();
    activeTrace.current = null;
    const controller = new AbortController();
    activeStream.current = controller;
    return controller;
  }

  async function beginOrContinue(
    message: string,
    nextIntake: FarmerIntake,
    replyToField?: IntakeField,
  ) {
    const actionController = beginActionRequest();
    setBusy(true);
    setError(null);
    try {
      const activeConversation =
        conversationId || (await createConversation(actionController.signal));
      if (actionController.signal.aborted) return;
      setConversationId(activeConversation);
      const accepted = await createAgentRun(
        activeConversation,
        message,
        nextIntake,
        plantingDate,
        actionController.signal,
        replyToField,
      );
      if (actionController.signal.aborted) return;
      await consumeAccepted(accepted);
    } catch (caught) {
      if (!isAbortError(caught)) {
        setError(caught instanceof Error ? caught.message : "The request failed.");
      }
    } finally {
      if (activeStream.current === actionController) {
        activeStream.current = null;
      }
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
      await beginOrContinue(answer, nextIntake, requestedField);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Check this value.");
    }
  }

  async function chooseLocation(candidate: LocationCandidate) {
    if (!conversationId) return;
    const actionController = beginActionRequest();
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
      const accepted = await confirmLocation(
        conversationId,
        candidate,
        actionController.signal,
      );
      if (actionController.signal.aborted) return;
      await consumeAccepted(accepted);
    } catch (caught) {
      if (!isAbortError(caught)) {
        setError(
          caught instanceof Error
            ? caught.message
            : "Location confirmation failed.",
        );
      }
    } finally {
      if (activeStream.current === actionController) {
        activeStream.current = null;
      }
      setBusy(false);
    }
  }

  async function chooseCrop(crop: RankedCrop) {
    if (!conversationId || cropSelectionInFlight.current) return;
    cropSelectionInFlight.current = crop.crop_id;
    const actionController = beginActionRequest();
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
      const accepted = await selectCrop(
        conversationId,
        crop.crop_id,
        actionController.signal,
      );
      if (actionController.signal.aborted) return;
      await consumeAccepted(accepted);
    } catch (caught) {
      if (!isAbortError(caught)) {
        setError(
          caught instanceof Error ? caught.message : "Crop selection failed.",
        );
      }
    } finally {
      if (activeStream.current === actionController) {
        activeStream.current = null;
      }
      cropSelectionInFlight.current = null;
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
      if (!isAbortError(caught)) {
        setError(caught instanceof Error ? caught.message : "Retry failed.");
      }
    } finally {
      setBusy(false);
    }
  }

  function startOver() {
    activeStream.current?.abort();
    activeStream.current = null;
    activeTrace.current?.abort();
    activeTrace.current = null;
    cropSelectionInFlight.current = null;
    clearTier0Session();
    setConversationId(null);
    setRunId(null);
    setIntake({});
    setPlantingDate("");
    setRequest("");
    setDraft("");
    setRequestedField(null);
    setMessages([welcomeMessage]);
    setEvents([]);
    setRun(null);
    setTrace(null);
    setBusy(false);
    setError(null);
    setStreamState("idle");
  }

  const terminalFailure =
    run?.status === "failed" || run?.status === "cancelled";

  return (
    <div className="tier0-flow">
      <div className="intake-layout">
        <section className="chat-card" aria-labelledby="conversation-heading">
          <div className="chat-card__header">
            <div>
              <span className="live-indicator">
                <span aria-hidden="true" />
                {busy
                  ? "Agent working"
                  : hasLiveProviderResult
                    ? "Live provider result"
                    : "Waiting for verified data"}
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
            {conversationId ? (
              <button
                className="secondary-button"
                onClick={startOver}
                type="button"
              >
                Start over
              </button>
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

          {!runId ? (
            <form className="tier0-start-form" onSubmit={submitInitial}>
              <label htmlFor="farm-request">Farm request</label>
              <textarea
                id="farm-request"
                onChange={(event) => setRequest(event.target.value)}
                placeholder="Example: I have some land near Rangpur and want a profitable winter crop."
                rows={3}
                value={request}
              />
              <VoiceInputButton
                disabled={busy}
                onTranscript={(text) =>
                  setRequest((current) => [current.trim(), text].filter(Boolean).join(" "))
                }
              />
              <p>
                Start with whatever you know. You can also fill any details below;
                AgriSense will ask only for the rest.
              </p>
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
                    placeholder="Village/upazila, district"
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
                  <select
                    onChange={(event) =>
                      setIntake((current) => ({
                        ...current,
                        target_season:
                          (event.target.value as FarmerIntake["target_season"]) ||
                          undefined,
                      }))
                    }
                    value={intake.target_season || ""}
                  >
                    <option value="">Choose a season</option>
                    <option value="Rabi">Rabi / winter (full crop coverage)</option>
                    <option value="Kharif 1">Kharif 1 / Aus</option>
                    <option value="Kharif 2">Kharif 2 / Aman</option>
                  </select>
                </label>
                <label>
                  Planting date (optional)
                  <input
                    onChange={(event) => setPlantingDate(event.target.value)}
                    type="date"
                    value={plantingDate}
                  />
                </label>
              </div>
              <p>
                Leave the planting date blank to use the next validated planting
                window for the selected crop and season.
              </p>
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
                {categoricalOptions[requestedField] ? (
                  <select
                    autoFocus
                    id="farmer-reply"
                    onChange={(event) => setDraft(event.target.value)}
                    value={draft}
                  >
                    <option value="">Choose one available value</option>
                    {categoricalOptions[requestedField]?.map((value) => (
                      <option key={value} value={value}>{value}</option>
                    ))}
                  </select>
                ) : (
                  <>
                    <textarea
                      autoFocus
                      id="farmer-reply"
                      onChange={(event) => setDraft(event.target.value)}
                      placeholder={fieldPlaceholders[requestedField]}
                      rows={2}
                      value={draft}
                    />
                    <VoiceInputButton
                      disabled={busy}
                      onTranscript={(text) =>
                        setDraft((current) =>
                          [current.trim(), text].filter(Boolean).join(" "),
                        )
                      }
                    />
                  </>
                )}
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
                  ? "Farm plan completed. Continue below with scheduling or scenarios."
                  : "Use the action below to continue the same conversation."}
            </div>
          )}

          {error ? (
            <div className="runtime-error" role="alert">
              <p>{error}</p>
              {terminalFailure ? (
                <button className="secondary-button" onClick={startOver} type="button">
                  Start a new plan
                </button>
              ) : runId ? (
                <button className="secondary-button" onClick={retryStream} type="button">
                  Reconnect progress
                </button>
              ) : null}
            </div>
          ) : null}
        </section>

        <aside className="profile-card" aria-labelledby="profile-heading">
          <div className="profile-card__heading">
            <div>
              <p className="eyebrow">Current conversation details</p>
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
          <p>
            {profileName
              ? `${profileName}'s saved farm profile is loaded into this conversation.`
              : getAccountToken()
                ? "Your signed-in farm profile is available to the advisor."
                : "Anonymous details stay with this browser conversation. Sign in to reuse farm details in future plans."}
          </p>
        </aside>
      </div>

      <ProgressPanel events={events} state={streamState} />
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
      {completedOutput ? (
        <PostPlanAssistant
          conversationId={conversationId || run?.conversation_id || ""}
          finance={completedOutput.finance}
          intake={intake}
          plan={completedOutput.season_plan}
          selectedCropId={completedOutput.selected_crop_id}
        />
      ) : null}
      {trace ? <TracePanel trace={trace} /> : null}
      <span className="sr-only" aria-live="polite">
        {milestoneEvents.length} of {milestones.length} workflow milestones received.
      </span>
    </div>
  );
}

function ProgressPanel({
  events,
  state,
}: {
  events: ProgressEvent[];
  state: StreamState;
}) {
  const received = milestones.filter((name) =>
    events.some((event) => event.event === name),
  );
  const failed = events.some((event) => event.event === "failed") || state === "failed";
  const stateLabel: Record<StreamState, string> = {
    idle: `${received.length} milestones`,
    connecting: "Connecting",
    streaming: "Streaming",
    reconnecting: "Reconnecting",
    waiting: "Waiting for farmer",
    completed: "Completed",
    failed: "Failed safely",
  };
  const stateTone =
    state === "failed"
      ? "failed"
      : state === "connecting" ||
          state === "streaming" ||
          state === "reconnecting"
        ? "streaming"
        : "completed";
  return (
    <section className="section-card progress-panel" aria-labelledby="progress-heading">
      <div className="section-card__heading">
        <div>
          <p className="eyebrow">Live SSE progress</p>
          <h2 id="progress-heading">Controlled graph milestones</h2>
        </div>
        <span className={`stream-status stream-status--${stateTone}`}>
          <span aria-hidden="true" />
          {stateLabel[state]}
        </span>
      </div>
      <ol className="milestone-grid" aria-live="polite">
        {milestones.map((name) => (
          <li className={received.includes(name) ? "received" : undefined} key={name}>
            <span aria-hidden="true">{received.includes(name) ? "✓" : "·"}</span>
            {name.replaceAll("_", " ")}
          </li>
        ))}
        {failed ? (
          <li className="received failed">
            <span aria-hidden="true">!</span>
            failed
          </li>
        ) : null}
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
          <h2 id="crops-heading">Review the complete ranked crop list</h2>
        </div>
        {weather ? (
          <span className="calculation-pill">
            {weather.data_origin} · {formatNumber(weather.temperature_c)} °C · {formatNumber(weather.forecast_precipitation_mm)} mm rain
          </span>
        ) : null}
      </div>
      {weather ? (
        <p className="source-line">
          {weather.attribution || "Weather data by Open-Meteo.com"} · provider: {weather.provider || "Open-Meteo"}
        </p>
      ) : null}
      <div className="crop-grid">
        {crops.map((crop) => (
          <article className={`crop-card${crop.rank === 1 ? " crop-card--best" : ""}`} key={crop.crop_id}>
            <div className="crop-card__topline">
              <span className="rank">#{crop.rank}</span>
              <span className="recommended-pill">{crop.budget_status}</span>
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
              <div><span>Cost per acre</span><strong>{formatBdt(crop.cost_per_acre_bdt)}</strong></div>
              <div><span>Affordable area</span><strong>{formatNumber(crop.affordable_area_acres)} acres</strong></div>
              {crop.budget_status === "OVER_BUDGET" ? (
                <div><span>Budget gap</span><strong>{formatBdt(crop.budget_gap_bdt)}</strong></div>
              ) : null}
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
            <p className="source-line">{crop.data_origin} · {crop.source_ids.length} structured source IDs</p>
            <button
              className="primary-button"
              disabled={
                disabled ||
                selectedCropId === crop.crop_id ||
                crop.budget_status === "OVER_BUDGET"
              }
              onClick={() => onChoose(crop)}
              type="button"
            >
              {selectedCropId === crop.crop_id
                ? "Selected"
                : crop.budget_status === "OVER_BUDGET"
                  ? "Over budget"
                  : `Choose ${crop.crop}`}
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
            <span>{citation.data_origin} · {citation.organization} · similarity {citation.similarity_score.toFixed(3)}</span>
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
          <p className="eyebrow">
            {plan.planning_basis === "confirmed_planting_date"
              ? "Dated season calendar"
              : "Dated calendar from sourced planting window"}
          </p>
          <h2 id="season-heading">{plan.crop}: planting through harvest</h2>
        </div>
        <span className="calculation-pill">
          {plan.planting_date && plan.harvest_date
            ? `${formatCalendarDate(plan.planting_date)} → ${formatCalendarDate(plan.harvest_date)}`
            : `${formatMonthDay(plan.planting_window_start)} → ${formatMonthDay(plan.planting_window_end)}`}
        </span>
      </div>
      <ol className="timeline">
        {plan.activities.map((activity) => (
          <li key={`${activity.sequence}:${activity.title}`}>
            <div className="timeline__date">
              <span>{String(activity.sequence).padStart(2, "0")}</span>
              <time>
                {activity.scheduled_date
                  ? formatCalendarDate(activity.scheduled_date)
                  : formatTimingWindow(activity.timing_window)}
              </time>
            </div>
            <div className="timeline__marker" aria-hidden="true"><span /></div>
            <article className="timeline__content">
              <div className="timeline__topline"><span className="activity-tag">{activity.activity_type}</span></div>
              <h3>{activity.title}</h3>
              <p>{formatTimingWindow(activity.timing_window)}</p>
              <p>{activity.quantity === null ? "No quantity required" : `${formatNumber(activity.quantity)} ${activity.unit || ""}`}</p>
              {activity.weather_affected ? <p className="weather-note">Weather affected: {activity.weather_risk_codes.join(", ")}</p> : null}
              <p className="source-line">Sources: {activity.source_ids.join(", ")}</p>
            </article>
          </li>
        ))}
      </ol>
      <p className="source-line">
        {plan.data_origin} · {plan.planning_basis === "confirmed_planting_date"
          ? "dates use the farmer-confirmed planting date."
          : "dates use the current or next sourced planting window; confirm before field action."}
      </p>
    </section>
  );
}

export function FinancePanel({ finance }: { finance: FinanceProjection }) {
  const [projection, setProjection] = useState(finance);
  const [draftCosts, setDraftCosts] = useState<Record<string, string>>(
    Object.fromEntries(
      finance.line_items
        .filter((item) => item.included_in_total)
        .map((item) => [item.category, String(item.amount_bdt_per_acre)]),
    ),
  );
  const [draftYield, setDraftYield] = useState(String(finance.expected_yield_kg_per_acre));
  const [draftPrice, setDraftPrice] = useState(String(finance.selling_price_bdt_per_kg));
  const [recalculating, setRecalculating] = useState(false);
  const [recalculationError, setRecalculationError] = useState<string | null>(null);

  async function submitRecalculation(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setRecalculating(true);
    setRecalculationError(null);
    try {
      setProjection(
        await recalculateFinance({
          crop_id: finance.crop_id,
          farm_size: finance.normalized_area_acres,
          farm_size_unit: "acre",
          budget_bdt: finance.farmer_budget_bdt,
          cost_overrides_bdt_per_acre: draftCosts,
          expected_yield_kg_per_acre: draftYield,
          selling_price_bdt_per_kg: draftPrice,
        }),
      );
    } catch (caught) {
      setRecalculationError(
        caught instanceof Error ? caught.message : "The projection could not be recalculated.",
      );
    } finally {
      setRecalculating(false);
    }
  }

  const editableItems = projection.line_items.filter((item) => item.included_in_total);
  const referenceItems = projection.line_items.filter((item) => !item.included_in_total);
  return (
    <section className="section-card" aria-labelledby="finance-heading">
      <div className="section-card__heading">
        <div>
          <p className="eyebrow">Deterministic financial projection</p>
          <h2 id="finance-heading">{projection.crop} projection for {formatNumber(projection.normalized_area_acres)} acres</h2>
        </div>
        <span className="calculation-pill">{projection.formula_version}</span>
      </div>
      <form className="explanation" onSubmit={submitRecalculation}>
        <strong>Edit per-acre assumptions</strong>
        <p>All totals are recalculated by the deterministic backend.</p>
        <div className="form-grid">
          {editableItems.map((item) => (
            <label key={item.category}>
              {item.item_name} (BDT/acre)
              <input
                min="0"
                onChange={(event) =>
                  setDraftCosts((current) => ({
                    ...current,
                    [item.category]: event.target.value,
                  }))
                }
                required
                step="0.01"
                type="number"
                value={draftCosts[item.category] ?? String(item.amount_bdt_per_acre)}
              />
            </label>
          ))}
          <label>
            Expected yield (kg/acre)
            <input min="0.01" onChange={(event) => setDraftYield(event.target.value)} required step="0.01" type="number" value={draftYield} />
          </label>
          <label>
            Selling price (BDT/kg)
            <input min="0.01" onChange={(event) => setDraftPrice(event.target.value)} required step="0.01" type="number" value={draftPrice} />
          </label>
        </div>
        <button className="secondary-button" disabled={recalculating} type="submit">
          {recalculating ? "Recalculating…" : "Recalculate projection"}
        </button>
        {recalculationError ? <p className="runtime-warning">{recalculationError}</p> : null}
      </form>
      <div className="finance-layout">
        <div className="finance-table-wrap">
          <table className="finance-table">
            <thead><tr><th>Cost item</th><th>Per acre</th><th>Total</th><th>Source</th></tr></thead>
            <tbody>
              {editableItems.map((item) => (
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
            <div><dt>Total cost</dt><dd>{formatBdt(projection.total_cost_bdt)}</dd></div>
            <div><dt>Expected production</dt><dd>{formatNumber(projection.expected_production_kg)} kg</dd></div>
            <div><dt>Revenue</dt><dd>{formatBdt(projection.revenue_bdt)}</dd></div>
            <div className="projection-summary__primary"><dt>Net profit</dt><dd>{formatBdt(projection.net_profit_bdt)}</dd></div>
            <div><dt>ROI</dt><dd>{formatPercent(projection.roi_percent)}</dd></div>
            <div><dt>Break-even price</dt><dd>{formatBdt(projection.break_even_price_bdt_per_kg)}/kg</dd></div>
            {projection.budget_status ? (
              <div><dt>Budget status</dt><dd>{projection.budget_status}</dd></div>
            ) : null}
            {projection.budget_gap_bdt !== null ? (
              <div><dt>Budget gap</dt><dd>{formatBdt(projection.budget_gap_bdt)}</dd></div>
            ) : null}
            {projection.affordable_area_acres !== null ? (
              <div><dt>Affordable area</dt><dd>{formatNumber(projection.affordable_area_acres)} acres</dd></div>
            ) : null}
          </dl>
        </aside>
      </div>
      <div className="explanation">
        <strong>Calculation assumptions</strong>
        <ul>
          {projection.assumptions.map((assumption) => (
            <li key={assumption}>{assumption}</li>
          ))}
        </ul>
      </div>
      <details className="explanation">
        <summary>Inspect source reference rows</summary>
        <ul>
          {referenceItems.map((item) => (
            <li key={item.record_id}>
              {item.item_name}: {formatBdt(item.amount_bdt_per_acre)}/acre · {item.source_ids.join(", ")}
            </li>
          ))}
        </ul>
      </details>
      <p className="source-line">{projection.data_origin} · values use confirmed farm size and structured records.</p>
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
