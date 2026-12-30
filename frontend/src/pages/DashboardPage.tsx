/**
 * Dashboard page (spec US2, FR-012 to FR-017a, FR-020 to FR-022).
 *
 * Shows the metrics the gateway returns for the chosen version mode (latest version of each
 * call by default, or all versions; FR-018). Every rate, share and average carries a caption
 * naming its denominator. The page calculates nothing: it only formats and draws the numbers
 * it receives.
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { Bar, BarChart, CartesianGrid, Tooltip, XAxis, YAxis } from "recharts";

import { ApiError, apiGet } from "../api/client";
import type { components } from "../api/types";
import ConfidenceBadge, { CONFIDENCE_EXPLANATION, type Confidence } from "../components/ConfidenceBadge";
import AiTakeaways from "../components/AiTakeaways";
import VersionToggle, { type VersionMode } from "../components/VersionToggle";
import PageHeader from "../components/PageHeader";
import useElementWidth from "../components/useElementWidth";
import { formatCount, formatDate, formatDuration, formatMoney, formatPercent } from "../format";

type MetricsSummary = components["schemas"]["MetricsSummary"];
type NumberWithNote = components["schemas"]["NullableNumberWithNote"];
type LabeledCount = components["schemas"]["LabeledCount"];

/** Chart width used where the page can't be measured (tests); in the browser charts fill their column. */
const FALLBACK_CHART_WIDTH = 640;
const CHART_HEIGHT = 240;
/** Height per bar in the outcome and campaign charts, so every label has room. */
const GROUP_BAR_HEIGHT = 30;
const BAR_COLOR = "#3b6fb6";

/**
 * Dashboard page: fetches the summary and shows headline numbers and charts.
 * @returns The page.
 */
export default function DashboardPage() {
  const [mode, setMode] = useState<VersionMode>("latest");
  const [summary, setSummary] = useState<MetricsSummary | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(true);
  // Counts requests so an older answer that arrives late cannot overwrite a newer one.
  const latestRequest = useRef(0);

  /**
   * Load the dashboard summary for a version mode, ignoring answers that arrive after a newer
   * request.
   * @param versionMode - Count the latest version of each call, or all versions.
   * @returns Nothing; the result is stored in state.
   */
  const load = useCallback(async (versionMode: VersionMode) => {
    const request = ++latestRequest.current;
    setLoading(true);
    setError(null);
    setSummary(null);
    try {
      const result = await apiGet<MetricsSummary>(
        `/api/metrics/summary?version_mode=${versionMode}`,
      );
      if (request === latestRequest.current) setSummary(result);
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
      <PageHeader title="Dashboard">
        <div className="header-controls">
          <VersionToggle value={mode} onChange={setMode} />
          <AiTakeaways page="dashboard" versionMode={mode} available={!loading && !error && !!summary?.has_data} />
        </div>
      </PageHeader>
      <p style={{ color: "#555", fontSize: 13 }}>{CONFIDENCE_EXPLANATION}</p>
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
      {!loading && !error && summary && !summary.has_data && (
        <p>No call data yet. Upload your files on the Upload data page.</p>
      )}
      {!loading && !error && summary?.has_data && <DashboardBody summary={summary} />}
    </div>
  );
}

/**
 * Headline numbers and charts for a summary with data.
 * @param props - The metrics summary.
 * @returns The dashboard content.
 */
function DashboardBody({ summary }: { summary: MetricsSummary }) {
  return (
    <>
      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fill, minmax(220px, 1fr))",
          gap: 12,
          marginBottom: 24,
        }}
      >
        <Tile title="Total calls" value={formatCount(summary.total_calls)} />
        <RatioTile title="Answer rate" metric={summary.answer_rate} format={formatPercent} style="of" />
        <RatioTile title="Booking rate" metric={summary.booking_rate} format={formatPercent} style="of" />
        <Tile title="Total revenue" value={formatMoney(summary.total_revenue)} />
        <RatioTile title="Revenue per call" metric={summary.revenue_per_call} format={formatMoney} />
        <RatioTile
          title="Average booking value"
          metric={summary.average_booking_value}
          format={formatMoney}
        />
        <RatioTile
          title="Average call length (includes ring time)"
          metric={summary.average_duration_seconds}
          format={formatDuration}
        />
      </div>

      {/* Outcome and campaign side by side, calls per day across the full width below. */}
      <div className="chart-grid">
        <GroupSection
          title="Calls by outcome"
          groupLabel="Outcome"
          groups={summary.outcome_breakdown}
          total={summary.total_calls}
        />
        <GroupSection
          title="Calls by campaign"
          groupLabel="Campaign"
          groups={summary.calls_by_campaign}
          total={summary.total_calls}
        />
        <DaySection days={summary.calls_by_day} />
      </div>
    </>
  );
}

/** Shared tile style. */
const tileStyle = { border: "1px solid var(--line)", borderRadius: 8, padding: 12 } as const;

/** Props for a headline tile. */
interface TileProps {
  /** Tile title. */
  title: string;
  /** Formatted value. */
  value: string;
  /** Optional caption under the value. */
  caption?: string;
  /** Optional confidence badge (spec 3 FR-225). */
  confidence?: Confidence | null;
}

/**
 * A headline number with a title.
 * @param props - Tile title, formatted value, optional caption and confidence.
 * @returns The tile.
 */
function Tile({ title, value, caption, confidence }: TileProps) {
  const id = `tile-${title.replace(/\W+/g, "-")}`;
  return (
    <div role="group" aria-labelledby={id} style={tileStyle}>
      <div id={id} style={{ color: "#555", fontSize: 14 }}>
        {title}
      </div>
      <div style={{ fontSize: 28, fontWeight: 600 }}>{value}</div>
      {caption && <div style={{ color: "#555", fontSize: 13 }}>{caption}</div>}
      {confidence && (
        <div style={{ marginTop: 4, marginLeft: -6 }}>
          <ConfidenceBadge confidence={confidence} detailed />
        </div>
      )}
    </div>
  );
}

/** Props for a rate or average tile. */
interface RatioTileProps {
  /** Tile title. */
  title: string;
  /** The value with its numerator and denominator. */
  metric: NumberWithNote;
  /** Formats the value for display. */
  format: (value: number) => string;
  /** "of" → "4,000 of 5,000 calls"; "across" → "across 5,000 calls". */
  style?: "of" | "across";
}

/**
 * A rate or average with its denominator caption, or its note when empty (FR-022), and its
 * confidence badge when the gateway sends one (spec 3 FR-225).
 * @param props - Title, metric, formatter and caption style.
 * @returns The tile.
 */
function RatioTile({ title, metric, format, style = "across" }: RatioTileProps) {
  if (metric.value === null || metric.value === undefined) {
    return <Tile title={title} value="—" caption={metric.note ?? undefined} />;
  }
  const denominator = `${formatCount(metric.denominator ?? 0)} ${metric.denominator_label ?? ""}`.trim();
  const caption =
    style === "of" ? `${formatCount(metric.numerator ?? 0)} of ${denominator}` : `across ${denominator}`;
  return (
    <Tile title={title} value={format(metric.value)} caption={caption} confidence={metric.confidence} />
  );
}

/** Props for a section listing groups with counts and shares. */
interface GroupSectionProps {
  /** Section heading. */
  title: string;
  /** Header for the group column, e.g. "Outcome". */
  groupLabel: string;
  /** Groups returned by the gateway, in display order. */
  groups: LabeledCount[];
  /** Total calls the shares are divided by. */
  total: number;
}

/**
 * A bar chart and table of counts and shares (outcomes or campaigns).
 * @param props - Heading, column label, groups and total.
 * @returns The section.
 */
function GroupSection({ title, groupLabel, groups, total }: GroupSectionProps) {
  const id = `section-${title.replace(/\W+/g, "-")}`;
  const [boxRef, width] = useElementWidth<HTMLDivElement>(FALLBACK_CHART_WIDTH);
  return (
    <section aria-labelledby={id} style={{ marginBottom: 24, minWidth: 0 }}>
      <h3 id={id}>{title}</h3>
      <p style={{ color: "#555", marginTop: 0 }}>Shares of all {formatCount(total)} calls</p>
      <div ref={boxRef} className="chart-box">
        <BarChart width={width} height={Math.max(CHART_HEIGHT, 40 + groups.length * GROUP_BAR_HEIGHT)}
          data={groups} layout="vertical"
          margin={{ left: 8, right: 16 }}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis type="number" allowDecimals={false} />
          <YAxis type="category" dataKey="label" width={170} interval={0} />
          <Tooltip />
          <Bar dataKey="count" name="Calls" fill={BAR_COLOR} />
        </BarChart>
      </div>
      <table style={tableStyle}>
        <thead>
          <tr>
            <th style={cellStyle}>{groupLabel}</th>
            <th style={cellStyle}>Calls</th>
            <th style={cellStyle}>Share</th>
          </tr>
        </thead>
        <tbody>
          {groups.map((group, index) => (
            <tr key={`${group.label}-${index}`}>
              <td style={cellStyle}>{group.label}</td>
              <td style={cellStyle}>{formatCount(group.count)}</td>
              <td style={cellStyle}>
                {formatPercent(group.share)}
                <ConfidenceBadge confidence={group.confidence} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

/**
 * Calls per UTC day as a bar chart and table (FR-016).
 * @param props - Day counts from the gateway, every day included.
 * @returns The section.
 */
function DaySection({ days }: { days: components["schemas"]["DayCount"][] }) {
  const id = "section-calls-per-day";
  const data = days.map((day) => ({ ...day, label: formatDate(day.date) }));
  const [boxRef, width] = useElementWidth<HTMLDivElement>(FALLBACK_CHART_WIDTH);
  return (
    <section aria-labelledby={id} className="chart-wide" style={{ marginBottom: 24, minWidth: 0 }}>
      <h3 id={id}>Calls per day (UTC)</h3>
      <div ref={boxRef} className="chart-box">
        <BarChart width={width} height={CHART_HEIGHT} data={data} margin={{ right: 16 }}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis dataKey="label" />
          <YAxis allowDecimals={false} />
          <Tooltip />
          <Bar dataKey="count" name="Calls" fill={BAR_COLOR} />
        </BarChart>
      </div>
      <details>
        <summary>Show daily numbers</summary>
        <table style={tableStyle}>
          <thead>
            <tr>
              <th style={cellStyle}>Date (UTC)</th>
              <th style={cellStyle}>Calls</th>
            </tr>
          </thead>
          <tbody>
            {data.map((day) => (
              <tr key={day.date}>
                <td style={cellStyle}>{day.label}</td>
                <td style={cellStyle}>{formatCount(day.count)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </section>
  );
}

/** Shared table styles. */
const tableStyle = { borderCollapse: "collapse", width: "100%" } as const;
const cellStyle = { borderBottom: "1px solid #eee", padding: "4px 8px", textAlign: "left" } as const;
