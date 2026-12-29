/**
 * "Get AI takeaways" panel for the Dashboard and Spend pages (spec 4 F12, FR-314 to FR-317).
 *
 * The UI sends only the page name and version mode; the AI service fetches the page's figures
 * itself and checks every figure the AI cites. Shows 3 to 5 takeaways, each with its next step
 * and the figures it is based on, under the AI-written label.
 */
import { useCallback, useEffect, useState } from "react";

import { ApiError, apiPost, getAiStatus } from "../api/client";
import type { components } from "../api/types";
import AiLabel from "./AiLabel";
import type { VersionMode } from "./VersionToggle";

type TakeawaysResult = components["schemas"]["TakeawaysResult"];
type AiStatus = components["schemas"]["AiStatus"];

/** Shown in place of the button when no key is set. */
export const TAKEAWAYS_OFF = "AI takeaways are off. Add a Claude key to turn them on.";
/** Shown in place of the button when the $250 cap is reached. */
export const TAKEAWAYS_CAP = "AI spend has reached the $250 cap. Nothing else will be sent.";

/** Props for the panel. */
interface AiTakeawaysProps {
  /** Which page the takeaways are for. */
  page: "dashboard" | "spend";
  /** The page's version mode, sent with the request. */
  versionMode: VersionMode;
}

/**
 * The takeaways button and its result.
 * @param props - Page and version mode.
 * @returns The panel.
 */
export default function AiTakeaways({ page, versionMode }: AiTakeawaysProps) {
  const [status, setStatus] = useState<AiStatus | null>(null);
  const [result, setResult] = useState<TakeawaysResult | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    getAiStatus().then(setStatus).catch(() => setStatus(null));
  }, []);

  // A new version mode means different figures: clear the old takeaways.
  useEffect(() => {
    setResult(null);
    setError(null);
  }, [versionMode, page]);

  const run = useCallback(() => {
    setBusy(true);
    setError(null);
    setResult(null);
    apiPost<TakeawaysResult>("/api/ai/takeaways", { page, version_mode: versionMode })
      .then(setResult)
      .catch((err: ApiError) => setError(err))
      .finally(() => setBusy(false));
  }, [page, versionMode]);

  const blocked = status && !status.ai_enabled ? TAKEAWAYS_OFF : status?.cap_reached ? TAKEAWAYS_CAP : null;
  return (
    <section aria-label="AI takeaways panel" style={{ border: "1px solid var(--line)", borderRadius: 8, padding: 12, marginBottom: 16 }}>
      <h3 style={{ marginTop: 0 }}>AI takeaways</h3>
      {blocked ? <p>{blocked}</p> : (
        <button type="button" className="primary" onClick={run} disabled={busy || !status}>Get AI takeaways</button>
      )}
      {busy && <p>Writing takeaways…</p>}
      {error && (
        <div role="alert" style={{ color: "#a40000" }}>
          <p>{error.message}</p>
          {error.isUnavailable && <button type="button" onClick={run}>Try again</button>}
        </div>
      )}
      {result && result.status !== "ok" && <p>{result.message}</p>}
      {result && result.status === "ok" && (
        <>
          <p style={{ color: "#555", fontSize: 13 }}>
            Written by AI from this page's figures; every figure was checked against the page.
            <AiLabel />
            {result.cached && " Saved takeaways for this data (no new AI cost)."}
          </p>
          <ul aria-label="AI takeaways">
            {result.takeaways?.map((t) => (
              <li key={t.statement} style={{ marginBottom: 8 }}>
                <div style={{ fontWeight: 600 }}>{t.statement}</div>
                <div>{`Next step: ${t.next_step}`}</div>
                <div style={{ color: "#555", fontSize: 12 }}>
                  {t.figures.map((f) => <span key={f.label} style={{ marginRight: 12 }}>{`${f.label}: ${f.shown_value}`}</span>)}
                </div>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
