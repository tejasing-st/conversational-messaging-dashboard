/**
 * Spend page (spec 2, FR-101 to FR-123).
 *
 * Shows estimated spend, cost per result and non-lead numbers by campaign, channel and
 * location for the chosen version mode (latest version of each call by default, or all
 * versions; FR-119). Every number comes from the gateway: the page only
 * formats and draws it.
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { Bar, BarChart, CartesianGrid, Legend, Tooltip, XAxis, YAxis } from "recharts";

import { ApiError, getSpend } from "../api/client";
import type { components } from "../api/types";
import ConfidenceBadge, { CONFIDENCE_EXPLANATION } from "../components/ConfidenceBadge";
import AiTakeaways from "../components/AiTakeaways";
import VersionToggle, { type VersionMode } from "../components/VersionToggle";
import PageHeader from "../components/PageHeader";
import useElementWidth from "../components/useElementWidth";
import { formatCount, formatMoney, formatPercent, formatPeriod, formatReturnOnSpend } from "../format";

type SpendView = components["schemas"]["SpendView"];
type SpendRow = components["schemas"]["SpendRow"];
type SpendTotals = components["schemas"]["SpendTotals"];
type Figure = components["schemas"]["Figure"];
type ChartBarData = components["schemas"]["ChartBar"];

/** Chart width used where the page can't be measured (tests); in the browser the chart fills the page. */
const FALLBACK_CHART_WIDTH = 720;
const BAR_HEIGHT = 36;
const NON_LEAD_COLOR = "#c2410c";
const OTHER_COLOR = "#3b6fb6";
/** Tag shown on rows whose non-lead share is above the all-calls share (FR-112a). */
const ABOVE_AVERAGE_TAG = "Above average non-leads";

/**
 * Spend page: fetches the spend view and shows the period, tables and chart.
 * @returns The page.
 */
export default function SpendPage() {
  const [mode, setMode] = useState<VersionMode>("latest");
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
      <PageHeader title="Campaign spend">
        <div className="header-controls">
          <VersionToggle value={mode} onChange={setMode} />
          <AiTakeaways page="spend" versionMode={mode} available={!loading && !error && !!view?.has_data} />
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
      {view.chart.length > 0 && <SpendChart bars={view.chart} />}
      <SpendTable title="Spend by campaign" nameHeader="Campaign" rows={view.campaigns}
        totals={view.totals ?? undefined} />
      <SpendTable title="Spend by channel" nameHeader="Channel" rows={view.channels} />
      <SpendTable title="Spend by location" nameHeader="Location" rows={view.locations}
        caption={view.location_caption} />
    </>
  );
}

/** Props for a spend table. */
interface SpendTableProps {
  /** Section heading, also the table's accessible name. */
  title: string;
  /** Header of the first column, e.g. "Campaign". */
  nameHeader: string;
  /** Rows in the order the gateway sent them. */
  rows: SpendRow[];
  /** Optional totals line shown last. */
  totals?: SpendTotals;
  /** Optional caption shown under the heading. */
  caption?: string;
}

/**
 * A spend table: one row per campaign, channel or location, plus an optional totals line.
 * @param props - Heading, first-column header, rows, totals and caption.
 * @returns The section.
 */
function SpendTable({ title, nameHeader, rows, totals, caption }: SpendTableProps) {
  const id = `section-${title.replace(/\W+/g, "-")}`;
  return (
    <section aria-labelledby={id} style={{ marginBottom: 24, overflowX: "auto" }}>
      <h3 id={id}>{title}</h3>
      {caption && <p style={{ color: "#555", marginTop: 0 }}>{caption}</p>}
      <table style={tableStyle}>
        <thead>
          <tr>
            {[nameHeader, ...COLUMNS].map((header) => (
              <th key={header} style={cellStyle}>{header}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={`${row.label}-${index}`}>
              <td style={cellStyle}>
                {row.label}
                {row.above_average_non_leads && <Tag />}
              </td>
              <RowCells row={row} />
            </tr>
          ))}
          {totals && (
            <tr style={{ fontWeight: 600 }}>
              <td style={cellStyle}>Total</td>
              <RowCells row={totals} />
            </tr>
          )}
        </tbody>
      </table>
      {totals && <p style={{ color: "#555" }}>{totals.caption}</p>}
    </section>
  );
}

/** Column headers after the name column. */
const COLUMNS = [
  "Spend", "Calls", "Leads", "Bookings", "Booked revenue",
  "Cost per call", "Cost per lead", "Cost per booking", "Return on spend",
  "Non-lead share", "Spend on non-leads",
];

/**
 * The value cells of one row or of the totals line.
 * @param props - The row or totals.
 * @returns The cells after the name cell.
 */
function RowCells({ row }: { row: SpendRow | SpendTotals }) {
  return (
    <>
      <td style={cellStyle}>
        {row.spend === null || row.spend === undefined
          ? <Dash note={row.spend_note} />
          : formatMoney(row.spend)}
      </td>
      <td style={cellStyle}>{formatCount(row.calls)}</td>
      <td style={cellStyle}>{formatCount(row.leads)}</td>
      <td style={cellStyle}>{formatCount(row.bookings)}</td>
      <td style={cellStyle}>{formatMoney(row.booked_revenue)}</td>
      <td style={cellStyle}><CostCell value={row.cost_per_call} /></td>
      <td style={cellStyle}><CostCell value={row.cost_per_lead} /></td>
      <td style={cellStyle}><CostCell value={row.cost_per_booking} /></td>
      <td style={cellStyle}><ReturnCell value={row.return_on_spend} /></td>
      <td style={cellStyle}>
        <ShareCell value={row.non_lead_share} />
        {"all_calls_non_lead_share" in row && (
          <AllCallsShare value={row.all_calls_non_lead_share} />
        )}
      </td>
      <td style={cellStyle}>
        {row.spend_on_non_leads.value === null || row.spend_on_non_leads.value === undefined
          ? <Dash note={row.spend_on_non_leads.note} />
          : (
            <>
              {formatMoney(row.spend_on_non_leads.value)}
              <ConfidenceBadge confidence={row.spend_on_non_leads.confidence} />
            </>
          )}
      </td>
    </>
  );
}

/**
 * A dash with its plain-language note (FR-107, FR-120).
 * @param props - The note, if any.
 * @returns The dash.
 */
function Dash({ note }: { note?: string | null }) {
  return (
    <>
      <span>—</span>
      {note && <Caption text={note} />}
    </>
  );
}

/**
 * A small grey caption under a value.
 * @param props - Caption text.
 * @returns The caption.
 */
function Caption({ text }: { text: string }) {
  return <div style={{ color: "#555", fontSize: 12 }}>{text}</div>;
}

/**
 * A cost figure, e.g. "$42.06" over "$9,000.00 across 214 leads" (FR-120).
 * @param props - The figure.
 * @returns The cell content.
 */
function CostCell({ value }: { value: Figure }) {
  if (value.value === null || value.value === undefined) return <Dash note={value.note} />;
  return (
    <>
      <span>{formatMoney(value.value)}</span>
      <ConfidenceBadge confidence={value.confidence} />
      <Caption
        text={`${formatMoney(value.numerator ?? 0)} across ${formatCount(value.denominator ?? 0)} ${value.denominator_label ?? ""}`.trim()}
      />
    </>
  );
}

/**
 * Return on spend, e.g. "$3.41 per $1" over "$30,690.00 booked revenue from $9,000.00 spend".
 * @param props - The figure.
 * @returns The cell content.
 */
function ReturnCell({ value }: { value: Figure }) {
  if (value.value === null || value.value === undefined) return <Dash note={value.note} />;
  return (
    <>
      <span>{formatReturnOnSpend(value.value)}</span>
      <ConfidenceBadge confidence={value.confidence} />
      <Caption
        text={`${formatMoney(value.numerator ?? 0)} booked revenue from ${formatMoney(value.denominator ?? 0)} spend`}
      />
    </>
  );
}

/**
 * Non-lead share with its calls, e.g. "25.0%" over "150 of 600 calls" (FR-110, FR-120).
 * @param props - The figure.
 * @returns The cell content.
 */
function ShareCell({ value }: { value: Figure }) {
  if (value.value === null || value.value === undefined) return <Dash note={value.note} />;
  return (
    <>
      <span>{formatPercent(value.value)}</span>
      <ConfidenceBadge confidence={value.confidence} />
      <Caption
        text={`${formatCount(value.numerator ?? 0)} of ${formatCount(value.denominator ?? 0)} ${value.denominator_label ?? ""}`.trim()}
      />
    </>
  );
}

/**
 * The all-calls non-lead share under the totals figure (FR-112).
 * @param props - The figure.
 * @returns The caption line.
 */
function AllCallsShare({ value }: { value: Figure }) {
  if (value.value === null || value.value === undefined) return null;
  return (
    <>
      <Caption
        text={`All calls ${formatPercent(value.value)} — ${formatCount(value.numerator ?? 0)} of ${formatCount(value.denominator ?? 0)} ${value.denominator_label ?? ""}`.trim()}
      />
      <ConfidenceBadge confidence={value.confidence} />
    </>
  );
}

/**
 * The plain tag for rows with above-average non-leads (FR-112a).
 * @returns The tag.
 */
function Tag() {
  return (
    <div>
      <span style={{ background: "#fde7d9", color: "#7c2d12", borderRadius: 4, padding: "0 6px", fontSize: 12 }}>
        {ABOVE_AVERAGE_TAG}
      </span>
    </div>
  );
}

/**
 * Stacked bar chart: each campaign's spend split into spend on non-leads and other spend
 * (FR-117a). Bars arrive in table order with raw dollar amounts.
 * @param props - The bars from the gateway.
 * @returns The chart section.
 */
function SpendChart({ bars }: { bars: ChartBarData[] }) {
  const id = "section-spend-chart";
  const [boxRef, width] = useElementWidth<HTMLDivElement>(FALLBACK_CHART_WIDTH);
  return (
    <section aria-labelledby={id} style={{ marginBottom: 24 }}>
      <h3 id={id}>Spend on non-leads by campaign</h3>
      <div ref={boxRef} className="chart-box">
        <BarChart width={width} height={80 + bars.length * BAR_HEIGHT} data={bars}
          layout="vertical" margin={{ left: 8, right: 24 }}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis type="number" tickFormatter={(v: number) => formatMoney(v)} />
          <YAxis type="category" dataKey="label" width={200} />
          <Tooltip formatter={(v) => formatMoney(Number(v))} />
          <Legend />
          <Bar dataKey="non_lead_spend" name="Spend on non-leads" stackId="spend" fill={NON_LEAD_COLOR} />
          <Bar dataKey="other_spend" name="Other spend" stackId="spend" fill={OTHER_COLOR} />
        </BarChart>
      </div>
    </section>
  );
}

/** Shared table styles. */
const tableStyle = { borderCollapse: "collapse", width: "100%" } as const;
const cellStyle = {
  borderBottom: "1px solid #eee",
  padding: "4px 8px",
  textAlign: "left",
  verticalAlign: "top",
} as const;
