import Link from "next/link";

import {
  formatBdt,
  formatCalendarDate,
  formatPercent,
} from "@/lib/display-format";
import type { SavedPlanSummary } from "@/lib/plan-api";

export function SavedPlans({ plans }: { plans: SavedPlanSummary[] }) {
  return (
    <section className="section-card saved-plans" aria-labelledby="saved-plans-heading">
      <div className="section-card__heading">
        <div>
          <p className="eyebrow">Account plan history</p>
          <h2 id="saved-plans-heading">Your saved crop plans</h2>
        </div>
        <span>{plans.length} saved</span>
      </div>
      {plans.length === 0 ? (
        <p>Your finalized crop plans will appear here automatically.</p>
      ) : (
        <div className="saved-plans__grid">
          {plans.map((plan) => (
            <article key={plan.plan_id}>
              <p className="eyebrow">{formatCalendarDate(plan.created_at)}</p>
              <h3>{plan.crop}</h3>
              <dl>
                <div><dt>Total cost</dt><dd>{formatBdt(plan.total_cost_bdt)}</dd></div>
                <div><dt>Net profit</dt><dd>{formatBdt(plan.net_profit_bdt)}</dd></div>
                <div>
                  <dt>ROI</dt>
                  <dd>
                    {plan.roi_percent === null
                      ? "—"
                      : formatPercent(plan.roi_percent)}
                  </dd>
                </div>
              </dl>
              <div className="saved-plans__actions">
                <Link className="secondary-button" href={`/plans/${plan.plan_id}`}>
                  View detailed plan
                </Link>
                <Link
                  className="primary-button"
                  href={`/disease-detection?planId=${plan.plan_id}&crop=${encodeURIComponent(plan.crop)}`}
                >
                  Plant disease detection
                </Link>
              </div>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
