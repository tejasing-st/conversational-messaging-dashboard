/**
 * Confidence badge for a rate (spec 3 FR-225 to FR-229). Shows the level and the plain reason
 * the gateway sent; the UI does not work out confidence itself.
 */
import type { components } from "../api/types";

/** Confidence as the gateway returns it. */
export type Confidence = components["schemas"]["Confidence"];

/** One-line explanation of the levels, shown once on each page (FR-229). */
export const CONFIDENCE_EXPLANATION =
  "Confidence: High = at least 100 calls and under 10% with no outcome yet; " +
  "Low = under 30 calls or over 25% with no outcome yet; Medium = everything in between.";

const COLORS: Record<Confidence["level"], { background: string; color: string }> = {
  High: { background: "#dcfce7", color: "#14532d" },
  Medium: { background: "#fef9c3", color: "#713f12" },
  Low: { background: "#fee2e2", color: "#7f1d1d" },
};

/** Props for the badge. */
interface ConfidenceBadgeProps {
  /** Confidence from the response; nothing is shown when absent (FR-227). */
  confidence?: Confidence | null;
  /** Also show the reason as text next to the badge (for summary cards). */
  detailed?: boolean;
}

/**
 * A small High / Medium / Low tag with its reason as a tooltip (and as text when detailed).
 * @param props - Confidence and display style.
 * @returns The badge, or nothing.
 */
export default function ConfidenceBadge({ confidence, detailed = false }: ConfidenceBadgeProps) {
  if (!confidence) return null;
  const colors = COLORS[confidence.level];
  return (
    <span aria-label={`Confidence ${confidence.reason}`} style={{ marginLeft: 6, whiteSpace: "nowrap" }}>
      <span
        title={confidence.reason}
        style={{ ...colors, borderRadius: 4, padding: "0 6px", fontSize: 12, fontWeight: 600 }}
      >
        {confidence.level}
      </span>
      {detailed && <span style={{ color: "#555", fontSize: 12, marginLeft: 6 }}>{confidence.reason}</span>}
    </span>
  );
}
