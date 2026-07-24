import { errorFixture } from "@/lib/mock-fixtures";

import { StatePanel } from "./state-panel";

export function StateGallery() {
  return (
    <section className="state-gallery" aria-labelledby="state-gallery-heading">
      <div className="inline-section-heading">
        <div>
          <p className="eyebrow">Resilient experience</p>
          <h2 id="state-gallery-heading">Designed states</h2>
        </div>
        <p>Reusable patterns for every Tier 0 product view.</p>
      </div>
      <div className="state-grid">
        <div className="state-example">
          <span className="state-example__label">Loading</span>
          <div className="state-loading" role="status">
            <span className="loading-orb" aria-hidden="true" />
            <strong>Preparing your recommendations</strong>
            <p>Weather and evidence checks are still running.</p>
            <div>
              <i />
              <i />
              <i />
            </div>
          </div>
        </div>
        <div className="state-example">
          <span className="state-example__label">Empty</span>
          <StatePanel
            action={<button className="secondary-button">Start conversation</button>}
            description="Begin with a simple request. AgriSense will ask only for the missing farm facts."
            icon="＋"
            title="No farm conversation yet"
          />
        </div>
        <div className="state-example">
          <span className="state-example__label">Error</span>
          <StatePanel
            action={<button className="secondary-button">Try again</button>}
            description={`${errorFixture.error.message} Request ${errorFixture.request_id}.`}
            icon="!"
            title={errorFixture.error.code.replaceAll("_", " ")}
            tone="danger"
          />
        </div>
        <div className="state-example">
          <span className="state-example__label">Unavailable</span>
          <StatePanel
            description="Live recommendations are paused until the backend is reachable. Existing fixture previews remain labeled."
            icon="⌁"
            title="Advisor temporarily unavailable"
            tone="warning"
          />
        </div>
      </div>
    </section>
  );
}
