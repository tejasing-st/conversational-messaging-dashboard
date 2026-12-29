/**
 * Paths page (spec 3, FR-210 to FR-214).
 *
 * Shows the step sequences agents follow, each with its booking rate and difference from the
 * overall booking rate, grouped rows for small paths and calls with no conversation data, and
 * the booking rate with and without each step. Every number comes from the gateway.
 */
import { useCallback, useId, useState } from "react";

import { getPaths } from "../api/client";
import type { components } from "../api/types";
import { CONFIDENCE_EXPLANATION } from "../components/ConfidenceBadge";
import PageStates from "../components/PageStates";
import RateCell from "../components/RateCell";
import { useVersionedView } from "../components/useVersionedView";
import VersionToggle, { VERSION_MODE_LABELS, type VersionMode } from "../components/VersionToggle";
import { formatCount, formatPercent, formatPoints } from "../format";

type PathsView = components["schemas"]["PathsView"];
type AgentTypeFilter = components["schemas"]["AgentTypeFilter"];

/** Plain labels for the agent filter (FR-214). */
const AGENT_FILTERS: { value: AgentTypeFilter; label: string }[] = [
  { value: "all", label: "All agents" },
  { value: "human", label: "Human agents" },
  { value: "ai", label: "AI agents" },
];

/** Note shown when no conversations file is loaded. */
export const NO_CONVERSATIONS_NOTE = "Upload a conversations file to see paths.";

/**
 * Paths page: fetches the paths view for the chosen version mode and agent filter.
 * @returns The page.
 */
export default function PathsPage() {
  const [agentType, setAgentType] = useState<AgentTypeFilter>("all");
  const fetcher = useCallback((mode: VersionMode) => getPaths(mode, agentType), [agentType]);
  const { mode, setMode, view, error, loading, reload } = useVersionedView(fetcher);
  return (
    <div>
      <h2>Paths</h2>
      <VersionToggle value={mode} onChange={setMode} />
      <AgentFilter value={agentType} onChange={setAgentType} />
      <p style={{ fontWeight: 600 }}>Showing: {VERSION_MODE_LABELS[mode].toLowerCase()}</p>
      <PageStates loading={loading} error={error} onRetry={reload} />
      {!loading && !error && view && !view.has_data && <p>{view.empty_message}</p>}
      {!loading && !error && view?.has_data && <PathsBody view={view} />}
    </div>
  );
}

/**
 * Radio buttons for All / Human / AI agents.
 * @param props - Active filter and change handler.
 * @returns The filter.
 */
function AgentFilter({ value, onChange }: { value: AgentTypeFilter; onChange: (v: AgentTypeFilter) => void }) {
  const id = useId();
  return (
    <fieldset style={{ border: "1px solid #ddd", borderRadius: 8, padding: 12, marginBottom: 16 }}>
      <legend>Agents</legend>
      <div style={{ display: "flex", gap: 16, flexWrap: "wrap" }}>
        {AGENT_FILTERS.map((option) => (
          <span key={option.value}>
            <input id={`${id}-${option.value}`} type="radio" name={`${id}-agents`} value={option.value}
              checked={value === option.value} onChange={() => onChange(option.value)} />{" "}
            <label htmlFor={`${id}-${option.value}`}>{option.label}</label>
          </span>
        ))}
      </div>
    </fieldset>
  );
}

/**
 * Overall rate, paths table and step table for a view with data.
 * @param props - The paths view.
 * @returns The page content.
 */
function PathsBody({ view }: { view: PathsView }) {
  const overall = view.overall_booking_rate;
  return (
    <>
      {!view.conversations_loaded && (
        <p style={{ background: "#fef3c7", padding: 8, borderRadius: 4 }}>{NO_CONVERSATIONS_NOTE}</p>
      )}
      <p style={{ color: "#555" }}>{view.caption}</p>
      <p style={{ color: "#555", fontSize: 13 }}>{CONFIDENCE_EXPLANATION}</p>
      {overall && (
        <p style={{ fontWeight: 600 }}>
          Overall booking rate:{" "}
          {overall.value === null || overall.value === undefined ? "—" : formatPercent(overall.value)}
          {overall.value !== null && overall.value !== undefined &&
            ` (${formatCount(overall.numerator ?? 0)} of ${formatCount(overall.denominator ?? 0)} ${overall.denominator_label ?? ""})`}
        </p>
      )}
      <section style={{ overflowX: "auto", marginBottom: 24 }}>
        <h3 id="paths-table">Conversation paths</h3>
        <table aria-labelledby="paths-table" style={tableStyle}>
          <thead>
            <tr>
              {["Path", "Answered calls", "Bookings", "Booking rate", "Difference from overall"].map((h) => (
                <th key={h} style={cellStyle}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {view.paths.map((row) => (
              <tr key={`${row.kind}-${row.label}`} style={row.kind === "path" ? undefined : { color: "#444" }}>
                <td style={cellStyle}>{row.label}</td>
                <td style={cellStyle}>{formatCount(row.answered)}</td>
                <td style={cellStyle}>{formatCount(row.bookings)}</td>
                <td style={cellStyle}><RateCell value={row.booking_rate} /></td>
                <td style={cellStyle}>
                  {row.difference_points === null || row.difference_points === undefined
                    ? "—"
                    : formatPoints(row.difference_points)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      <section style={{ overflowX: "auto" }}>
        <h3 id="steps-table">Booking rate with and without each step</h3>
        <table aria-labelledby="steps-table" style={tableStyle}>
          <thead>
            <tr>
              {["Step", "With this step", "Without this step"].map((h) => (
                <th key={h} style={cellStyle}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {view.steps.map((row) => (
              <tr key={row.step}>
                <td style={cellStyle}>{row.step}</td>
                <td style={cellStyle}><RateCell value={row.with_step} /></td>
                <td style={cellStyle}><RateCell value={row.without_step} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </>
  );
}

const tableStyle = { borderCollapse: "collapse", width: "100%" } as const;
const cellStyle = {
  borderBottom: "1px solid #eee",
  padding: "4px 8px",
  textAlign: "left",
  verticalAlign: "top",
} as const;
