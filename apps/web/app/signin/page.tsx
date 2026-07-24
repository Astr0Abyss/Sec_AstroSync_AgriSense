"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";

import { signIn } from "@/lib/account-api";
import { clearTier0Session } from "@/lib/conversation-session";

export default function SignInPage() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    const data = new FormData(event.currentTarget);
    try {
      await signIn(String(data.get("phone") || ""), String(data.get("password") || ""));
      clearTier0Session();
      router.push("/conversation");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Sign-in failed safely.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="page account-page">
      <header className="page-header">
        <p className="eyebrow">Farmer account</p>
        <h1>Welcome back.</h1>
        <p>Sign in to reuse your confirmed farm profile and saved recommendations.</p>
      </header>
      <form className="account-form account-form--compact" onSubmit={submit}>
        <label>
          Robi or Airtel number
          <input name="phone" inputMode="tel" autoComplete="tel" required />
        </label>
        <label>
          Password
          <input
            name="password"
            type="password"
            minLength={8}
            maxLength={128}
            autoComplete="current-password"
            required
          />
        </label>
        {error ? <p className="form-error" role="alert">{error}</p> : null}
        <button className="primary-button" disabled={submitting} type="submit">
          {submitting ? "Signing in…" : "Sign in"}
        </button>
        <p>Need an account? <Link href="/signup">Create one</Link>.</p>
      </form>
    </section>
  );
}
