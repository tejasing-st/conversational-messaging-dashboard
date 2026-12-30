/**
 * Display formats for numbers shown to marketers (spec FR-020b). Presentation only: the
 * values themselves always come from the gateway.
 */

const MONEY = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

/**
 * Format US dollars with 2 decimals, e.g. $1,234.56.
 * @param value - Amount in dollars.
 * @returns The formatted amount.
 */
export function formatMoney(value: number): string {
  return MONEY.format(value);
}

/**
 * Format a fraction as a percentage with 1 decimal, e.g. 0.8 → 80.0%.
 * @param fraction - Value between 0 and 1.
 * @returns The formatted percentage.
 */
export function formatPercent(fraction: number): string {
  return `${(fraction * 100).toFixed(1)}%`;
}

/**
 * Format a whole count with thousands separators, e.g. 5,000.
 * @param value - The count.
 * @returns The formatted count.
 */
export function formatCount(value: number): string {
  return Math.round(value).toLocaleString("en-US");
}

/**
 * Format seconds as minutes and seconds, e.g. 314 → 5m 14s.
 * @param seconds - Duration in seconds (rounded to the nearest second).
 * @returns The formatted duration.
 */
export function formatDuration(seconds: number): string {
  const total = Math.round(seconds);
  return `${Math.floor(total / 60)}m ${total % 60}s`;
}

/**
 * Format a UTC calendar date, e.g. "2026-10-13" → "Oct 13, 2026".
 * @param isoDate - Date in YYYY-MM-DD form.
 * @returns The formatted date.
 */
export function formatDate(isoDate: string): string {
  return new Date(`${isoDate}T00:00:00Z`).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    timeZone: "UTC",
  });
}

/**
 * Format an ISO timestamp in UTC, e.g. "2026-10-14T21:47:04Z" → "Oct 14, 2026 21:47:04 UTC".
 * @param isoDateTime - ISO 8601 timestamp.
 * @returns The formatted date and time.
 */
export function formatDateTime(isoDateTime: string): string {
  const when = new Date(isoDateTime);
  const day = when.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    timeZone: "UTC",
  });
  const time = when.toLocaleTimeString("en-GB", { hour12: false, timeZone: "UTC" });
  return `${day} ${time} UTC`;
}

/**
 * Format the spend period, e.g. "Aug 31, 2026 – Oct 29, 2026, 60 days" (spec 2 FR-102).
 * @param start - First local call date, YYYY-MM-DD.
 * @param end - Last local call date, YYYY-MM-DD.
 * @param days - Days in the period, both ends counted.
 * @returns The formatted period.
 */
export function formatPeriod(start: string, end: string, days: number): string {
  return `${formatDate(start)} – ${formatDate(end)}, ${formatCount(days)} ${days === 1 ? "day" : "days"}`;
}

/**
 * Format return on spend as booked revenue per dollar spent, e.g. 3.41 → "$3.41 per $1"
 * (spec 2 FR-106). The value arrives at full precision and is rounded only here.
 * @param value - Booked revenue divided by spend.
 * @returns The formatted return.
 */
export function formatReturnOnSpend(value: number): string {
  return `${formatMoney(value)} per $1`;
}

/**
 * Format a difference in percentage points with a sign, e.g. "+12.3 pts" or "−4.0 pts".
 * @param points - The difference in percentage points.
 * @returns The formatted difference.
 */
export function formatPoints(points: number): string {
  const sign = points > 0 ? "+" : points < 0 ? "−" : "";
  return `${sign}${Math.abs(points).toFixed(1)} pts`;
}

/** How a metric's value is shown (spec 4 data-model.md MetricKey kind). */
export type MetricKind = "count" | "percent" | "money" | "seconds" | "ratio";

/**
 * Format a value by its metric kind, matching the other pages (spec 4 R14).
 * @param value - The full-precision value, or null for a dash.
 * @param kind - The metric kind from the response.
 * @returns The formatted value.
 */
export function formatByKind(value: number | null | undefined, kind: MetricKind | string): string {
  if (value === null || value === undefined) return "—";
  switch (kind) {
    case "percent":
      return formatPercent(value);
    case "money":
      return formatMoney(value);
    case "seconds":
      return formatDuration(value);
    case "ratio":
      return formatReturnOnSpend(value);
    default:
      return formatCount(value);
  }
}
