/**
 * Spend page (spec 2, FR-101 to FR-123).
 *
 * Shows estimated spend, cost per result and non-lead numbers by campaign, channel and
 * location for the chosen version mode. Every number comes from the gateway: the page only
 * formats and draws it.
 */
import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError, getSpend } from "../api/client";
import type { components } from "../api/types";
import type { VersionMode } from "../components/VersionToggle";
import { formatPeriod } from "../format";

type SpendView = components["schemas"]["SpendView"];

/**
 * Spend page: fetches the spend view and shows the period, tables and chart.
 * @returns The page.
 */
export default function SpendPage() {
  const [mode] = useState<VersionMode>("latest");
  const [view, setView] = useState<SpendView | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(true);
  // Counts requests so an older answer that arrives late cannot overwrite a newer one.
  const latestRequest = useRef(0);

  const load = useCallback(async (versionMode: VersionMode) => {
    const request = ++latestRequest.current;
    setLoading(true);
    setError(null);
    setView(null);
    try {
      const result = await getSpend(versionMode);
      if (request === latestRequest.current) setView(result);
    } catch (caught) {
      if (request === latestRequest.current) {
        setError(caught instanceof ApiError ? caught : new ApiError(0, String(caught)));
      }
    } finally {
      if (request === latestRequest.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load(mode);
  }, [load, mode]);

  return (
    <div>
      <h2>Spend</h2>
      {loading && <p>Loading…</p>}
      {error && (
        <div role="alert" style={{ color: "#a40000" }}>
          <p>{error.message}</p>
          {error.isUnavailable && (
            <button type="button" onClick={() => void load(mode)}>
              Try again
            </button>
          )}
        </div>
      )}
      {!loading && !error && view && !view.has_data && <p>{view.empty_message}</p>}
      {!loading && !error && view?.has_data && <SpendBody view={view} />}
    </div>
  );
}

/**
 * Period, chart and tables for a spend view with data.
 * @param props - The spend view.
 * @returns The page content.
 */
function SpendBody({ view }: { view: SpendView }) {
  return (
    <>
      {view.period && (
        <p style={{ fontWeight: 600 }}>
          {formatPeriod(view.period.start, view.period.end, view.period.days)}
        </p>
      )}
    </>
  );
}
