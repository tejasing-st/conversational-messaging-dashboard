/**
 * Compact switch between counting the latest version of each call and all versions (spec
 * FR-018). It sits in the page header; the caption is its description and shows on hover of
 * the info mark.
 */
import { useId } from "react";

import type { components } from "../api/types";

/** Version mode values accepted by the gateway. */
export type VersionMode = components["schemas"]["VersionMode"];

/** Plain labels for each mode. */
export const VERSION_MODE_LABELS: Record<VersionMode, string> = {
  latest: "Latest version of each call",
  all: "All versions",
};

/** Caption shown next to the toggle (FR-018). */
export const VERSION_CAPTION =
  "All versions counts every update of a call, so one call can be counted more than once.";

/** Short labels drawn on the switch; the full labels are the radios' accessible names. */
const SHORT_LABELS: Record<VersionMode, string> = {
  latest: "Latest",
  all: "All versions",
};

/** Props for the version toggle. */
interface VersionToggleProps {
  /** The active mode. */
  value: VersionMode;
  /** Called with the mode the marketer picks. */
  onChange: (mode: VersionMode) => void;
}

/**
 * Two-segment switch for the version mode. Built from real radio inputs (visually hidden), so
 * arrow keys and screen readers work as for any radio group.
 * @param props - Active mode and change handler.
 * @returns The toggle.
 */
export default function VersionToggle({ value, onChange }: VersionToggleProps) {
  const id = useId();
  const modes: VersionMode[] = ["latest", "all"];
  return (
    <div
      role="radiogroup"
      aria-labelledby={`${id}-label`}
      aria-describedby={`${id}-caption`}
      className="seg"
    >
      <span id={`${id}-label`} className="seg-label">Count calls by</span>
      <span className="seg-track">
        {modes.map((mode) => (
          <label key={mode} className={value === mode ? "on" : undefined}>
            <input
              className="sr-only"
              type="radio"
              name={`${id}-version`}
              value={mode}
              aria-label={VERSION_MODE_LABELS[mode]}
              checked={value === mode}
              onChange={() => onChange(mode)}
            />
            {SHORT_LABELS[mode]}
          </label>
        ))}
      </span>
      <span className="seg-info" title={VERSION_CAPTION} aria-hidden="true">i</span>
      <span id={`${id}-caption`} className="sr-only">{VERSION_CAPTION}</span>
    </div>
  );
}
