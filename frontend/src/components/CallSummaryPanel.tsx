/**
 * "Summarise this call" panel for Call history (spec 4 F12, FR-318 to FR-320, FR-325).
 *
 * Shown only for calls with conversation data. The AI service reads the call itself and sends
 * Claude only the transcript, steps, objection flag, outcome, duration and agent type.
 */
import { useCallback, useEffect, useState } from "react";

import { ApiError, apiPost, getAiStatus } from "../api/client";
import type { components } from "../api/types";
import AiLabel from "./AiLabel";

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

  useEffect(() => {
    getAiStatus().then(setStatus).catch(() => setStatus(null));
  }, []);

  const run = useCallback(() => {
    setBusy(true);
    setError(null);
    setSummary(null);
    apiPost<CallSummary>("/api/ai/call-summaries", { call_id: callId })
      .then(setSummary)
      .catch((err: ApiError) => setError(err))
      .finally(() => setBusy(false));
  }, [callId]);

  const blocked = status && !status.ai_enabled ? SUMMARIES_OFF : status?.cap_reached ? SUMMARIES_CAP : null;
  return (
    <section aria-label="AI summary" style={{ border: "1px solid var(--line)", borderRadius: 8, padding: 12, marginTop: 16 }}>
      <h3 style={{ marginTop: 0 }}>AI summary</h3>
      {blocked ? <p>{blocked}</p> : (
        <button type="button" className="primary" onClick={run} disabled={busy || !status}>Summarise this call</button>
      )}
      {busy && <p>Summarising…</p>}
      {error && (
        <div role="alert" style={{ color: "#a40000" }}>
          <p>{error.message}</p>
          {error.isUnavailable && <button type="button" onClick={run}>Try again</button>}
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
