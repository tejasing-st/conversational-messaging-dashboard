/**
 * "Summarise this call" panel for Call history (spec 4 F12, FR-318 to FR-320, FR-325).
 *
 * Shown only for calls with conversation data. The AI service reads the call itself and sends
 * Claude only the transcript, steps, objection flag, outcome, duration and agent type.
 *
 * At the $250 cap the panel asks for the summary straight away: a saved one costs nothing and is
 * shown under the cap message; with nothing saved the service refuses (409) and only the cap
 * message shows. When the AI status can't be loaded, the panel says so with "Try again".
 */
import { useCallback, useEffect, useState } from "react";

import { ApiError, apiPost, getAiStatus } from "../api/client";
import type { components } from "../api/types";
import AiLabel from "./AiLabel";
import PageStates from "./PageStates";

type CallSummary = components["schemas"]["CallSummary"];
type AiStatus = components["schemas"]["AiStatus"];

/** Shown in place of the button when no key is set. */
export const SUMMARIES_OFF = "AI summaries are off. Add a Claude key to turn them on.";
/** Shown in place of the button when the $250 cap is reached. */
export const SUMMARIES_CAP = "AI spend has reached the $250 cap. Nothing else will be sent.";

/**
 * The summary button and result for one call.
 * @param props - The call ID.
 * @returns The panel.
 */
export default function CallSummaryPanel({ callId }: { callId: string }) {
  const [status, setStatus] = useState<AiStatus | null>(null);
  const [summary, setSummary] = useState<CallSummary | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const [statusError, setStatusError] = useState<ApiError | null>(null);

  /** Load the AI status; a failure shows "can't reach" with "Try again". */
  const loadStatus = useCallback(() => {
    setStatusError(null);
    getAiStatus()
      .then(setStatus)
      .catch((err: ApiError) => { setStatus(null); setStatusError(err); });
  }, []);

  useEffect(loadStatus, [loadStatus]);

  const run = useCallback(() => {
    setBusy(true);
    setError(null);
    setSummary(null);
    apiPost<CallSummary>("/api/ai/call-summaries", { call_id: callId })
      .then(setSummary)
      .catch((err: ApiError) => setError(err))
      .finally(() => setBusy(false));
  }, [callId]);

  const atCap = Boolean(status?.ai_enabled && status.cap_reached);

  // At the cap, fetch the saved summary once: it costs nothing, and the service refuses (409)
  // when there is none, so nothing is ever sent to Claude.
  useEffect(() => {
    if (atCap) run();
  }, [atCap, run]);

  const blocked = status && !status.ai_enabled ? SUMMARIES_OFF : atCap ? SUMMARIES_CAP : null;
  // At the cap a refusal just means "no saved summary"; the cap message already says why.
  const shownError = atCap && error?.status === 409 ? null : error;
  return (
    <section aria-label="AI summary" style={{ border: "1px solid var(--line)", borderRadius: 8, padding: 12, marginTop: 16 }}>
      <h3 style={{ marginTop: 0 }}>AI summary</h3>
      {statusError && <PageStates loading={false} error={statusError} onRetry={loadStatus} />}
      {blocked ? <p>{blocked}</p> : (
        <button type="button" className="primary" onClick={run} disabled={busy || !status}>Summarise this call</button>
      )}
      {busy && <p>Summarising…</p>}
      {shownError && (
        <div role="alert" style={{ color: "#a40000" }}>
          <p>{shownError.message}</p>
          {shownError.isUnavailable && <button type="button" onClick={run}>Try again</button>}
        </div>
      )}
      {summary && (
        <div>
          <p>{summary.summary}<AiLabel /></p>
          <h4 style={{ marginBottom: 4 }}>What went well</h4>
          <ul style={{ marginTop: 0 }}>{summary.went_well.map((item) => <li key={item}>{item}</li>)}</ul>
          <h4 style={{ marginBottom: 4 }}>What could be better</h4>
          <ul style={{ marginTop: 0 }}>{summary.could_be_better.map((item) => <li key={item}>{item}</li>)}</ul>
          {summary.cached && <p style={{ color: "#555", fontSize: 13 }}>Saved summary for this version (no new AI cost).</p>}
        </div>
      )}
    </section>
  );
}
