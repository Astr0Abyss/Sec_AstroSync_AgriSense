"use client";

import Image from "next/image";
import Link from "next/link";
import {
  useEffect,
  useRef,
  useState,
  useSyncExternalStore,
  type ChangeEvent,
} from "react";

import {
  hasAccountSession,
  subscribeToAuthSession,
} from "@/lib/auth-session";
import {
  screenLeafImage,
  type DiseaseScreeningResult,
} from "@/lib/disease-api";

const acceptedTypes = new Set(["image/jpeg", "image/png", "image/webp"]);
const maxImageBytes = 10 * 1024 * 1024;

export function DiseaseChecker({
  conversationId,
  crop,
  planId,
}: {
  conversationId?: string;
  crop?: string;
  planId?: string;
}) {
  const hasSession = useSyncExternalStore(
    subscribeToAuthSession,
    hasAccountSession,
    () => false,
  );
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState("");
  const [result, setResult] = useState<DiseaseScreeningResult | null>(null);
  const [error, setError] = useState("");
  const [analyzing, setAnalyzing] = useState(false);
  const request = useRef<AbortController | null>(null);

  useEffect(
    () => () => {
      request.current?.abort();
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    },
    [previewUrl],
  );

  function selectImage(event: ChangeEvent<HTMLInputElement>) {
    const selected = event.target.files?.[0];
    if (!selected) return;
    if (!acceptedTypes.has(selected.type)) {
      setError("Please select a JPG, PNG, or WEBP leaf image.");
      return;
    }
    if (selected.size > maxImageBytes) {
      setError("Please select an image smaller than 10 MB.");
      return;
    }
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setFile(selected);
    setPreviewUrl(URL.createObjectURL(selected));
    setResult(null);
    setError("");
  }

  async function analyze() {
    if (!file || analyzing) return;
    request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    setAnalyzing(true);
    setError("");
    try {
      const screening = await screenLeafImage(
        file,
        { planId, conversationId },
        controller.signal,
      );
      if (!controller.signal.aborted) setResult(screening);
    } catch (caught) {
      if (!controller.signal.aborted) {
        setError(
          caught instanceof Error ? caught.message : "The leaf image could not be analyzed.",
        );
      }
    } finally {
      if (!controller.signal.aborted) setAnalyzing(false);
      if (request.current === controller) request.current = null;
    }
  }

  function reset() {
    request.current?.abort();
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setFile(null);
    setPreviewUrl("");
    setResult(null);
    setError("");
    setAnalyzing(false);
  }

  if (!hasSession) {
    return (
      <section className="section-card" aria-labelledby="disease-signin-heading">
        <p className="eyebrow">Verified farmer access</p>
        <h1 id="disease-signin-heading">Sign in before screening a leaf image.</h1>
        <p>
          CropCare compares the image with a completed or saved farm plan, so an
          authenticated farmer session is required.
        </p>
        <div className="disease-chat__controls">
          <Link className="primary-button" href="/signin">Sign in</Link>
          <Link className="secondary-button" href="/signup">Create account</Link>
        </div>
      </section>
    );
  }

  return (
    <div className="disease-chat">
      <section className="section-card disease-chat__conversation" aria-labelledby="disease-heading">
        <div className="section-card__heading">
          <div>
            <p className="eyebrow">CropCare image screening</p>
            <h1 id="disease-heading">Plant disease detection</h1>
          </div>
          <span className="stream-status stream-status--completed">16 trained classes</span>
        </div>
        <article className="message message--advisor">
          <strong>CropCare</strong>
          <p>
            Upload one clear, well-lit leaf photo. I can screen supported apple, corn,
            grape, potato, rice, strawberry, tomato, and wheat conditions.
            {crop ? ` Your saved plan is for ${crop}.` : ""}
          </p>
        </article>
        {previewUrl ? (
          <div className="disease-chat__preview">
            <Image
              alt="Selected crop leaf"
              height={420}
              src={previewUrl}
              unoptimized
              width={640}
            />
          </div>
        ) : null}
        {result ? (
          <article className="message message--advisor disease-result">
            <strong>{result.top_prediction.display_name}</strong>
            <p>{result.reply}</p>
            <dl>
              <div><dt>Confidence</dt><dd>{result.top_prediction.confidence_percent}%</dd></div>
              <div><dt>Screening level</dt><dd>{result.severity}</dd></div>
              <div><dt>Image retained</dt><dd>No</dd></div>
            </dl>
            <p><strong>Recommended next step:</strong> {result.recommended_action}</p>
            <p className="disease-result__safety">{result.safety_note}</p>
          </article>
        ) : null}
        {error ? <p className="runtime-error" role="alert">{error}</p> : null}
        <div className="disease-chat__controls">
          <label className="secondary-button">
            Choose leaf image
            <input
              accept="image/jpeg,image/png,image/webp"
              className="sr-only"
              onChange={selectImage}
              type="file"
            />
          </label>
          <button
            className="primary-button"
            disabled={!file || analyzing}
            onClick={() => void analyze()}
            type="button"
          >
            {analyzing ? "Analyzing leaf…" : "Analyze leaf"}
          </button>
          {file ? (
            <button className="secondary-button" onClick={reset} type="button">
              Use another photo
            </button>
          ) : null}
        </div>
        <p className="disease-chat__privacy">
          The image is uploaded securely for inference, discarded immediately, and never
          saved to the farmer profile.
        </p>
      </section>
      <Link className="secondary-button" href={planId ? `/plans/${planId}` : "/profile"}>
        Return to saved plan
      </Link>
    </div>
  );
}
