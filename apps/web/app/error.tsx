"use client";

export default function ErrorPage({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <div className="page route-error">
      <span aria-hidden="true">!</span>
      <p className="eyebrow">Page error</p>
      <h1>We could not open this view.</h1>
      <p>
        Your farm information has not been changed. Try loading the screen
        again.
      </p>
      {error.digest ? <code>Reference: {error.digest}</code> : null}
      <button className="primary-button" onClick={reset} type="button">
        Try again
      </button>
    </div>
  );
}
