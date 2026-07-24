import { seasonActivities } from "@/lib/mock-fixtures";

export function SeasonCalendar() {
  return (
    <section className="section-card" aria-labelledby="calendar-heading">
      <div className="section-card__heading">
        <div>
          <p className="eyebrow">Dated activity plan</p>
          <h2 id="calendar-heading">From land preparation to harvest</h2>
        </div>
        <div className="season-window">
          <span>Season window</span>
          <strong>27 Oct 2026 — 03 Feb 2027</strong>
        </div>
      </div>

      <ol className="timeline">
        {seasonActivities.map((activity, index) => (
          <li key={activity.id}>
            <div className="timeline__date">
              <span>{String(index + 1).padStart(2, "0")}</span>
              <time dateTime={activity.date}>{activity.dayLabel}</time>
            </div>
            <div className="timeline__marker" aria-hidden="true">
              <span />
            </div>
            <article className="timeline__content">
              <div className="timeline__topline">
                <span
                  className={`activity-tag activity-tag--${activity.category.toLowerCase()}`}
                >
                  {activity.category}
                </span>
                <strong>{activity.cost}</strong>
              </div>
              <h3>{activity.title}</h3>
              <p>{activity.description}</p>
              <dl>
                <div>
                  <dt>Quantity</dt>
                  <dd>{activity.quantity}</dd>
                </div>
                <div>
                  <dt>Evidence</dt>
                  <dd>{activity.source}</dd>
                </div>
              </dl>
              {activity.weatherNote ? (
                <p className="weather-note">
                  <span aria-hidden="true">☂</span>
                  {activity.weatherNote}
                </p>
              ) : null}
            </article>
          </li>
        ))}
      </ol>
    </section>
  );
}
