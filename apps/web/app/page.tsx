import Link from "next/link";

import { FixtureNotice } from "@/components/fixture-notice";
import { PageHeader } from "@/components/page-header";

const workflow = [
  {
    number: "01",
    label: "Share your farm",
    detail: "A targeted conversation captures only missing facts.",
    href: "/conversation",
    state: "Live",
  },
  {
    number: "02",
    label: "Compare three crops",
    detail: "Inspect scores, weather, reasons, risk, and sources.",
    href: "/recommendations",
    state: "Preview",
  },
  {
    number: "03",
    label: "Review the season",
    detail: "See dated work, itemized costs, and projection outputs.",
    href: "/plans/demo-plan",
    state: "Preview",
  },
  {
    number: "04",
    label: "Inspect the run",
    detail: "Judges can verify safe events, tools, and calculations.",
    href: "/traces/demo-run",
    state: "Streaming",
  },
] as const;

export default function HomePage() {
  return (
    <div className="page">
      <PageHeader
        actions={
          <Link className="primary-button" href="/conversation">
            Start with your farm
            <span aria-hidden="true">→</span>
          </Link>
        }
        description="A calm, transparent path from an incomplete farmer request to a source-backed crop plan—with every important step available for inspection."
        eyebrow="Autonomous agricultural advisor"
        title="Good farm decisions should be clear enough to trust."
      />

      <FixtureNotice>
        The conversation route runs the complete backend flow. Standalone
        recommendation, plan, and trace preview routes keep isolated mock data
        for UI demos and are labeled as fixtures.
      </FixtureNotice>

      <section className="workflow-overview" aria-labelledby="workflow-heading">
        <div className="inline-section-heading">
          <div>
            <p className="eyebrow">One guided workflow</p>
            <h2 id="workflow-heading">From question to harvest plan</h2>
          </div>
          <p>Designed for farmers first, with evidence close at hand.</p>
        </div>
        <div className="workflow-grid">
          {workflow.map((item) => (
            <Link href={item.href} key={item.number}>
              <div className="workflow-card__meta">
                <span>{item.number}</span>
                <span>{item.state}</span>
              </div>
              <h3>{item.label}</h3>
              <p>{item.detail}</p>
              <span className="workflow-card__arrow" aria-hidden="true">
                ↗
              </span>
            </Link>
          ))}
        </div>
      </section>

      <section className="evidence-strip" aria-labelledby="evidence-heading">
        <div className="evidence-strip__lead">
          <p className="eyebrow">Evidence at a glance</p>
          <h2 id="evidence-heading">Nothing important hides behind the answer.</h2>
        </div>
        <dl>
          <div>
            <dt>Profile fields</dt>
            <dd>6 required</dd>
            <span>Missing values are never guessed</span>
          </div>
          <div>
            <dt>Crop choices</dt>
            <dd>3 compared</dd>
            <span>Deterministic score breakdown</span>
          </div>
          <div>
            <dt>Season steps</dt>
            <dd>6 shown</dd>
            <span>Dated from preparation to harvest</span>
          </div>
          <div>
            <dt>Safe trace</dt>
            <dd>6 events</dd>
            <span>Inputs, outputs, status, and timing</span>
          </div>
        </dl>
      </section>

      <section className="weather-card">
        <div className="weather-card__icon" aria-hidden="true">
          ☼
        </div>
        <div className="weather-card__copy">
          <p className="eyebrow">Fixture weather evidence</p>
          <h2>Rangpur Sadar</h2>
          <p>
            A visible weather snapshot shows exactly which temperature and
            rainfall values influenced the preview ranking.
          </p>
          <span>
            Geocoding preview: OpenStreetMap / Nominatim attribution · Weather
            data by Open-Meteo.com
          </span>
        </div>
        <dl>
          <div>
            <dt>Temperature</dt>
            <dd>18.4–27.1 °C</dd>
          </div>
          <div>
            <dt>7-day rain</dt>
            <dd>4.8 mm</dd>
          </div>
          <div>
            <dt>Updated</dt>
            <dd>Fixture · 09:42</dd>
          </div>
        </dl>
      </section>
    </div>
  );
}
