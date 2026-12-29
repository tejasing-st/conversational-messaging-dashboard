/**
 * Loading and error states shared by the spec 3 pages (FR-231).
 */
import type { ApiError } from "../api/client";

/** Props for the page states. */
interface PageStatesProps {
  /** True while loading. */
  loading: boolean;
  /** The error, if any. */
  error: ApiError | null;
  /** Called by "Try again". */
  onRetry: () => void;
}

/**
 * "Loading…" or the error message with "Try again" when the data can't be reached.
 * @param props - Loading flag, error and retry handler.
 * @returns The state, or nothing.
 */
export default function PageStates({ loading, error, onRetry }: PageStatesProps) {
  return (
    <>
      {loading && <p>Loading…</p>}
      {error && (
        <div role="alert" style={{ color: "#a40000" }}>
          <p>{error.message}</p>
          {error.isUnavailable && (
            <button type="button" onClick={onRetry}>
              Try again
            </button>
          )}
        </div>
      )}
    </>
  );
}
