"use client";

import Link from "next/link";
import {
  useEffect,
  useState,
  useSyncExternalStore,
  type ReactNode,
} from "react";

import { getProfile } from "@/lib/account-api";
import {
  getAuthSessionRevision,
  hasAccountSession,
  subscribeToAuthSession,
} from "@/lib/auth-session";

const navigation = [
  { href: "/", label: "Overview", index: "01" },
  { href: "/conversation", label: "Farmer intake", index: "02" },
  { href: "/profile", label: "Farmer profile", index: "03" },
  { href: "/advanced", label: "Planning lab", index: "04" },
  { href: "/disease-detection", label: "Plant health", index: "05" },
  { href: "/system", label: "System status", index: "06" },
] as const;

export function AppShell({ children }: Readonly<{ children: ReactNode }>) {
  const hasSession = useSyncExternalStore(
    subscribeToAuthSession,
    hasAccountSession,
    () => false,
  );
  const sessionRevision = useSyncExternalStore(
    subscribeToAuthSession,
    getAuthSessionRevision,
    () => 0,
  );
  const [profileIdentity, setProfileIdentity] = useState<{
    name: string;
    revision: number;
  } | null>(null);

  useEffect(() => {
    if (!hasSession) return;
    const controller = new AbortController();
    void getProfile(controller.signal)
      .then((profile) => {
        if (!controller.signal.aborted) {
          setProfileIdentity({
            name: profile.display_name || "Farmer profile",
            revision: sessionRevision,
          });
        }
      })
      .catch(() => {
        // Keep the authenticated navigation affordance during transient API
        // failures. The profile page will surface an actionable error.
      });
    return () => controller.abort();
  }, [hasSession, sessionRevision]);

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
            Live advisor
          </span>
          <Link className="judge-link" href="/conversation#trace-heading">
            Judge trace
            <span aria-hidden="true">↗</span>
          </Link>
          {hasSession ? (
            <Link className="judge-link" href="/profile">
              {profileIdentity?.revision === sessionRevision
                ? profileIdentity.name
                : "Farmer profile"}
            </Link>
          ) : (
            <Link className="judge-link" href="/signin">Sign in</Link>
          )}
        </div>
      </header>

      <div className="workspace">
        <aside className="sidebar">
          <div className="sidebar__intro">
            <p className="eyebrow">Farmer workspace</p>
            <p>One clear path from a farmer’s question to an inspectable plan.</p>
          </div>
          <nav aria-label="AgriSense product areas">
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
              The conversation route uses the live advisor APIs. Trace links
              appear after a backend run has been created.
            </p>
          </div>
        </aside>

        <main className="main-content">{children}</main>
      </div>
    </div>
  );
}
