"use client";

import { traceEvents } from "@/lib/mock-fixtures";
import { useSseProgress } from "@/lib/use-sse-progress";

export function AgentTrace() {
  const { events, latestEvent, progress, replay, streamState } = useSseProgress({
    events: traceEvents,
  });

  return (
    <div className="trace-layout">
      <section className="trace-stream" aria-labelledby="trace-stream-heading">
        <div className="trace-stream__header">
          <div>
            <span className={`stream-status stream-status--${streamState}`}>
              <span aria-hidden="true" />
              {streamState === "streaming"
                ? "Mock SSE streaming"
                : streamState}
            </span>
            <h2 id="trace-stream-heading">Run timeline</h2>
          </div>
          <button className="secondary-button" onClick={replay} type="button">
            Replay events
          </button>
        </div>

        <div className="stream-progress">
          <div
            role="progressbar"
            aria-label="Trace replay progress"
            aria-valuemax={100}
            aria-valuemin={0}
            aria-valuenow={progress}
          >
            <span style={{ width: `${progress}%` }} />
          </div>
          <span>{progress}%</span>
        </div>

        {events.length === 0 ? (
          <div className="trace-loading" role="status">
            <span aria-hidden="true" />
            Waiting for the first safe progress event…
          </div>
        ) : (
          <ol className="trace-list" aria-live="polite">
            {events.map((event, index) => (
              <li key={event.id}>
                <div className="trace-list__rail" aria-hidden="true">
                  <span>{String(index + 1).padStart(2, "0")}</span>
                  <i />
                </div>
                <article>
                  <div className="trace-list__meta">
                    <code>{event.eventType}</code>
                    <span>{event.elapsed}</span>
                  </div>
                  <h3>{event.title}</h3>
                  <p>{event.summary}</p>
                  <details>
                    <summary>Inspect safe payload</summary>
                    <dl>
                      {Object.entries(event.details).map(([key, value]) => (
                        <div key={key}>
                          <dt>{key.replaceAll("_", " ")}</dt>
                          <dd>
                            {Array.isArray(value) ? (
                              <ul>
                                {value.map((item) => (
                                  <li key={item}>{item}</li>
                                ))}
                              </ul>
                            ) : (
                              value
                            )}
                          </dd>
                        </div>
                      ))}
                    </dl>
                  </details>
                </article>
              </li>
            ))}
          </ol>
        )}
      </section>

      <aside className="run-inspector">
        <p className="eyebrow">Run inspector</p>
        <h2>Safe by design</h2>
        <dl>
          <div>
            <dt>Run ID</dt>
            <dd>run_demo_01</dd>
          </div>
          <div>
            <dt>Status</dt>
            <dd>{streamState}</dd>
          </div>
          <div>
            <dt>Visible events</dt>
            <dd>
              {events.length} / {traceEvents.length}
            </dd>
          </div>
          <div>
            <dt>Current node</dt>
            <dd>{latestEvent?.node ?? "Waiting"}</dd>
          </div>
          <div>
            <dt>Provider</dt>
            <dd>fixture-provider</dd>
          </div>
        </dl>
        <div className="privacy-note">
          <span aria-hidden="true">⌁</span>
          <p>
            <strong>Always omitted</strong>
            Private chain-of-thought, prompts, credentials, database URLs,
            authorization headers, and personal identifiers.
          </p>
        </div>
        <div className="event-contract">
          <span>Contract event names</span>
          <code>run.started</code>
          <code>node.completed</code>
          <code>tool.completed</code>
          <code>retrieval.completed</code>
          <code>calculation.completed</code>
          <code>run.completed</code>
        </div>
      </aside>
    </div>
  );
}
