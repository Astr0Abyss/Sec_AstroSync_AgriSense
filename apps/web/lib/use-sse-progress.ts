"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import type { TraceEventFixture } from "@/lib/mock-fixtures";

export type ProgressStreamState =
  | "idle"
  | "streaming"
  | "completed"
  | "failed";

export interface UseSseProgressOptions {
  events: readonly TraceEventFixture[];
  autoStart?: boolean;
  speed?: number;
}

/**
 * Replays contract-shaped SSE fixtures without opening a network connection.
 * A live EventSource adapter can replace this fixture transport when the
 * backend stream is implemented; consumers only depend on the returned state.
 */
export function useSseProgress({
  events,
  autoStart = true,
  speed = 1,
}: UseSseProgressOptions) {
  const [visibleEvents, setVisibleEvents] = useState<TraceEventFixture[]>([]);
  const [streamState, setStreamState] = useState<ProgressStreamState>(
    autoStart ? (events.length === 0 ? "completed" : "streaming") : "idle",
  );
  const [replayKey, setReplayKey] = useState(0);
  const timersRef = useRef<ReturnType<typeof setTimeout>[]>([]);

  const replay = useCallback(() => {
    timersRef.current.forEach(clearTimeout);
    timersRef.current = [];
    setVisibleEvents([]);
    setStreamState(
      autoStart ? (events.length === 0 ? "completed" : "streaming") : "idle",
    );
    setReplayKey((current) => current + 1);
  }, [autoStart, events.length]);

  useEffect(() => {
    timersRef.current.forEach(clearTimeout);
    timersRef.current = [];

    if (!autoStart || events.length === 0) {
      return;
    }

    const safeSpeed = speed > 0 ? speed : 1;

    events.forEach((event, index) => {
      const timer = setTimeout(() => {
        setVisibleEvents((current) => [...current, event]);

        if (index === events.length - 1) {
          setStreamState(
            event.eventType === "run.failed" ? "failed" : "completed",
          );
        }
      }, event.delayMs / safeSpeed);

      timersRef.current.push(timer);
    });

    return () => {
      timersRef.current.forEach(clearTimeout);
      timersRef.current = [];
    };
  }, [autoStart, events, replayKey, speed]);

  const progress = useMemo(
    () =>
      events.length === 0
        ? 100
        : Math.round((visibleEvents.length / events.length) * 100),
    [events.length, visibleEvents.length],
  );

  return {
    events: visibleEvents,
    latestEvent: visibleEvents.at(-1) ?? null,
    progress,
    replay,
    streamState,
  };
}
