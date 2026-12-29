/**
 * Call History page (spec US4, FR-019, FR-020c).
 *
 * The marketer types a call ID and sees every version of that call in update-time order, with
 * the fields that changed from the previous version highlighted. Field labels, values and the
 * list of changed fields all come display-ready from the gateway; this page only renders them.
 * Calls with conversation data also offer an AI summary (spec 4 F12).
 */
import { useState, type FormEvent } from "react";

import { ApiError, apiGet } from "../api/client";
import type { components } from "../api/types";
import CallSummaryPanel from "../components/CallSummaryPanel";
import { formatDateTime } from "../format";

type CallHistory = components["schemas"]["CallHistory"];
type CallVersionView = components["schemas"]["CallVersionView"];

/** Background colour for changed fields. */
const CHANGED_BACKGROUND = "#fff4c2";

/**
 * Call History page: ID search plus the version list.
 * @returns The page.
 */
export default function CallHistoryPage() {
  const [input, setInput] = useState("");
  const [history, setHistory] = useState<CallHistory | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(false);
  const [lastId, setLastId] = useState("");

  /**
   * Fetch the history of one call.
   * @param callId - The trimmed call ID.
   */
  async function load(callId: string) {
    setLastId(callId);
    setLoading(true);
    setError(null);
    setHistory(null);
    try {
      setHistory(await apiGet<CallHistory>(`/api/calls/${encodeURIComponent(callId)}/history`));
    } catch (caught) {
      setError(caught instanceof ApiError ? caught : new ApiError(0, String(caught)));
    } finally {
      setLoading(false);
    }
  }

  /**
   * Start a search from the form.
   * @param event - The form submit event.
   */
  function onSubmit(event: FormEvent) {
    event.preventDefault();
    const callId = input.trim();
    if (callId) void load(callId);
  }

  return (
    <div>
      <h2>Call history</h2>
      <p>Type a call ID to see every version of that call and what changed between versions.</p>
      <form onSubmit={onSubmit} style={{ display: "flex", gap: 8, alignItems: "center" }}>
        <label htmlFor="call-id">Call ID</label>
        <input
          id="call-id"
          value={input}
          onChange={(event) => setInput(event.target.value)}
          placeholder="e.g. c_000113"
        />
        <button type="submit" className="primary" disabled={!input.trim() || loading}>
          Show history
        </button>
      </form>

      {loading && <p>Loading…</p>}
      {error && (
        <div role="alert" style={{ color: "#a40000", marginTop: 12 }}>
          <p>{error.message}</p>
          {error.isUnavailable && (
            <button type="button" onClick={() => void load(lastId)}>
              Try again
            </button>
          )}
        </div>
      )}
      {history && <HistoryList history={history} />}
      {history && history.versions.length > 0 && (history.has_conversation
        ? <CallSummaryPanel key={history.call_id} callId={history.call_id} />
        : <p style={{ marginTop: 16 }}>No conversation data for this call.</p>)}
    </div>
  );
}

/**
 * All versions of a call, oldest first.
 * @param props - The call history from the gateway.
 * @returns The list of version cards.
 */
function HistoryList({ history }: { history: CallHistory }) {
  const count = history.versions.length;
  return (
    <div style={{ marginTop: 16 }}>
      <p>
        {count} {count === 1 ? "version" : "versions"} of call {history.call_id}
      </p>
      {history.versions.map((version, index) => (
        <VersionCard
          key={version.updated_at}
          version={version}
          number={index + 1}
          total={count}
        />
      ))}
    </div>
  );
}

/** Props for one version card. */
interface VersionCardProps {
  /** The version to show. */
  version: CallVersionView;
  /** Position in the list, starting at 1. */
  number: number;
  /** Number of versions in total. */
  total: number;
}

/**
 * One version: its update time, its fields, and which fields changed.
 * @param props - Version, its number and the total.
 * @returns The card.
 */
function VersionCard({ version, number, total }: VersionCardProps) {
  const headingId = `version-${number}`;
  const changed = new Set(version.changed_fields);
  return (
    <section
      aria-labelledby={headingId}
      style={{ border: "1px solid var(--line)", borderRadius: 8, padding: 12, marginBottom: 12 }}
    >
      <h3 id={headingId} style={{ marginTop: 0 }}>
        Version {number} of {total}: updated {formatDateTime(version.updated_at)}
      </h3>
      <p style={{ color: "#555", marginTop: 0 }}>
        {number === 1
          ? "First version"
          : version.changed_fields.length > 0
            ? `Changed: ${version.changed_fields.join(", ")}`
            : "No field changes from the previous version"}
      </p>
      <table style={{ borderCollapse: "collapse", width: "100%" }}>
        <thead>
          <tr>
            <th style={cellStyle}>Field</th>
            <th style={cellStyle}>Value</th>
            <th style={cellStyle}>
              <span style={{ position: "absolute", left: -10000 }}>Change</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {Object.entries(version.fields).map(([label, value]) => {
            const isChanged = changed.has(label);
            return (
              <tr
                key={label}
                data-changed={isChanged ? "true" : "false"}
                style={isChanged ? { background: CHANGED_BACKGROUND, fontWeight: 600 } : undefined}
              >
                <td style={cellStyle}>{label}</td>
                <td style={cellStyle}>{String(value)}</td>
                <td style={cellStyle}>{isChanged ? "Changed" : ""}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </section>
  );
}

/** Shared table cell style. */
const cellStyle = { borderBottom: "1px solid #eee", padding: "4px 8px", textAlign: "left" } as const;
