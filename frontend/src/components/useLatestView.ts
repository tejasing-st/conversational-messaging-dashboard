/**
 * Shared loader for pages that fetch one view, with loading, error and stale-answer handling
 * (same behaviour as the Campaign spend page). Every page counts the latest version of each
 * call; the "Count calls by" switch was removed on 2026-12-30.
 */
import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError } from "../api/client";

/** State and actions returned by useLatestView. */
export interface LatestView<T> {
  /**
   * The loaded view. Null while the first load is in flight and after an error. A reload keeps
   * the current view on screen until the new one arrives.
   */
  view: T | null;
  /** The last error, if any. */
  error: ApiError | null;
  /** True while a request is in flight. */
  loading: boolean;
  /**
   * Load again ("Try again", or a refresh after an action). Keeps the current view while
   * loading, so components inside it keep their state.
   */
  reload: () => void;
}

/**
 * Fetch a view; fetch again whenever the fetcher changes (for example a new filter).
 * @param fetcher - Function that fetches the view. Wrap it in useCallback.
 * @returns State and actions.
 */
export function useLatestView<T>(fetcher: () => Promise<T>): LatestView<T> {
  const [view, setView] = useState<T | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(true);
  // Counts requests so an older answer that arrives late cannot overwrite a newer one.
  const latestRequest = useRef(0);

  const load = useCallback(async (keepView = false) => {
    const request = ++latestRequest.current;
    setLoading(true);
    setError(null);
    // A new fetcher (new filter) clears the old view so its numbers never show. A reload keeps
    // it: clearing would unmount what is inside it (for example the AI judge panel and its
    // "Run cost" line).
    if (!keepView) setView(null);
    try {
      const result = await fetcher();
      if (request === latestRequest.current) setView(result);
    } catch (caught) {
      if (request === latestRequest.current) {
        setView(null);
        setError(caught instanceof ApiError ? caught : new ApiError(0, String(caught)));
      }
    } finally {
      if (request === latestRequest.current) setLoading(false);
    }
  }, [fetcher]);

  useEffect(() => {
    void load();
  }, [load]);

  return { view, error, loading, reload: () => void load(true) };
}
