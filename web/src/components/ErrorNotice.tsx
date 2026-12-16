import { describeError } from "../api/errors";

/**
 * A failed call, said once the same way on every screen: the text, the request id to quote
 * to the owner as a reference, and a Retry when the caller can repeat the call.
 */
export function ErrorNotice({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const { message, requestId } = describeError(error);
  return (
    <div role="alert" className="notice">
      <p>{message}</p>
      {requestId && (
        <p>
          Reference: <code>{requestId}</code>
        </p>
      )}
      {onRetry && (
        <button type="button" onClick={onRetry}>
          Retry
        </button>
      )}
    </div>
  );
}
