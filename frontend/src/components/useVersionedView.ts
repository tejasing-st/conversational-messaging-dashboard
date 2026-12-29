/**
 * Shared loader for pages that fetch one view per version mode, with loading, error and
 * stale-answer handling (same behaviour as the Spend page).
 */
import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError } from "../api/client";
import type { VersionMode } from "./VersionToggle";

/** State and actions returned by useVersionedView. */
export interface VersionedView<T> {
  /** The active version mode. */
  mode: VersionMode;
  /** Change the version mode (reloads). */
  setMode: (mode: VersionMode) => void;
  /**
   * The loaded view. Null while the first load or a mode change is in flight, and after an
   * error. A reload keeps the current view on screen until the new one arrives.
   */
  view: T | null;
  /** The last error, if any. */
  error: ApiError | null;
  /** True while a request is in flight. */
  loading: boolean;
  /**
   * Load again with the current mode ("Try again", or a refresh after an action). Keeps the
   * current view while loading, so components inside it keep their state.
   */
  reload: () => void;
}

/**
 * Fetch a view for the chosen version mode, opening on latest (FR-230).
 * @param fetcher - Function that fetches the view for a mode.
 * @returns State and actions.
 */
export function useVersionedView<T>(fetcher: (mode: VersionMode) => Promise<T>): VersionedView<T> {
  const [mode, setMode] = useState<VersionMode>("latest");
  const [view, setView] = useState<T | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(true);
  // Counts requests so an older answer that arrives late cannot overwrite a newer one.
  const latestRequest = useRef(0);

  const load = useCallback(async (versionMode: VersionMode, keepView = false) => {
    const request = ++latestRequest.current;
    setLoading(true);
    setError(null);
    // A mode change clears the old view so numbers from the other mode never show. A reload of
    // the same mode keeps it: clearing would unmount what is inside it (for example the AI
    // judge panel and its "Run cost" line).
    if (!keepView) setView(null);
    try {
      const result = await fetcher(versionMode);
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
    void load(mode);
  }, [load, mode]);

  return { mode, setMode, view, error, loading, reload: () => void load(mode, true) };
}
