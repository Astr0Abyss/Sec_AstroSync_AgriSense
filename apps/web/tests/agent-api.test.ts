// @vitest-environment node

import { afterEach, describe, expect, it, vi } from "vitest";

import {
  API_BASE_URL,
  confirmLocation,
  createAgentRun,
  createConversation,
  getAgentTrace,
  selectCrop,
  streamProgress,
} from "@/lib/agent-api";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("Tier 0 API client", () => {
  it("uses the existing conversation and agent routes without browser secrets", async () => {
    const fetchMock = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            conversation_id: "conversation-1",
            thread_id: "conversation-1",
          }),
          { status: 201 },
        ),
      )
      .mockImplementation(
        async () =>
        new Response(
          JSON.stringify({
            run_id: "run-1",
            status: "queued",
            stream_url: "/api/v1/agent/runs/run-1/events",
          }),
          { status: 202 },
        ),
      );
    vi.stubGlobal("fetch", fetchMock);

    const conversationId = await createConversation();
    await createAgentRun(
      conversationId,
      "Need a crop",
      { location: "Rangpur" },
      "2026-11-15",
      undefined,
      "farm_size",
    );
    await confirmLocation(conversationId, {
      display_name: "Rangpur, Bangladesh",
      latitude: 25.74,
      longitude: 89.28,
      place_type: "city",
      importance: 0.7,
    });
    await selectCrop(conversationId, "mustard");

    expect(fetchMock.mock.calls.map(([url]) => url)).toEqual([
      `${API_BASE_URL}/api/v1/conversations`,
      `${API_BASE_URL}/api/v1/agent/runs`,
      `${API_BASE_URL}/api/v1/conversations/conversation-1/confirm-location`,
      `${API_BASE_URL}/api/v1/conversations/conversation-1/select-crop`,
    ]);
    expect(
      JSON.parse(String(fetchMock.mock.calls[1]?.[1]?.body)),
    ).toMatchObject({
      conversation_id: "conversation-1",
      message: "Need a crop",
      reply_to_field: "farm_size",
    });
    const requestBodies = fetchMock.mock.calls
      .map(([, init]) => String(init?.body || ""))
      .join(" ");
    expect(requestBodies).not.toMatch(
      /DATABASE_URL|OPENAI_API_KEY|credential|password|token/i,
    );
  });

  it("parses live SSE progress and reads the persisted trace route", async () => {
    const encoder = new TextEncoder();
    const stream = new ReadableStream({
      start(controller) {
        controller.enqueue(
          encoder.encode(
            'event: crops_ranked\ndata: {"event":"crops_ranked","run_id":"run-1","sequence":1,"occurred_at":"2026-07-24T08:00:00Z","name":"rank_crops","status":"completed","payload":{}}\n\n',
          ),
        );
        controller.close();
      },
    });
    const fetchMock = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(
        new Response(stream, {
          status: 200,
          headers: { "Content-Type": "text/event-stream; charset=utf-8" },
        }),
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            run: {
              run_id: "run-1",
              conversation_id: "conversation-1",
              status: "completed",
              safe_output: {},
            },
            steps: [],
          }),
          { status: 200 },
        ),
      );
    vi.stubGlobal("fetch", fetchMock);

    const events: string[] = [];
    await streamProgress("/api/v1/agent/runs/run-1/events", (event) => {
      events.push(event.event);
    });
    await getAgentTrace("run-1");

    expect(events).toEqual(["crops_ranked"]);
    expect(fetchMock.mock.calls[1]?.[0]).toBe(
      `${API_BASE_URL}/api/v1/agent/runs/run-1/trace`,
    );
  });

  it("parses fragmented CRLF frames and terminal failure events", async () => {
    const encoder = new TextEncoder();
    const payloads = [
      '{"event":"intake_started","run_id":"run-1","sequence":0,"occurred_at":"2026-07-24T08:00:00Z","name":"extract_intake","status":"started","payload":{}}',
      '{"event":"failed","run_id":"run-1","sequence":1,"occurred_at":"2026-07-24T08:00:01Z","name":"agrisense_tier0","status":"failed","payload":{"error_code":"weather_unavailable"}}',
    ];
    const chunks = [
      `id: 0\r\nevent: intake_started\r\ndata: ${payloads[0]}\r`,
      `\n\r\nid: 1\r\nevent: failed\r\ndata: ${payloads[1]}\r\n`,
      "\r\n",
    ];
    const stream = new ReadableStream({
      start(controller) {
        for (const chunk of chunks) {
          controller.enqueue(encoder.encode(chunk));
        }
        controller.close();
      },
    });
    const fetchMock = vi.fn<typeof fetch>().mockResolvedValue(
      new Response(stream, {
        status: 200,
        headers: { "Content-Type": "text/event-stream" },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    const events: string[] = [];
    await streamProgress("/events", (event) => events.push(event.event), {
      lastEventId: 17,
    });

    expect(events).toEqual(["intake_started", "failed"]);
    expect(fetchMock.mock.calls[0]?.[1]?.headers).toMatchObject({
      Accept: "text/event-stream",
      "Last-Event-ID": "17",
    });
  });

  it("cancels and releases the stream reader when its signal aborts", async () => {
    let cancelled = false;
    const stream = new ReadableStream({
      cancel() {
        cancelled = true;
      },
    });
    vi.stubGlobal(
      "fetch",
      vi.fn<typeof fetch>().mockResolvedValue(
        new Response(stream, {
          status: 200,
          headers: { "Content-Type": "text/event-stream" },
        }),
      ),
    );
    const controller = new AbortController();
    const pending = streamProgress("/events", vi.fn(), {
      signal: controller.signal,
    });

    await Promise.resolve();
    controller.abort();

    await expect(pending).rejects.toMatchObject({ name: "AbortError" });
    expect(cancelled).toBe(true);
  });
});
