import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type {
  AcceptedRun,
  AgentRun,
  AgentTrace,
  FarmerIntake,
  ProgressEvent,
  ProgressEventType,
} from "@/lib/agent-api";
import {
  IntakeChat,
  mergeProgressEvent,
  progressEventKey,
} from "@/components/chat/intake-chat";
import {
  saveTier0Session,
  TIER0_SESSION_KEY,
} from "@/lib/conversation-session";
import {
  agentTrace,
  cropSelectionOutput,
  financeProjection,
  rankedCrops,
  seasonPlan,
} from "@/tests/fixtures/tier0-results";

const apiMocks = vi.hoisted(() => ({
  confirmLocation: vi.fn(),
  createAgentRun: vi.fn(),
  createConversation: vi.fn(),
  getAgentRun: vi.fn(),
  getAgentTrace: vi.fn(),
  selectCrop: vi.fn(),
  streamProgress: vi.fn(),
  waitForAgentRun: vi.fn(),
}));

vi.mock("@/lib/agent-api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/agent-api")>();
  return {
    ...actual,
    ...apiMocks,
  };
});

const expectedMilestones: ProgressEventType[] = [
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
];

function progressEvent(
  event: ProgressEventType,
  sequence: number,
  runId = "run-refresh",
): ProgressEvent {
  return {
    event,
    run_id: runId,
    sequence,
    occurred_at: `2026-07-24T08:00:${String(sequence).padStart(2, "0")}Z`,
    name: event,
    status: event === "failed" ? "failed" : "completed",
    payload: {},
  };
}

function waitingRun(overrides: Partial<AgentRun> = {}): AgentRun {
  return {
    run_id: "run-refresh",
    conversation_id: "conversation-refresh",
    status: "waiting_for_input",
    safe_output: cropSelectionOutput,
    error_code: null,
    error_message: null,
    provider: "test-provider",
    model: "test-model",
    fallback_reason: null,
    ...overrides,
  };
}

function completedRun(run = waitingRun()): AgentRun {
  return {
    ...run,
    status: "completed",
    safe_output: {
      message: "Your deterministic mustard plan is ready.",
      highlights: ["Mustard is the selected crop."],
      evidence_warning: null,
      selected_crop_id: "mustard",
      crop_ranking: {
        evaluated_crop_count: 3,
        ranked_crops: rankedCrops,
        blocked_crops: {},
        deterministic_policy_version: "crop-ranking-v1",
      },
      season_plan: seasonPlan,
      finance: financeProjection,
      weather: cropSelectionOutput.weather,
      citations: cropSelectionOutput.citations,
      source_ids: ["rag-source-1"],
    },
  };
}

function traceFor(run: AgentRun): AgentTrace {
  return {
    ...agentTrace,
    run,
  };
}

function seedSession(
  run: AgentRun,
  intake: FarmerIntake = {
    location: "Rangpur",
    farm_size: { value: 1, unit: "acre" },
    soil_type: "loam",
    water_availability: "irrigated",
    budget: 100_000,
    target_season: "Rabi",
  },
): void {
  saveTier0Session({
    version: 1,
    conversation_id: run.conversation_id,
    run_id: run.run_id,
    intake,
    planting_date: "2026-11-15",
  });
}

function configureRestoredRun(run: AgentRun): void {
  apiMocks.getAgentRun.mockResolvedValue(run);
  apiMocks.getAgentTrace.mockResolvedValue(traceFor(run));
  apiMocks.streamProgress.mockImplementation(
    async (
      _url: string,
      onEvent: (event: ProgressEvent) => void,
    ): Promise<void> => {
      onEvent(
        progressEvent(
          run.status === "failed" ? "failed" : "crop_selection_required",
          7,
          run.run_id,
        ),
      );
    },
  );
}

afterEach(() => {
  cleanup();
  window.sessionStorage.clear();
  vi.clearAllMocks();
});

describe("Tier 0 stream ordering and duplicate prevention", () => {
  it("keeps canonical milestones ordered and ignores replayed duplicates", () => {
    let events: ProgressEvent[] = [];
    for (const [sequence, event] of expectedMilestones.entries()) {
      events = mergeProgressEvent(events, progressEvent(event, sequence));
    }
    for (const [sequence, event] of expectedMilestones.entries()) {
      events = mergeProgressEvent(events, progressEvent(event, sequence + 100));
    }

    expect(events.map((event) => event.event)).toEqual(expectedMilestones);
    expect(new Set(events.map(progressEventKey))).toHaveLength(events.length);
  });

  it("deduplicates a replayed failed terminal event", () => {
    const first = progressEvent("failed", 15);
    const replay = progressEvent("failed", 115);

    expect(mergeProgressEvent([first], replay)).toEqual([first]);
  });

  it("deduplicates generic node events when replay regenerates the sequence", () => {
    const first = progressEvent("node.completed", 20);
    const replay = progressEvent("node.completed", 220);

    expect(mergeProgressEvent([first], replay)).toEqual([first]);
  });
});

describe("Tier 0 browser refresh and resume UI", () => {
  it("restores a crop-selection interrupt from session storage after refresh", async () => {
    const run = waitingRun();
    seedSession(run);
    configureRestoredRun(run);

    render(<IntakeChat />);

    expect(
      await screen.findByRole("heading", {
        name: "Review the complete ranked crop list",
      }),
    ).toBeVisible();
    expect(screen.getAllByRole("button", { name: /Choose / })).toHaveLength(3);
    expect(screen.getByText("Waiting for farmer")).toBeVisible();
    expect(apiMocks.createConversation).not.toHaveBeenCalled();
    expect(apiMocks.createAgentRun).not.toHaveBeenCalled();
    expect(apiMocks.streamProgress).toHaveBeenCalledWith(
      `/api/v1/agent/runs/${run.run_id}/events`,
      expect.any(Function),
      expect.objectContaining({ signal: expect.any(AbortSignal) }),
    );
    expect(window.sessionStorage.getItem(TIER0_SESSION_KEY)).toContain(
      run.conversation_id,
    );
    expect(window.sessionStorage.getItem(TIER0_SESSION_KEY)).not.toContain(
      "Recommend a profitable crop.",
    );
  });

  it("sends only one crop-selection request for rapid duplicate clicks", async () => {
    const run = waitingRun();
    const accepted: AcceptedRun = {
      run_id: run.run_id,
      status: "queued",
      stream_url: `/api/v1/agent/runs/${run.run_id}/events`,
    };
    seedSession(run);
    configureRestoredRun(run);
    apiMocks.selectCrop.mockResolvedValue(accepted);

    render(<IntakeChat />);
    const chooseMustard = await screen.findByRole("button", {
      name: "Choose Mustard",
    });

    fireEvent.click(chooseMustard);
    fireEvent.click(chooseMustard);

    await waitFor(() => {
      expect(apiMocks.selectCrop).toHaveBeenCalledTimes(1);
    });
    expect(apiMocks.selectCrop).toHaveBeenCalledWith(
      run.conversation_id,
      "mustard",
      expect.any(AbortSignal),
    );
  });

  it("shows a restored failure event and its safe backend message", async () => {
    const run = waitingRun({
      status: "failed",
      safe_output: {
        message: "Weather data is temporarily unavailable.",
        retryable: true,
        error_code: "weather_unavailable",
      },
      error_code: "weather_unavailable",
      error_message: "Weather data is temporarily unavailable.",
    });
    seedSession(run);
    configureRestoredRun(run);

    render(<IntakeChat />);

    expect(await screen.findByText("Failed safely")).toBeVisible();
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Weather data is temporarily unavailable.",
    );
    expect(screen.getByText("failed", { exact: true })).toBeVisible();
  });

  it("clears a terminal failure and its anonymous session before starting a new plan", async () => {
    const run = waitingRun({
      status: "failed",
      safe_output: {
        message: "Weather data is temporarily unavailable.",
        retryable: false,
        error_code: "weather_unavailable",
      },
      error_code: "weather_unavailable",
      error_message: "Weather data is temporarily unavailable.",
    });
    seedSession(run);
    configureRestoredRun(run);

    render(<IntakeChat />);

    fireEvent.click(await screen.findByRole("button", { name: "Start a new plan" }));

    expect(await screen.findByLabelText("Farm request")).toBeVisible();
    expect(screen.getByText("NEW THREAD")).toBeVisible();
    expect(screen.queryByText("Weather data is temporarily unavailable.")).toBeNull();
    await waitFor(() => {
      expect(window.sessionStorage.getItem(TIER0_SESSION_KEY)).toBeNull();
    });
  });

  it("sends an ambiguous natural-language follow-up with its requested field", async () => {
    const run = waitingRun({
      safe_output: {
        message: "How large is the farm?",
        missing_fields: ["farm_size"],
        requested_field: "farm_size",
      },
    });
    seedSession(run, {
      location: "Rangpur",
      soil_type: "loam",
      water_availability: "irrigated",
      budget: 100_000,
      target_season: "Rabi",
    });
    configureRestoredRun(run);
    apiMocks.createAgentRun.mockResolvedValue({
      run_id: run.run_id,
      status: "queued",
      stream_url: `/api/v1/agent/runs/${run.run_id}/events`,
    });

    render(<IntakeChat />);

    const reply = await screen.findByPlaceholderText("For example: around two bigha");
    fireEvent.change(reply, { target: { value: "around two bigha" } });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));

    await waitFor(() => expect(apiMocks.createAgentRun).toHaveBeenCalledTimes(1));
    const [
      conversationId,
      message,
      submittedIntake,
      plantingDate,
      signal,
      replyToField,
    ] = apiMocks.createAgentRun.mock.calls[0]!;
    expect(conversationId).toBe(run.conversation_id);
    expect(message).toBe("around two bigha");
    expect(submittedIntake).not.toHaveProperty("farm_size");
    expect(plantingDate).toBe("2026-11-15");
    expect(signal).toBeInstanceOf(AbortSignal);
    expect(replyToField).toBe("farm_size");
  });

  it("does not guess a farm-size unit from a bare number", async () => {
    const run = waitingRun({
      safe_output: {
        message: "How large is the farm?",
        missing_fields: ["farm_size"],
        requested_field: "farm_size",
      },
    });
    seedSession(run, { location: "Rangpur" });
    configureRestoredRun(run);
    apiMocks.createAgentRun.mockResolvedValue({
      run_id: run.run_id,
      status: "queued",
      stream_url: `/api/v1/agent/runs/${run.run_id}/events`,
    });

    render(<IntakeChat />);

    const reply = await screen.findByPlaceholderText("For example: around two bigha");
    fireEvent.change(reply, { target: { value: "2" } });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));

    await waitFor(() => expect(apiMocks.createAgentRun).toHaveBeenCalledTimes(1));
    expect(apiMocks.createAgentRun.mock.calls[0]![2]).not.toHaveProperty(
      "farm_size",
    );
    expect(apiMocks.createAgentRun.mock.calls[0]![5]).toBe("farm_size");
  });

  it("lets OpenAI structure nuanced free-text follow-ups", async () => {
    const run = waitingRun({
      safe_output: {
        message: "Where is the farm?",
        missing_fields: ["location"],
        requested_field: "location",
      },
    });
    seedSession(run, {});
    configureRestoredRun(run);
    apiMocks.createAgentRun.mockResolvedValue({
      run_id: run.run_id,
      status: "queued",
      stream_url: `/api/v1/agent/runs/${run.run_id}/events`,
    });

    render(<IntakeChat />);

    const reply = await screen.findByPlaceholderText(
      "For example: Mithapukur, Rangpur",
    );
    fireEvent.change(reply, { target: { value: "somewhere near Rangpur city" } });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));

    await waitFor(() => expect(apiMocks.createAgentRun).toHaveBeenCalledTimes(1));
    expect(apiMocks.createAgentRun.mock.calls[0]![2]).not.toHaveProperty(
      "location",
    );
    expect(apiMocks.createAgentRun.mock.calls[0]![5]).toBe("location");
  });

  it("merges backend-collected intake into the visible conversation profile", async () => {
    const run = waitingRun({
      safe_output: {
        message: "What is the soil type?",
        missing_fields: ["soil_type", "water_availability", "budget"],
        requested_field: "soil_type",
        collected_intake: {
          location: "Rangpur",
          farm_size: { value: 2, unit: "bigha" },
          target_season: "Rabi",
        },
      },
    });
    seedSession(run, {});
    configureRestoredRun(run);

    render(<IntakeChat />);

    expect(await screen.findByText("3 of 6 supplied")).toBeVisible();
    expect(screen.getByText("Rangpur")).toBeVisible();
    expect(screen.getByText("2 bigha")).toBeVisible();
    expect(screen.getByText("Rabi")).toBeVisible();
  });

  it("clears a season that the backend rejects as unsupported", async () => {
    const run = waitingRun({
      safe_output: {
        message: "Which supported season would you like to use?",
        missing_fields: ["target_season"],
        requested_field: "target_season",
        collected_intake: {
          location: "Rangpur",
          farm_size: { value: 2, unit: "bigha" },
          target_season: null,
        },
      },
    });
    seedSession(run, {
      location: "Rangpur",
      farm_size: { value: 2, unit: "bigha" },
      target_season: "Kharif 1",
    });
    configureRestoredRun(run);

    render(<IntakeChat />);

    expect(await screen.findByText("2 of 6 supplied")).toBeVisible();
    expect(screen.getByLabelText("Target season")).toHaveValue("");
    expect(screen.getByRole("option", { name: "Kharif 1" })).toBeVisible();
  });

  it("guides the initial request and constrains the structured target season", async () => {
    render(<IntakeChat />);

    const request = await screen.findByLabelText("Farm request");
    expect(request).toHaveAttribute(
      "placeholder",
      "Example: I have some land near Rangpur and want a profitable winter crop.",
    );

    const season = screen.getByRole("combobox", { name: "Target season" });
    expect(screen.getByRole("option", { name: "Choose a season" })).toBeVisible();
    expect(
      screen.getByRole("option", { name: "Rabi / winter (full crop coverage)" }),
    ).toBeVisible();
    expect(screen.getByRole("option", { name: "Kharif 1 / Aus" })).toBeVisible();
    expect(screen.getByRole("option", { name: "Kharif 2 / Aman" })).toBeVisible();

    fireEvent.change(season, { target: { value: "Kharif 1" } });
    expect(season).toHaveValue("Kharif 1");
  });

  it("polls and replays after a disconnected action stream", async () => {
    const waiting = waitingRun();
    const completed = completedRun(waiting);
    seedSession(waiting);
    configureRestoredRun(waiting);
    apiMocks.selectCrop.mockResolvedValue({
      run_id: waiting.run_id,
      status: "queued",
      stream_url: `/api/v1/agent/runs/${waiting.run_id}/events`,
    });

    render(<IntakeChat />);
    const chooseMustard = await screen.findByRole("button", {
      name: "Choose Mustard",
    });

    apiMocks.streamProgress
      .mockReset()
      .mockImplementationOnce(
        async (
          _url: string,
          onEvent: (event: ProgressEvent) => void,
        ): Promise<void> => {
          onEvent(progressEvent("weather_fetched", 42, waiting.run_id));
          throw new Error("connection interrupted");
        },
      )
      .mockImplementationOnce(
        async (
          _url: string,
          onEvent: (event: ProgressEvent) => void,
        ): Promise<void> => {
          onEvent(progressEvent("final_response_created", 80, waiting.run_id));
          onEvent(progressEvent("completed", 81, waiting.run_id));
        },
      );
    apiMocks.getAgentRun
      .mockReset()
      .mockResolvedValueOnce({ ...waiting, status: "running", safe_output: {} })
      .mockResolvedValueOnce(completed);
    apiMocks.waitForAgentRun.mockResolvedValue(completed);
    apiMocks.getAgentTrace.mockResolvedValue(traceFor(completed));

    fireEvent.click(chooseMustard);

    expect(
      await screen.findByText("Your deterministic mustard plan is ready."),
    ).toBeVisible();
    expect(screen.getByText("Please select one of the ranked crops.")).toBeVisible();
    expect(apiMocks.waitForAgentRun).toHaveBeenCalledWith(
      waiting.run_id,
      expect.objectContaining({ signal: expect.any(AbortSignal) }),
    );
    expect(apiMocks.streamProgress).toHaveBeenCalledTimes(2);
    expect(apiMocks.streamProgress.mock.calls[1]?.[2]).toEqual(
      expect.objectContaining({
        lastEventId: 42,
        signal: expect.any(AbortSignal),
      }),
    );
  });

  it("aborts an action stream when the route unmounts", async () => {
    const run = waitingRun();
    seedSession(run);
    configureRestoredRun(run);
    apiMocks.selectCrop.mockResolvedValue({
      run_id: run.run_id,
      status: "queued",
      stream_url: `/api/v1/agent/runs/${run.run_id}/events`,
    });
    let actionSignal: AbortSignal | undefined;
    apiMocks.streamProgress
      .mockImplementationOnce(
        async (
          _url: string,
          onEvent: (event: ProgressEvent) => void,
        ): Promise<void> => {
          onEvent(progressEvent("crop_selection_required", 7, run.run_id));
        },
      )
      .mockImplementationOnce(
        async (
          _url: string,
          _onEvent: (event: ProgressEvent) => void,
          options?: { signal?: AbortSignal },
        ): Promise<void> =>
          new Promise((_resolve, reject) => {
            actionSignal = options?.signal;
            options?.signal?.addEventListener(
              "abort",
              () => reject(new DOMException("Aborted", "AbortError")),
              { once: true },
            );
          }),
      );

    const view = render(<IntakeChat />);
    fireEvent.click(
      await screen.findByRole("button", { name: "Choose Mustard" }),
    );
    await waitFor(() => expect(actionSignal).toBeDefined());

    view.unmount();

    expect(actionSignal?.aborted).toBe(true);
  });

  it("does not start a stream when crop selection resolves after unmount", async () => {
    const run = waitingRun();
    const accepted: AcceptedRun = {
      run_id: run.run_id,
      status: "queued",
      stream_url: `/api/v1/agent/runs/${run.run_id}/events`,
    };
    seedSession(run);
    configureRestoredRun(run);
    let resolveSelection: ((value: AcceptedRun) => void) | undefined;
    apiMocks.selectCrop.mockImplementation(
      async () =>
        new Promise<AcceptedRun>((resolve) => {
          resolveSelection = resolve;
        }),
    );

    const view = render(<IntakeChat />);
    fireEvent.click(
      await screen.findByRole("button", { name: "Choose Mustard" }),
    );
    await waitFor(() => expect(apiMocks.selectCrop).toHaveBeenCalledTimes(1));
    const streamCallsBeforeUnmount = apiMocks.streamProgress.mock.calls.length;

    view.unmount();
    resolveSelection?.(accepted);
    await Promise.resolve();
    await Promise.resolve();

    expect(apiMocks.streamProgress).toHaveBeenCalledTimes(
      streamCallsBeforeUnmount,
    );
  });

  it("keeps the start form available when initial run creation fails", async () => {
    apiMocks.createConversation.mockResolvedValue("conversation-created");
    apiMocks.createAgentRun.mockRejectedValue(new Error("Run creation failed."));

    render(<IntakeChat />);
    const request = screen.getByLabelText("Farm request");
    fireEvent.change(request, {
      target: { value: "Recommend crops for my farm." },
    });
    fireEvent.click(screen.getByRole("button", { name: "Start real advice" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Run creation failed.",
    );
    expect(screen.getByLabelText("Farm request")).toBeVisible();
    expect(apiMocks.createAgentRun).toHaveBeenCalledTimes(1);
  });
});
