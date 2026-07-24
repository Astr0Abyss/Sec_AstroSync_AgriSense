import Link from "next/link";

export default function NotFound() {
  return (
    <div className="page route-error">
      <span aria-hidden="true">404</span>
      <p className="eyebrow">Page not found</p>
      <h1>This farm view does not exist.</h1>
      <p>Return to the Tier 0 workspace and continue from a known step.</p>
      <Link className="primary-button" href="/">
        Back to overview
      </Link>
    </div>
  );
}
