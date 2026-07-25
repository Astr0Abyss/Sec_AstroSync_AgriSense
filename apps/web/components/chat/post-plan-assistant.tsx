"use client";

import Link from "next/link";
import { useEffect, useRef, useState, type FormEvent } from "react";

import {
  simulateScenario,
  type ScenarioResult,
} from "@/lib/advanced-api";
import {
  isAbortError,
  type FarmerIntake,
  type FinanceProjection,
  type SeasonActivity,
  type SeasonPlan,
} from "@/lib/agent-api";
import {
  formatBdtNumber,
  formatPercent,
  formatTimingWindow,
} from "@/lib/display-format";

type PostPlanMessage = {
  id: string;
  sender: "advisor" | "farmer";
  body: string;
};

type ScenarioDeltas = {
  costPercent: number;
  yieldPercent: number;
  pricePercent: number;
  rainfallPercent: number;
  budgetPercent: number;
};

const initialDeltas: ScenarioDeltas = {
  costPercent: 10,
  yieldPercent: 0,
  pricePercent: 5,
  rainfallPercent: -20,
  budgetPercent: 0,
};

function scheduleResponse(
  label: "fertilizer" | "irrigation",
  activities: SeasonActivity[],
): string {
  const matching = activities.filter(
    (activity) => activity.activity_type === label,
  );
  if (matching.length === 0) {
    return `The validated ${label} schedule is not present in this farm plan, so I will not invent one. Review the cited agronomy source or regenerate the plan when validated ${label} records are available.`;
  }
  const steps = matching.map((activity, index) => {
    const date = formatTimingWindow(
      activity.scheduled_date || activity.timing_window,
    );
    const quantity =
      activity.quantity !== null && activity.unit
        ? ` — ${activity.quantity} ${activity.unit}`
        : "";
    return `${index + 1}. ${date}: ${activity.title}${quantity}`;
  });
  return `${label === "fertilizer" ? "Fertilizer" : "Irrigation"} schedule from your finalized, source-backed calendar:\n${steps.join("\n")}`;
}

function scenarioResponse(result: ScenarioResult, deltas: ScenarioDeltas): string {
  const direction =
    Number(result.comparison.net_profit_bdt) >= 0 ? "increases" : "decreases";
  return [
    `Scenario: costs ${deltas.costPercent >= 0 ? "+" : ""}${deltas.costPercent}%, yield ${deltas.yieldPercent >= 0 ? "+" : ""}${deltas.yieldPercent}%, price ${deltas.pricePercent >= 0 ? "+" : ""}${deltas.pricePercent}%, rainfall ${deltas.rainfallPercent >= 0 ? "+" : ""}${deltas.rainfallPercent}%.`,
    `Baseline net profit: BDT ${formatBdtNumber(result.baseline.net_profit_bdt)}. Scenario net profit: BDT ${formatBdtNumber(result.scenario.net_profit_bdt)}.`,
    `Net profit ${direction} by BDT ${formatBdtNumber(Math.abs(Number(result.comparison.net_profit_bdt)))}; scenario ROI is ${formatPercent(result.scenario.roi_percent)}.`,
    ...result.advisories,
  ].join("\n");
}

export function PostPlanAssistant({
  conversationId,
  finance,
  intake,
  plan,
  selectedCropId,
}: {
  conversationId: string;
  finance: FinanceProjection;
  intake: FarmerIntake;
  plan: SeasonPlan;
  selectedCropId: string;
}) {
  const [draft, setDraft] = useState("");
  const [messages, setMessages] = useState<PostPlanMessage[]>([
    {
      id: "post-plan-welcome",
      sender: "advisor",
      body: `Your ${plan.crop} plan is finalized. You can keep chatting here for its fertilizer schedule, irrigation schedule, or a deterministic scenario simulation.`,
    },
  ]);
  const [deltas, setDeltas] = useState<ScenarioDeltas>(initialDeltas);
  const [running, setRunning] = useState(false);
  const scenarioRequest = useRef<AbortController | null>(null);

  useEffect(
    () => () => {
      scenarioRequest.current?.abort();
    },
    [],
  );

  function addMessage(sender: PostPlanMessage["sender"], body: string) {
    setMessages((current) => [
      ...current,
      {
        id: `${sender}-${Date.now()}-${current.length}`,
        sender,
        body,
      },
    ]);
  }

  function showSchedule(kind: "fertilizer" | "irrigation") {
    addMessage("farmer", `Show my ${kind} schedule.`);
    addMessage("advisor", scheduleResponse(kind, plan.activities));
  }

  async function runScenario(announceRequest = true) {
    scenarioRequest.current?.abort();
    const controller = new AbortController();
    scenarioRequest.current = controller;
    setRunning(true);
    if (announceRequest) {
      addMessage("farmer", "Run this scenario for my selected crop.");
    }
    try {
      const result = await simulateScenario(
        {
          cropId: selectedCropId,
          farmSize: intake.farm_size?.value || finance.normalized_area_acres,
          farmSizeUnit: intake.farm_size?.unit || "acre",
          budgetBdt: intake.budget ?? finance.farmer_budget_bdt,
          deltas,
        },
        controller.signal,
      );
      if (!controller.signal.aborted) {
        addMessage("advisor", scenarioResponse(result, deltas));
      }
    } catch (caught) {
      if (!isAbortError(caught) && !controller.signal.aborted) {
        addMessage(
          "advisor",
          caught instanceof Error
            ? `The scenario could not be calculated: ${caught.message}`
            : "The scenario could not be calculated.",
        );
      }
    } finally {
      if (!controller.signal.aborted) {
        setRunning(false);
      }
      if (scenarioRequest.current === controller) {
        scenarioRequest.current = null;
      }
    }
  }

  async function submitMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const question = draft.trim();
    if (!question || running) return;
    setDraft("");
    const normalized = question.toLowerCase();
    addMessage("farmer", question);
    if (normalized.includes("fertil")) {
      addMessage("advisor", scheduleResponse("fertilizer", plan.activities));
    } else if (
      normalized.includes("irrig") ||
      normalized.includes("water")
    ) {
      addMessage("advisor", scheduleResponse("irrigation", plan.activities));
    } else if (
      normalized.includes("scenario") ||
      normalized.includes("what if") ||
      normalized.includes("simulate")
    ) {
      await runScenario(false);
    } else {
      addMessage(
        "advisor",
        "I can continue with the finalized plan’s fertilizer schedule, irrigation schedule, or a scenario using the percentage controls below.",
      );
    }
  }

  function updateDelta(field: keyof ScenarioDeltas, value: string) {
    const parsed = Number(value);
    setDeltas((current) => ({
      ...current,
      [field]: Number.isFinite(parsed) ? parsed : 0,
    }));
  }

  return (
    <section className="section-card post-plan-chat" aria-labelledby="post-plan-heading">
      <div className="section-card__heading">
        <div>
          <p className="eyebrow">Continue after crop selection</p>
          <h2 id="post-plan-heading">Plan assistant</h2>
        </div>
        <span className="stream-status stream-status--completed">Plan ready</span>
      </div>

      <div className="post-plan-chat__messages" aria-live="polite">
        {messages.map((message) => (
          <article className={`message message--${message.sender}`} key={message.id}>
            <strong>{message.sender === "advisor" ? "AgriSense" : "You"}</strong>
            <p>{message.body}</p>
          </article>
        ))}
      </div>

      <div className="post-plan-chat__actions">
        <button className="secondary-button" onClick={() => showSchedule("fertilizer")} type="button">
          Fertilizer schedule
        </button>
        <button className="secondary-button" onClick={() => showSchedule("irrigation")} type="button">
          Irrigation schedule
        </button>
        <button className="primary-button" disabled={running} onClick={() => void runScenario()} type="button">
          {running ? "Simulating…" : "Run scenario"}
        </button>
        <Link
          className="primary-button"
          href={`/disease-detection?conversationId=${conversationId}&crop=${encodeURIComponent(plan.crop)}`}
        >
          Plant disease detection
        </Link>
      </div>

      <fieldset className="scenario-controls">
        <legend>Scenario changes (%)</legend>
        {([
          ["costPercent", "Cost"],
          ["yieldPercent", "Yield"],
          ["pricePercent", "Sale price"],
          ["rainfallPercent", "Rainfall"],
          ["budgetPercent", "Budget"],
        ] as const).map(([field, label]) => (
          <label key={field}>
            {label}
            <input
              max={500}
              min={field === "rainfallPercent" ? -100 : -90}
              onChange={(event) => updateDelta(field, event.target.value)}
              type="number"
              value={deltas[field]}
            />
          </label>
        ))}
      </fieldset>

      <form className="message-composer" onSubmit={submitMessage}>
        <label htmlFor="post-plan-question">Ask about this finalized plan</label>
        <div>
          <textarea
            id="post-plan-question"
            onChange={(event) => setDraft(event.target.value)}
            placeholder="For example: show my fertilizer schedule or simulate lower rainfall"
            rows={2}
            value={draft}
          />
          <button className="primary-button" disabled={running || !draft.trim()} type="submit">
            Send
          </button>
        </div>
        <p>Schedules use the validated calendar; scenarios use deterministic finance calculations.</p>
      </form>
    </section>
  );
}
