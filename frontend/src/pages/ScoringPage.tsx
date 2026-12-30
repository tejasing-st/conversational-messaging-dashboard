/**
 * Scoring page (spec 3, FR-215 to FR-223).
 *
 * Shows rule bands (Good / OK / Poor / No conversation data) for all, human, AI and untyped
 * agents, the band rules in plain words, and the optional AI judge: spend so far, a button to
 * score a sample, agreement with the rules, disagreements and failures. Every number comes from
 * the gateway; the page works without AI.
 */
import { useCallback, useEffect, useState } from "react";

import { ApiError, getAiStatus, getScoring, runJudge } from "../api/client";
import type { components } from "../api/types";
import { CONFIDENCE_EXPLANATION } from "../components/ConfidenceBadge";
import PageStates from "../components/PageStates";
import RateCell from "../components/RateCell";
import { useVersionedView } from "../components/useVersionedView";
import VersionToggle from "../components/VersionToggle";
import PageHeader from "../components/PageHeader";
import AiTakeaways from "../components/AiTakeaways";
import { formatCount, formatMoney } from "../format";

type ScoringView = components["schemas"]["ScoringView"];
type JudgeSection = components["schemas"]["JudgeSection"];
type AiStatus = components["schemas"]["AiStatus"];
type JudgeRunResult = components["schemas"]["JudgeRunResult"];

/** Band columns in display order. */
const BANDS = [
  { key: "good", label: "Good" },
  { key: "ok", label: "OK" },
  { key: "poor", label: "Poor" },
  { key: "no_conversation", label: "No conversation data" },
] as const;

/**
 * Scoring page: bands for the chosen version mode plus the AI judge section.
 * @returns The page.
 */
export default function ScoringPage() {
  const { mode, setMode, view, error, loading, reload } = useVersionedView(getScoring);
  const [aiStatus, setAiStatus] = useState<AiStatus | null>(null);
  const [aiError, setAiError] = useState<ApiError | null>(null);

  const loadStatus = useCallback(async () => {
    setAiError(null);
    try {
      setAiStatus(await getAiStatus());
    } catch (caught) {
      setAiStatus(null);
      setAiError(caught instanceof ApiError ? caught : new ApiError(0, String(caught)));
    }
  }, []);

  useEffect(() => {
    void loadStatus();
  }, [loadStatus]);

  const refreshAll = useCallback(() => {
    reload();
    void loadStatus();
  }, [reload, loadStatus]);

  return (
    <div>
      <PageHeader title="Call quality">
        <div className="header-controls">
          <VersionToggle value={mode} onChange={setMode} />
          <AiTakeaways page="scoring" versionMode={mode} available={!loading && !error && !!view?.has_data} />
        </div>
      </PageHeader>
      <PageStates loading={loading} error={error} onRetry={reload} />
      {!loading && !error && view && !view.has_data && <p>{view.empty_message}</p>}
      {!loading && !error && view?.has_data && <BandsSection view={view} />}
      {view && (
        <JudgePanel judge={view.judge} status={aiStatus} statusError={aiError} onChanged={refreshAll} />
      )}
    </div>
  );
}

/**
 * Rules, band table and Not answered count (FR-216, FR-217).
 * @param props - The scoring view.
 * @returns The section.
 */
function BandsSection({ view }: { view: ScoringView }) {
  const all = view.summaries.find((s) => s.not_answered !== null && s.not_answered !== undefined);
  return (
    <>
      <section style={{ background: "#f6f7f9", borderRadius: 8, padding: 12, marginBottom: 16 }}>
        <h3 style={{ marginTop: 0 }}>How calls are scored</h3>
        <p style={{ margin: 0 }}>{view.rules_text}</p>
      </section>
      {!view.conversations_loaded && (
        <p style={{ background: "#fef3c7", padding: 8, borderRadius: 4 }}>
          Upload a conversations file to score calls.
        </p>
      )}
      <p style={{ color: "#555" }}>{view.caption}</p>
      <p style={{ color: "#555", fontSize: 13 }}>{CONFIDENCE_EXPLANATION}</p>
      <section style={{ overflowX: "auto", marginBottom: 8 }}>
        <h3 id="bands-table">Score bands</h3>
        <table aria-labelledby="bands-table" style={tableStyle}>
          <thead>
            <tr>
              {["Agents", "Answered calls", ...BANDS.map((b) => b.label)].map((h) => (
                <th key={h} style={cellStyle}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {view.summaries.map((s) => (
              <tr key={s.label}>
                <td style={cellStyle}>{s.label}</td>
                <td style={cellStyle}>{formatCount(s.answered)}</td>
                {BANDS.map((b) => (
                  <td key={b.key} style={cellStyle}><RateCell value={s[b.key]} /></td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      {all && <p>{`Not answered: ${formatCount(all.not_answered ?? 0)} calls`}</p>}
    </>
  );
}

/** Props for the AI judge panel. */
interface JudgePanelProps {
  /** Judge section from the scoring response. */
  judge: JudgeSection;
  /** AI status, or null when it could not be read. */
  status: AiStatus | null;
  /** Error reading the AI status, if any. */
  statusError: ApiError | null;
  /** Reload the scoring view and AI status (after a run or "Try again"). */
  onChanged: () => void;
}

/**
 * The AI judge section (FR-218 to FR-223).
 * @param props - Judge section, AI status and reload handler.
 * @returns The section.
 */
function JudgePanel({ judge, status, statusError, onChanged }: JudgePanelProps) {
  const [running, setRunning] = useState(false);
  const [runResult, setRunResult] = useState<JudgeRunResult | null>(null);
  const [runError, setRunError] = useState<ApiError | null>(null);

  const run = async () => {
    setRunning(true);
    setRunError(null);
    try {
      setRunResult(await runJudge());
      onChanged();
    } catch (caught) {
      setRunError(caught instanceof ApiError ? caught : new ApiError(0, String(caught)));
    } finally {
      setRunning(false);
    }
  };

  const aiOn = status?.ai_enabled === true;
  return (
    <section aria-labelledby="judge-heading" style={{ borderTop: "1px solid var(--line)", marginTop: 24, paddingTop: 8 }}>
      <h3 id="judge-heading">AI judge</h3>
      <p style={{ color: "#555" }}>{judge.note}</p>
      {statusError && (
        <div role="alert" style={{ color: "#a40000" }}>
          <p>{statusError.message}</p>
          <button type="button" onClick={onChanged}>Try again</button>
        </div>
      )}
      {status && (
        <p style={{ fontWeight: 600 }}>
          {`AI judge spend: ${formatMoney(status.judge_spend_usd)} of ${formatLimit(status.judge_limit_usd)}`}
        </p>
      )}
      {status?.message && <p>{status.message}</p>}
      {!statusError && !aiOn && !status?.message && judge.message && <p>{judge.message}</p>}
      {aiOn && !judge.available && judge.message && <p>{judge.message}</p>}
      {aiOn && (
        <button type="button" className="primary" onClick={() => void run()} disabled={running || status.limit_reached}>
          Score a sample with AI
        </button>
      )}
      {running && <p>Scoring calls with AI… this can take up to 3 minutes.</p>}
      {runError && (
        <div role="alert" style={{ color: "#a40000" }}>
          <p>{runError.message}</p>
          {runError.isUnavailable && <button type="button" onClick={() => void run()}>Try again</button>}
        </div>
      )}
      {runResult && (
        <p>
          {`Scored ${formatCount(runResult.scored_now)} calls this run (${formatCount(runResult.skipped_cached)} already scored, ${formatCount(runResult.failed_now)} could not be scored). `}
          <span>{`Run cost: ${formatMoney(runResult.run_cost_usd)}`}</span>
        </p>
      )}
      {runResult?.message && <p>{runResult.message}</p>}
      {judge.available && judge.has_run && <JudgeResults judge={judge} />}
    </section>
  );
}

/**
 * Agreement, disagreements and failures from the last runs (FR-219).
 * @param props - The judge section.
 * @returns The results.
 */
function JudgeResults({ judge }: { judge: JudgeSection }) {
  const disagreements = judge.disagreements ?? [];
  const failures = judge.failures ?? [];
  return (
    <>
      <p>{`Calls in the sample: ${formatCount(judge.sample_size)} · scored by AI: ${formatCount(judge.scored)} · AI could not score: ${formatCount(judge.failed)}`}</p>
      {judge.agreement && (
        <div style={{ marginBottom: 12 }}>
          <strong>Agreement with the rules: </strong>
          <RateCell value={judge.agreement} detailed />
        </div>
      )}
      {disagreements.length > 0 && (
        <section style={{ overflowX: "auto", marginBottom: 12 }}>
          <h4 id="disagreements-table">Disagreements</h4>
          <table aria-labelledby="disagreements-table" style={tableStyle}>
            <thead>
              <tr>{["Call", "Rule band", "AI band", "AI reason"].map((h) => <th key={h} style={cellStyle}>{h}</th>)}</tr>
            </thead>
            <tbody>
              {disagreements.map((d) => (
                <tr key={d.call_id}>
                  <td style={cellStyle}>{d.call_id}</td>
                  <td style={cellStyle}>{d.rule_band}</td>
                  <td style={cellStyle}>{d.judge_band}</td>
                  <td style={cellStyle}>{d.reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
      {failures.length > 0 && (
        <section>
          <h4>Calls the AI could not score</h4>
          <ul>
            {failures.map((f) => (
              <li key={f.call_id}>{f.call_id}: <span>{f.reason}</span></li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}

/**
 * Format the judge limit without cents when whole, e.g. "$15".
 * @param value - Limit in dollars.
 * @returns The formatted limit.
 */
function formatLimit(value: number): string {
  return Number.isInteger(value) ? `$${value}` : formatMoney(value);
}

const tableStyle = { borderCollapse: "collapse", width: "100%" } as const;
const cellStyle = {
  borderBottom: "1px solid #eee",
  padding: "4px 8px",
  textAlign: "left",
  verticalAlign: "top",
} as const;
