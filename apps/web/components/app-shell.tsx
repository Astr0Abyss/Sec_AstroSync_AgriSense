import Link from "next/link";
import type { ReactNode } from "react";

const navigation = [
  { href: "/", label: "Overview", index: "01" },
  { href: "/conversation", label: "Farmer intake", index: "02" },
  { href: "/recommendations", label: "Crop comparison", index: "03" },
  { href: "/plans/demo-plan", label: "Season & finance", index: "04" },
  { href: "/traces/demo-run", label: "Agent trace", index: "05" },
  { href: "/system", label: "System status", index: "06" },
] as const;

export function AppShell({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <div className="app-shell">
      <header className="topbar">
        <Link className="brand" href="/" aria-label="AgriSense AI overview">
          <span aria-hidden="true" className="brand__mark">
            <span />
          </span>
          <span>
            AgriSense
            <small>Autonomous farm advisor</small>
          </span>
        </Link>
        <div className="topbar__meta">
          <span className="demo-badge">
            <span aria-hidden="true" />
            Live Tier 0
          </span>
          <Link className="judge-link" href="/traces/demo-run">
            Judge trace
            <span aria-hidden="true">↗</span>
          </Link>
        </div>
      </header>

      <div className="workspace">
        <aside className="sidebar">
          <div className="sidebar__intro">
            <p className="eyebrow">Tier 0 workspace</p>
            <p>One clear path from a farmer’s question to an inspectable plan.</p>
          </div>
          <nav aria-label="Tier 0 product areas">
            <ol className="sidebar-nav">
              {navigation.map((item) => (
                <li key={item.href}>
                  <Link href={item.href}>
                    <span>{item.index}</span>
                    {item.label}
                  </Link>
                </li>
              ))}
            </ol>
          </nav>
          <div className="sidebar__note">
            <span aria-hidden="true">i</span>
            <p>
              The conversation route uses live backend services. Preview routes
              remain clearly labeled fixtures.
            </p>
          </div>
        </aside>

        <main className="main-content">{children}</main>
      </div>
    </div>
  );
}
