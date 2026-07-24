"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";

import {
  ProfileFields,
  profileInputFromForm,
} from "@/components/account/profile-fields";
import { signUp } from "@/lib/account-api";
import { clearTier0Session } from "@/lib/conversation-session";

export default function SignUpPage() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    const form = event.currentTarget;
    const data = new FormData(form);
    try {
      await signUp({
        ...profileInputFromForm(form),
        phone: String(data.get("phone") || ""),
        password: String(data.get("password") || ""),
      });
      clearTier0Session();
      router.push("/conversation");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Sign-up failed safely.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="page account-page">
      <header className="page-header">
        <p className="eyebrow">Farmer account</p>
        <h1>Create your profile.</h1>
        <p>
          Saved facts are reused by the advisor, so you do not have to repeat
          the six required farm details in every conversation.
        </p>
      </header>
      <form className="account-form" onSubmit={submit}>
        <div className="account-form__grid">
          <label>
            Robi or Airtel number
            <input
              name="phone"
              inputMode="tel"
              placeholder="018XXXXXXXX or 016XXXXXXXX"
              autoComplete="tel"
              required
            />
            <small>Robi 018 and Airtel 016 numbers are supported.</small>
          </label>
          <label>
            Password
            <input
              name="password"
              type="password"
              minLength={8}
              maxLength={128}
              autoComplete="new-password"
              required
            />
          </label>
        </div>
        <ProfileFields />
        {error ? <p className="form-error" role="alert">{error}</p> : null}
        <button className="primary-button" disabled={submitting} type="submit">
          {submitting ? "Creating profile…" : "Create profile"}
        </button>
        <p>Already registered? <Link href="/signin">Sign in</Link>.</p>
      </form>
    </section>
  );
}
