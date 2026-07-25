"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import {
  formatBdt,
  formatCalendarDate,
  formatMonthDay,
  formatPercent,
  formatTimingWindow,
} from "@/lib/display-format";
import { getSavedPlan, type SavedPlanDetail } from "@/lib/plan-api";

export default function PlanPage() {
  const { planId } = useParams<{ planId: string }>();
  const [plan, setPlan] = useState<SavedPlanDetail | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    getSavedPlan(planId, controller.signal)
      .then(setPlan)
      .catch((caught: unknown) => {
        if (!controller.signal.aborted) {
          setError(caught instanceof Error ? caught.message : "Saved plan unavailable.");
        }
      });
    return () => controller.abort();
  }, [planId]);

  if (!plan) {
    return (
      <div className="page route-error">
        <h1>Saved crop plan</h1>
        <p role={error ? "alert" : undefined}>{error || "Loading your saved plan…"}</p>
        {error ? <Link href="/profile">Return to profile</Link> : null}
      </div>
    );
  }

  return (
    <div className="page saved-plan-detail">
      <header className="page-header">
        <p className="eyebrow">Saved to your farmer profile</p>
        <h1>{plan.crop} plan</h1>
        <p>Created {formatCalendarDate(plan.created_at)}</p>
        {plan.planting_date && plan.harvest_date ? (
          <p>
            Planting {formatCalendarDate(plan.planting_date)} · Expected harvest{" "}
            {formatCalendarDate(plan.harvest_date)}
          </p>
        ) : plan.planting_window_start && plan.planting_window_end ? (
          <p>
            Supported planting window: {formatMonthDay(plan.planting_window_start)}–{" "}
            {formatMonthDay(plan.planting_window_end)}. Exact calendar dates require a
            farmer-confirmed planting date.
          </p>
        ) : (
          <p>Exact calendar dates require a farmer-confirmed planting date.</p>
        )}
        <div className="saved-plans__actions">
          <Link className="secondary-button" href="/profile">All saved plans</Link>
          <Link
            className="primary-button"
            href={`/disease-detection?planId=${plan.plan_id}&crop=${encodeURIComponent(plan.crop)}`}
          >
            Plant disease detection
          </Link>
        </div>
      </header>

      <section className="section-card">
        <div className="section-card__heading">
          <div><p className="eyebrow">Dated calendar</p><h2>Farm activities</h2></div>
        </div>
        <ol className="timeline">
          {plan.activities.map((activity) => (
            <li key={`${activity.sequence}-${activity.title}`}>
              <span>
                {activity.scheduled_date
                  ? formatCalendarDate(activity.scheduled_date)
                  : formatTimingWindow(activity.timing_window)}
              </span>
              <i aria-hidden="true" />
              <div className="timeline__content">
                <strong>{activity.title}</strong>
                <p>{activity.description}</p>
                {activity.quantity !== null ? (
                  <p>{activity.quantity} {activity.unit}</p>
                ) : null}
              </div>
            </li>
          ))}
        </ol>
      </section>

      <section className="section-card projection-summary">
        <div>
          <p className="eyebrow">Deterministic finance</p>
          <h2>Financial result</h2>
        </div>
        <dl>
          <div><dt>Total cost</dt><dd>{formatBdt(plan.finance.total_cost_bdt)}</dd></div>
          <div><dt>Revenue</dt><dd>{formatBdt(plan.finance.revenue_bdt)}</dd></div>
          <div><dt>Net profit</dt><dd>{formatBdt(plan.finance.net_profit_bdt)}</dd></div>
          <div>
            <dt>ROI</dt>
            <dd>
              {plan.finance.roi_percent === null
                ? "—"
                : formatPercent(plan.finance.roi_percent)}
            </dd>
          </div>
        </dl>
      </section>
    </div>
  );
}
