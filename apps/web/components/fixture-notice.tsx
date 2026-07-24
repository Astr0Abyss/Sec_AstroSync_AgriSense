export function FixtureNotice({ children }: { children: string }) {
  return (
    <div className="fixture-notice" role="note">
      <span aria-hidden="true">◇</span>
      <p>
        <strong>Interface fixture</strong>
        {children}
      </p>
    </div>
  );
}
