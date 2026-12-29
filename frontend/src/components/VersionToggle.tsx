/**
 * Toggle between counting the latest version of each call and all versions (spec FR-018).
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

/** Props for the version toggle. */
interface VersionToggleProps {
  /** The active mode. */
  value: VersionMode;
  /** Called with the mode the marketer picks. */
  onChange: (mode: VersionMode) => void;
}

/**
 * Two radio buttons for the version mode, with the FR-018 caption.
 * @param props - Active mode and change handler.
 * @returns The toggle.
 */
export default function VersionToggle({ value, onChange }: VersionToggleProps) {
  const id = useId();
  const modes: VersionMode[] = ["latest", "all"];
  return (
    <fieldset style={{ border: "1px solid #ddd", borderRadius: 8, padding: 12, marginBottom: 16 }}>
      <legend>Count calls by</legend>
      <div style={{ display: "flex", gap: 16, flexWrap: "wrap" }}>
        {modes.map((mode) => (
          <span key={mode}>
            <input
              id={`${id}-${mode}`}
              type="radio"
              name={`${id}-version`}
              value={mode}
              checked={value === mode}
              onChange={() => onChange(mode)}
            />{" "}
            <label htmlFor={`${id}-${mode}`}>{VERSION_MODE_LABELS[mode]}</label>
          </span>
        ))}
      </div>
      <p style={{ color: "#555", margin: "8px 0 0", fontSize: 13 }}>{VERSION_CAPTION}</p>
    </fieldset>
  );
}
