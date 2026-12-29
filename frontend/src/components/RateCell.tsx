/**
 * A rate with its "N of M …" caption and confidence badge, or a dash with its note
 * (spec 3 FR-209, FR-225 to FR-227). Shared by the Agents, Paths and Scoring pages.
 */
import type { components } from "../api/types";
import { formatCount, formatPercent } from "../format";
import ConfidenceBadge from "./ConfidenceBadge";

type Figure = components["schemas"]["Figure"];

/** Props for a rate cell. */
interface RateCellProps {
  /** The figure from the gateway. */
  value: Figure;
  /** Show the confidence reason as text (summary cards). */
  detailed?: boolean;
}

/**
 * Percent, caption and badge for one rate.
 * @param props - The figure and display style.
 * @returns The cell content.
 */
export default function RateCell({ value, detailed = false }: RateCellProps) {
  if (value.value === null || value.value === undefined) {
    return (
      <>
        <span>—</span>
        {value.note && <div style={captionStyle}>{value.note}</div>}
      </>
    );
  }
  return (
    <>
      <span>{formatPercent(value.value)}</span>
      <ConfidenceBadge confidence={value.confidence} detailed={detailed} />
      <div style={captionStyle}>
        {`${formatCount(value.numerator ?? 0)} of ${formatCount(value.denominator ?? 0)} ${value.denominator_label ?? ""}`.trim()}
      </div>
    </>
  );
}

const captionStyle = { color: "#555", fontSize: 12 } as const;
