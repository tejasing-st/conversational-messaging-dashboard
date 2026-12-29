/**
 * Spend page (spec 2, FR-101 to FR-123).
 *
 * Shows estimated spend, cost per result and non-lead numbers by campaign, channel and
 * location for the chosen version mode. Every number comes from the gateway: the page only
 * formats and draws it.
 */
import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError, getSpend } from "../api/client";
import type { components } from "../api/types";
import type { VersionMode } from "../components/VersionToggle";
import { formatCount, formatMoney, formatPeriod, formatReturnOnSpend } from "../format";

type SpendView = components["schemas"]["SpendView"];
type SpendRow = components["schemas"]["SpendRow"];
type SpendTotals = components["schemas"]["SpendTotals"];
type Figure = components["schemas"]["Figure"];

/**
 * Spend page: fetches the spend view and shows the period, tables and chart.
 * @returns The page.
 */
export default function SpendPage() {
  const [mode] = useState<VersionMode>("latest");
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
      <h2>Spend</h2>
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
      <SpendTable title="Spend by campaign" nameHeader="Campaign" rows={view.campaigns}
        totals={view.totals ?? undefined} />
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
              <td style={cellStyle}>{row.label}</td>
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
      <Caption
        text={`${formatMoney(value.numerator ?? 0)} booked revenue from ${formatMoney(value.denominator ?? 0)} spend`}
      />
    </>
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
