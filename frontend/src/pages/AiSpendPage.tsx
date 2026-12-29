/**
 * AI spend page (spec 4 F11, FR-310 to FR-313).
 *
 * Shows what AI has cost against the $250 cap: the totals (including spend outside the app),
 * a breakdown by purpose and by model, and the 20 most recent AI calls. "Download report" saves
 * the same figures as markdown. The page needs no Claude key. Every number comes from the
 * gateway; the page only formats it.
 */
import { useCallback, useEffect, useState } from "react";

import { ApiError, getAiSpend, getAiSpendMarkdown } from "../api/client";
import type { components } from "../api/types";
import PageStates from "../components/PageStates";
import { formatCount, formatDateTime, formatMoney } from "../format";

type SpendReport = components["schemas"]["SpendReport"];
type BreakdownRow = components["schemas"]["BreakdownRow"];

/** Plain labels for cost-log purposes, for the recent-calls table. */
const PURPOSE_LABELS: Record<string, string> = {
  judge: "AI judge",
  rewrite: "Transcript rewrite",
  question: "Questions",
  insights: "AI takeaways",
  call_summary: "Call summaries",
};

/**
 * Save text as a file through a temporary link.
 * @param text - File contents.
 * @param filename - Suggested file name.
 */
function saveFile(text: string, filename: string) {
  const url = URL.createObjectURL(new Blob([text], { type: "text/markdown" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

/**
 * AI spend page: fetches the report and shows totals, breakdowns and recent calls.
 * @returns The page.
 */
export default function AiSpendPage() {
  const [report, setReport] = useState<SpendReport | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [downloadError, setDownloadError] = useState<ApiError | null>(null);

  const load = useCallback(() => {
    setError(null);
    setReport(null);
    getAiSpend().then(setReport).catch((err: ApiError) => setError(err));
  }, []);

  useEffect(load, [load]);

  const download = () => {
    setDownloadError(null);
    getAiSpendMarkdown()
      .then((text) => saveFile(text, "ai-spend.md"))
      .catch((err: ApiError) => setDownloadError(err));
  };

  return (
    <div>
      <h2>AI spend</h2>
      <PageStates loading={!report && !error} error={error} onRetry={load} />
      {report && (
        <>
          <p style={{ color: "#555" }}>As of {formatDateTime(report.as_of)}</p>
          <Totals report={report} />
          <button type="button" className="primary" onClick={download} style={{ marginBottom: 16 }}>Download report</button>
          {downloadError && <p role="alert" style={{ color: "#a40000" }}>{downloadError.message}</p>}
          <Breakdown title="By purpose" first="Purpose" rows={report.by_purpose} />
          <Breakdown title="By model" first="Model" rows={report.by_model} />
          <Recent report={report} />
        </>
      )}
    </div>
  );
}

/**
 * Total spend against the cap, with the app-logged and outside parts.
 * @param props - The report.
 * @returns The totals block.
 */
function Totals({ report }: { report: SpendReport }) {
  const lines: [string, number][] = [
    ["Logged by the app", report.logged_usd],
    ["Spend outside the app", report.outside_usd],
    ["Total", report.total_usd],
    ["Cap", report.cap_usd],
    ["Left", report.left_usd],
  ];
  return (
    <section aria-label="Totals" style={{ border: "1px solid var(--line)", borderRadius: 8, padding: 12, marginBottom: 16 }}>
      <dl style={{ margin: 0, display: "grid", gridTemplateColumns: "max-content max-content", gap: "4px 24px" }}>
        {lines.map(([label, value]) => (
          <div key={label} style={{ display: "contents" }}>
            <dt style={{ fontWeight: label === "Total" ? 700 : 400 }}>{label}</dt>
            <dd style={{ margin: 0, fontWeight: label === "Total" ? 700 : 400 }}>{formatMoney(value)}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

/**
 * A breakdown table: calls, tokens and cost per purpose or model.
 * @param props - Title, first column heading and rows.
 * @returns The table section.
 */
function Breakdown({ title, first, rows }: { title: string; first: string; rows: BreakdownRow[] }) {
  return (
    <section style={{ marginBottom: 16 }}>
      <h3>{title}</h3>
      {rows.length === 0 ? <p>No AI calls yet.</p> : (
        <table aria-label={title} style={tableStyle}>
          <thead>
            <tr>{[first, "Calls", "Input tokens", "Output tokens", "Cost"].map((h) => <th key={h} style={cellStyle}>{h}</th>)}</tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.key}>
                <td style={cellStyle}>{row.label}</td>
                <td style={cellStyle}>{formatCount(row.calls)}</td>
                <td style={cellStyle}>{formatCount(row.input_tokens)}</td>
                <td style={cellStyle}>{formatCount(row.output_tokens)}</td>
                <td style={cellStyle}>{formatMoney(row.cost_usd)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}

/**
 * The 20 most recent AI calls, newest first.
 * @param props - The report.
 * @returns The table section.
 */
function Recent({ report }: { report: SpendReport }) {
  if (report.recent.length === 0) return null;
  return (
    <section>
      <h3>Recent AI calls</h3>
      <table aria-label="Recent AI calls" style={tableStyle}>
        <thead>
          <tr>{["When", "Purpose", "Model", "Input tokens", "Output tokens", "Cost"].map((h) => <th key={h} style={cellStyle}>{h}</th>)}</tr>
        </thead>
        <tbody>
          {report.recent.map((entry) => (
            <tr key={entry.id}>
              <td style={cellStyle}>{formatDateTime(entry.at)}</td>
              <td style={cellStyle}>{PURPOSE_LABELS[entry.purpose] ?? entry.purpose}</td>
              <td style={cellStyle}>{entry.model}</td>
              <td style={cellStyle}>{formatCount(entry.input_tokens)}</td>
              <td style={cellStyle}>{formatCount(entry.output_tokens)}</td>
              <td style={cellStyle}>{formatMoney(entry.cost_usd)}</td>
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
