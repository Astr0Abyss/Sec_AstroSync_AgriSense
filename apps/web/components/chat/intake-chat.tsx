"use client";

import { useState } from "react";

import { farmFields, intakeMessages } from "@/lib/mock-fixtures";

type LocalMessage = (typeof intakeMessages)[number];

const quickReplies = [
  "I have shallow-pump irrigation",
  "Water is limited",
  "I depend on rainfall",
] as const;

export function IntakeChat() {
  const [messages, setMessages] = useState<LocalMessage[]>([...intakeMessages]);
  const [draft, setDraft] = useState("");
  const [showProfile, setShowProfile] = useState(false);

  const confirmedCount = farmFields.filter(
    (field) => field.status === "confirmed",
  ).length;

  function submitMessage(message: string) {
    const trimmed = message.trim();
    if (!trimmed) {
      return;
    }

    const sequence = messages.length + 1;
    setMessages((current) => [
      ...current,
      {
        id: `local-${sequence}`,
        sender: "farmer",
        body: trimmed,
        timestamp: "Now",
      },
      {
        id: `local-${sequence}-reply`,
        sender: "advisor",
        body: "Thanks — this demo shell captured your reply locally. The live agent will validate it, update the profile, and ask only for the remaining budget.",
        timestamp: "Now",
      },
    ]);
    setDraft("");
  }

  return (
    <div className="intake-layout">
      <section className="chat-card" aria-labelledby="conversation-heading">
        <div className="chat-card__header">
          <div>
            <span className="live-indicator">
              <span aria-hidden="true" />
              Conversation active
            </span>
            <h2 id="conversation-heading">Tell me about your farm</h2>
          </div>
          <span className="conversation-id">CONV · DEMO 01</span>
        </div>

        <div className="messages" aria-live="polite">
          {messages.map((message) => (
            <article
              className={`message message--${message.sender}`}
              key={message.id}
            >
              <div className="message__meta">
                <strong>
                  {message.sender === "advisor" ? "AgriSense" : "You"}
                </strong>
                <time>{message.timestamp}</time>
              </div>
              <p>{message.body}</p>
            </article>
          ))}
        </div>

        <div className="quick-replies" aria-label="Suggested replies">
          {quickReplies.map((reply) => (
            <button key={reply} type="button" onClick={() => setDraft(reply)}>
              {reply}
            </button>
          ))}
        </div>

        <form
          className="message-composer"
          onSubmit={(event) => {
            event.preventDefault();
            submitMessage(draft);
          }}
        >
          <label htmlFor="farmer-reply">Your reply</label>
          <div>
            <textarea
              id="farmer-reply"
              onChange={(event) => setDraft(event.target.value)}
              placeholder="For example: I can irrigate twice during the season…"
              rows={2}
              value={draft}
            />
            <button className="primary-button" type="submit">
              Send
              <span aria-hidden="true">→</span>
            </button>
          </div>
          <p>Local interaction only — this fixture does not call the agent API.</p>
        </form>
      </section>

      <aside className="profile-card" aria-labelledby="profile-heading">
        <div className="profile-card__heading">
          <div>
            <p className="eyebrow">Farm profile</p>
            <h2 id="profile-heading">
              {confirmedCount} of {farmFields.length} confirmed
            </h2>
          </div>
          <span className="progress-ring" aria-label="67 percent complete">
            67%
          </span>
        </div>
        <div
          className="progress-bar"
          role="progressbar"
          aria-valuemax={farmFields.length}
          aria-valuemin={0}
          aria-valuenow={confirmedCount}
        >
          <span style={{ width: `${(confirmedCount / farmFields.length) * 100}%` }} />
        </div>
        <p className="profile-card__intro">
          AgriSense asks only for facts it still needs. Missing values are never
          guessed.
        </p>

        <dl className="farm-fields">
          {farmFields.map((field) => (
            <div key={field.id}>
              <dt>
                <span
                  aria-hidden="true"
                  className={`field-status field-status--${field.status}`}
                >
                  {field.status === "confirmed" ? "✓" : "!"}
                </span>
                {field.label}
              </dt>
              <dd>{field.value}</dd>
            </div>
          ))}
        </dl>

        <button
          className="secondary-button secondary-button--full"
          onClick={() => setShowProfile((current) => !current)}
          type="button"
        >
          {showProfile ? "Close correction preview" : "Correct a confirmed fact"}
        </button>

        {showProfile ? (
          <div className="correction-preview" role="status">
            <strong>Correction boundary ready</strong>
            <p>
              The live form will send corrections through the documented farm
              profile route and preserve history.
            </p>
          </div>
        ) : null}
      </aside>
    </div>
  );
}
