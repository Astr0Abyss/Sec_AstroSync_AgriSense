import type { ReactNode } from "react";

export function StatePanel({
  action,
  description,
  icon,
  title,
  tone = "neutral",
}: {
  action?: ReactNode;
  description: string;
  icon: string;
  title: string;
  tone?: "neutral" | "danger" | "warning";
}) {
  return (
    <div className={`state-panel state-panel--${tone}`}>
      <span aria-hidden="true" className="state-panel__icon">
        {icon}
      </span>
      <h3>{title}</h3>
      <p>{description}</p>
      {action}
    </div>
  );
}
