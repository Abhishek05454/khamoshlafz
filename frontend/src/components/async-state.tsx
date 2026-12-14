export function LoadingState({ label = "Gathering words" }: { label?: string }) {
  return (
    <div className="loading-stack" role="status" aria-live="polite">
      <span className="loading-rule" />
      <span className="sr-only">{label}</span>
      <div className="skeleton-line skeleton-short" />
      <div className="skeleton-line" />
      <div className="skeleton-line skeleton-mid" />
    </div>
  );
}

export function EmptyState({
  title = "Nothing here just yet",
  message = "Come back when a few more words have found their way here.",
}: {
  title?: string;
  message?: string;
}) {
  return (
    <div className="quiet-state">
      <span className="state-mark" aria-hidden="true">∴</span>
      <h2>{title}</h2>
      <p>{message}</p>
    </div>
  );
}

export function ErrorState({
  message = "Please check your connection and try again.",
  onRetry,
}: {
  message?: string;
  onRetry?: () => void;
}) {
  return (
    <div className="quiet-state error-state" role="alert">
      <span className="state-mark" aria-hidden="true">!</span>
      <h2>The page could not be reached</h2>
      <p>{message}</p>
      {onRetry ? (
        <button className="text-button" onClick={onRetry} type="button">Try again</button>
      ) : null}
    </div>
  );
}
