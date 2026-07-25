"use client";

const TOKEN_KEY = "agrisense.account.token.v1";
export const AUTH_SESSION_CHANGED_EVENT = "agrisense:auth-session-changed";
let sessionRevision = 0;

function notifySessionChanged(): void {
  if (typeof window !== "undefined") {
    sessionRevision += 1;
    window.dispatchEvent(new Event(AUTH_SESSION_CHANGED_EVENT));
  }
}

export function getAccountToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.sessionStorage.getItem(TOKEN_KEY);
}

export function hasAccountSession(): boolean {
  return getAccountToken() !== null;
}

export function getAuthSessionRevision(): number {
  return sessionRevision;
}

export function subscribeToAuthSession(onChange: () => void): () => void {
  if (typeof window === "undefined") return () => undefined;
  window.addEventListener(AUTH_SESSION_CHANGED_EVENT, onChange);
  return () => window.removeEventListener(AUTH_SESSION_CHANGED_EVENT, onChange);
}

export function saveAccountToken(token: string): void {
  window.sessionStorage.setItem(TOKEN_KEY, token);
  notifySessionChanged();
}

export function clearAccountToken(): void {
  if (typeof window !== "undefined") {
    window.sessionStorage.removeItem(TOKEN_KEY);
    notifySessionChanged();
  }
}
