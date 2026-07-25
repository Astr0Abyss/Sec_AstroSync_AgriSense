"use client";

import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";

import {
  ProfileFields,
  profileInputFromForm,
} from "@/components/account/profile-fields";
import {
  type AccountProfile,
  getProfile,
  signOut,
  updateProfile,
} from "@/lib/account-api";
import { SavedPlans } from "@/components/account/saved-plans";
import { clearTier0Session } from "@/lib/conversation-session";
import { getSavedPlans, type SavedPlanSummary } from "@/lib/plan-api";

export default function ProfilePage() {
  const router = useRouter();
  const [profile, setProfile] = useState<AccountProfile | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [plans, setPlans] = useState<SavedPlanSummary[]>([]);
  const [plansError, setPlansError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    getProfile(controller.signal)
      .then(setProfile)
      .catch((reason: unknown) => {
        if (!controller.signal.aborted) {
          setError(reason instanceof Error ? reason.message : "Profile unavailable.");
        }
      });
    getSavedPlans(controller.signal)
      .then(setPlans)
      .catch((reason: unknown) => {
        if (!controller.signal.aborted) {
          setPlansError(
            reason instanceof Error ? reason.message : "Saved plans unavailable.",
          );
        }
      });
    return () => controller.abort();
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      const updated = await updateProfile(profileInputFromForm(event.currentTarget));
      setProfile(updated);
      setMessage("Profile saved. New conversations will use these confirmed values.");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Profile update failed safely.");
    } finally {
      setSaving(false);
    }
  }

  async function logout() {
    await signOut();
    clearTier0Session();
    router.push("/signin");
  }

  if (!profile) {
    return (
      <section className="page account-page">
        <h1>Your profile</h1>
        <p role={error ? "alert" : undefined}>{error || "Loading saved farm details…"}</p>
      </section>
    );
  }

  return (
    <section className="page account-page">
      <header className="page-header">
        <p className="eyebrow">Saved farmer memory</p>
        <h1>Your profile.</h1>
        <p>
          {profile.mobile_operator === "robi" ? "Robi" : "Airtel"} account{" "}
          {profile.phone_e164}. Only you can view and update these details.
        </p>
      </header>
      <form className="account-form" onSubmit={submit}>
        <ProfileFields initial={profile} />
        {error ? <p className="form-error" role="alert">{error}</p> : null}
        {message ? <p className="form-success" role="status">{message}</p> : null}
        <div className="account-form__actions">
          <button className="primary-button" disabled={saving} type="submit">
            {saving ? "Saving…" : "Save profile"}
          </button>
          <button className="secondary-button" onClick={logout} type="button">
            Sign out
          </button>
        </div>
      </form>
      {plansError ? <p className="form-error" role="alert">{plansError}</p> : null}
      <SavedPlans plans={plans} />
    </section>
  );
}
