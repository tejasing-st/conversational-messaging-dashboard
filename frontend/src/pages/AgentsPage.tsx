/**
 * Agents page (spec 3, FR-207 to FR-209).
 *
 * Compares human and AI agents: one summary per agent type and a table of every agent, each
 * rate out of answered calls with its caption and confidence badge. Every number comes from
 * the gateway; the page only formats it.
 */
import { getAgents } from "../api/client";
import type { components } from "../api/types";
import { CONFIDENCE_EXPLANATION } from "../components/ConfidenceBadge";
import PageStates from "../components/PageStates";
import RateCell from "../components/RateCell";
import { useVersionedView } from "../components/useVersionedView";
import VersionToggle from "../components/VersionToggle";
import PageHeader from "../components/PageHeader";
import AiTakeaways from "../components/AiTakeaways";
import { formatCount } from "../format";

type AgentsView = components["schemas"]["AgentsView"];
type AgentGroupSummary = components["schemas"]["AgentGroupSummary"];
type AgentRow = components["schemas"]["AgentRow"];
type Figure = components["schemas"]["Figure"];

/** Rate columns in display order. */
const RATES: { key: keyof AgentGroupSummary & keyof AgentRow; label: string }[] = [
  { key: "booking_rate", label: "Booking rate" },
  { key: "lead_rate", label: "Lead rate" },
  { key: "non_lead_share", label: "Non-lead share" },
  { key: "good_share", label: "Good" },
  { key: "ok_share", label: "OK" },
  { key: "poor_share", label: "Poor" },
  { key: "no_conversation_share", label: "No conversation data" },
];

/**
 * Agents page: fetches the agents view and shows the group summaries and agent table.
 * @returns The page.
 */
export default function AgentsPage() {
  const { mode, setMode, view, error, loading, reload } = useVersionedView(getAgents);
  return (
    <div>
      <PageHeader title="Agents">
        <div className="header-controls">
          <VersionToggle value={mode} onChange={setMode} />
          <AiTakeaways page="agents" versionMode={mode} available={!loading && !error && !!view?.has_data} />
        </div>
      </PageHeader>
      <PageStates loading={loading} error={error} onRetry={reload} />
      {!loading && !error && view && !view.has_data && <p>{view.empty_message}</p>}
      {!loading && !error && view?.has_data && <AgentsBody view={view} />}
    </div>
  );
}

/**
 * Summaries and table for a view with data.
 * @param props - The agents view.
 * @returns The page content.
 */
function AgentsBody({ view }: { view: AgentsView }) {
  return (
    <>
      {view.note && <p style={{ background: "#fef3c7", padding: 8, borderRadius: 4 }}>{view.note}</p>}
      <p style={{ color: "#555" }}>{view.caption}</p>
      <p style={{ color: "#555", fontSize: 13 }}>{CONFIDENCE_EXPLANATION}</p>
      <div style={{ display: "flex", gap: 16, flexWrap: "wrap", marginBottom: 24 }}>
        {view.groups.map((group) => <GroupCard key={group.label} group={group} />)}
      </div>
      <AgentTable rows={view.rows} />
    </>
  );
}

/**
 * One summary card for an agent type (FR-207).
 * @param props - The group summary.
 * @returns The card.
 */
function GroupCard({ group }: { group: AgentGroupSummary }) {
  const id = `group-${group.label.replace(/\W+/g, "-")}`;
  return (
    <section aria-labelledby={id} style={{ border: "1px solid var(--line)", borderRadius: 8, padding: 12, flex: "1 1 300px" }}>
      <h3 id={id} style={{ marginTop: 0 }}>{group.label}</h3>
      <p style={{ marginTop: 0 }}>
        {`${formatCount(group.agents)} agent${group.agents === 1 ? "" : "s"} · ${formatCount(group.answered)} answered calls`}
      </p>
      <dl style={{ margin: 0 }}>
        {RATES.map(({ key, label }) => (
          <div key={key} style={{ marginBottom: 6 }}>
            <dt style={{ fontWeight: 600 }}>{label}</dt>
            <dd style={{ margin: 0 }}><RateCell value={group[key] as Figure} detailed /></dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

/**
 * Table of every agent, in the order the gateway sent (answered calls high to low; FR-208).
 * @param props - The agent rows.
 * @returns The table section.
 */
function AgentTable({ rows }: { rows: AgentRow[] }) {
  return (
    <section style={{ overflowX: "auto" }}>
      <h3 id="agent-table">Every agent</h3>
      <table aria-labelledby="agent-table" style={tableStyle}>
        <thead>
          <tr>
            {["Agent", "Type", "Location", "Answered calls", ...RATES.map((r) => r.label)].map((h) => (
              <th key={h} style={cellStyle}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.agent_id}>
              <td style={cellStyle}>{row.label}</td>
              <td style={cellStyle}>{row.type_label}</td>
              <td style={cellStyle}>{row.locations.length ? row.locations.join(", ") : "—"}</td>
              <td style={cellStyle}>{formatCount(row.answered)}</td>
              {RATES.map(({ key }) => (
                <td key={key} style={cellStyle}><RateCell value={row[key] as Figure} /></td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

const tableStyle = { borderCollapse: "collapse", width: "100%" } as const;
const cellStyle = {
  borderBottom: "1px solid #eee",
  padding: "4px 8px",
  textAlign: "left",
  verticalAlign: "top",
} as const;
