/**
 * Upload page (spec US1, FR-001 to FR-005b, FR-020c).
 *
 * One section per file type. The marketer picks a file, chooses Merge or Replace, and uploads.
 * All checking happens in the backend: this page only sends the file through the gateway and
 * shows the summary or the plain-language error it gets back.
 */
import { useId, useState } from "react";

import { ApiError, apiPostFile } from "../api/client";
import type { components } from "../api/types";

type FileType = components["schemas"]["FileType"];
type UploadMode = components["schemas"]["UploadMode"];
type UploadSummary = components["schemas"]["UploadSummary"];
type UploadIssue = components["schemas"]["UploadIssue"];

/** The file types the marketer can upload, with their section titles. */
const FILE_TYPES: { type: FileType; title: string; hint: string }[] = [
  { type: "calls", title: "Calls", hint: "calls.csv: one row per call version" },
  { type: "campaigns", title: "Campaigns", hint: "campaigns.csv: campaign names and budgets" },
  { type: "locations", title: "Locations", hint: "locations.csv: office names and time zones" },
  { type: "conversations", title: "Conversations", hint: "conversations.csv: steps, objection and transcript per call" },
  { type: "agents", title: "Agents", hint: "agents.csv: agent names and type (human or ai)" },
];

/** Plain labels for the two load modes (FR-002). */
const MODES: { mode: UploadMode; label: string }[] = [
  { mode: "merge", label: "Merge: add to the data already loaded" },
  { mode: "replace", label: "Replace: remove this kind of data first, then load the file" },
];

/** Plain labels for issue severities. */
const SEVERITY_LABELS: Record<UploadIssue["severity"], string> = {
  skipped: "Skipped",
  warning: "Warning",
};

/**
 * Upload page: one upload section per file type.
 * @returns The page.
 */
export default function UploadPage() {
  return (
    <div>
      <h2>Upload data</h2>
      <p>
        Upload your calls, campaigns, locations, conversations and agents files. For each file, choose whether to merge it
        with what is already loaded or replace it.
      </p>
      {FILE_TYPES.map((item) => (
        <UploadSection key={item.type} type={item.type} title={item.title} hint={item.hint} />
      ))}
    </div>
  );
}

/** Props for one upload section. */
interface UploadSectionProps {
  /** File type sent to the gateway. */
  type: FileType;
  /** Section heading, e.g. "Calls". */
  title: string;
  /** Short description of the expected file. */
  hint: string;
}

/**
 * One file type's picker, mode choice, upload button and result.
 * @param props - The file type, its title and hint.
 * @returns The section.
 */
function UploadSection({ type, title, hint }: UploadSectionProps) {
  const id = useId();
  const [file, setFile] = useState<File | null>(null);
  const [mode, setMode] = useState<UploadMode | null>(null);
  const [processing, setProcessing] = useState(false);
  const [summary, setSummary] = useState<UploadSummary | null>(null);
  const [error, setError] = useState<ApiError | null>(null);

  /** Send the chosen file to the gateway and store the result or error. */
  async function upload() {
    if (!file || !mode) return;
    setProcessing(true);
    setSummary(null);
    setError(null);
    try {
      setSummary(await apiPostFile<UploadSummary>(`/api/uploads/${type}?mode=${mode}`, file));
    } catch (caught) {
      setError(caught instanceof ApiError ? caught : new ApiError(0, String(caught)));
    } finally {
      setProcessing(false);
    }
  }

  return (
    <section
      aria-labelledby={`${id}-title`}
      style={{ border: "1px solid var(--line)", borderRadius: 8, padding: 16, marginBottom: 16 }}
    >
      <h3 id={`${id}-title`} style={{ marginTop: 0 }}>
        {title}
      </h3>
      <p style={{ color: "#555", marginTop: 0 }}>{hint}</p>

      <label htmlFor={`${id}-file`}>Choose file</label>{" "}
      <input
        id={`${id}-file`}
        type="file"
        accept=".csv,text/csv"
        onChange={(event) => setFile(event.target.files?.[0] ?? null)}
      />

      <fieldset style={{ border: "none", padding: 0, margin: "12px 0" }}>
        <legend>How should this file be added?</legend>
        {MODES.map((option) => (
          <div key={option.mode}>
            <input
              id={`${id}-${option.mode}`}
              type="radio"
              name={`${id}-mode`}
              value={option.mode}
              checked={mode === option.mode}
              onChange={() => setMode(option.mode)}
            />{" "}
            <label htmlFor={`${id}-${option.mode}`}>{option.label}</label>
          </div>
        ))}
      </fieldset>

      <button type="button" className="primary" disabled={!file || !mode || processing} onClick={upload}>
        Upload
      </button>

      {processing && <p>Processing…</p>}
      {error && <UploadError error={error} onRetry={upload} />}
      {summary && <UploadResult summary={summary} />}
    </section>
  );
}

/**
 * The plain-language error for a failed upload, with "Try again" when the backend is down.
 * @param props - The error and a retry callback.
 * @returns The error message.
 */
function UploadError({ error, onRetry }: { error: ApiError; onRetry: () => void }) {
  return (
    <div role="alert" style={{ color: "#a40000", marginTop: 12 }}>
      <p>{error.message}</p>
      {error.isUnavailable && (
        <button type="button" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  );
}

/**
 * The upload summary: totals and the issues returned (FR-005).
 * @param props - The summary from the gateway.
 * @returns The totals and issue table.
 */
function UploadResult({ summary }: { summary: UploadSummary }) {
  return (
    <div style={{ marginTop: 12 }}>
      <div role="status">
        <p style={{ margin: "4px 0" }}>Rows loaded: {summary.rows_loaded.toLocaleString("en-US")}</p>
        <p style={{ margin: "4px 0" }}>
          Ignored as repeats: {summary.rows_ignored_as_repeats.toLocaleString("en-US")}
        </p>
        <p style={{ margin: "4px 0" }}>Rows skipped: {summary.rows_skipped.toLocaleString("en-US")}</p>
        <p style={{ margin: "4px 0" }}>
          Loaded with a warning: {summary.warnings.toLocaleString("en-US")}
        </p>
      </div>
      {summary.issues.length > 0 && (
        <>
          {summary.issues_total > summary.issues.length && (
            <p>
              Showing first {summary.issues.length.toLocaleString("en-US")} of{" "}
              {summary.issues_total.toLocaleString("en-US")} issues.
            </p>
          )}
          <table style={{ borderCollapse: "collapse", width: "100%" }}>
            <thead>
              <tr>
                <th style={cellStyle}>Line</th>
                <th style={cellStyle}>Type</th>
                <th style={cellStyle}>Details</th>
              </tr>
            </thead>
            <tbody>
              {summary.issues.map((issue, index) => (
                <tr key={index}>
                  <td style={cellStyle}>{issue.row_number ?? "Whole file"}</td>
                  <td style={cellStyle}>{SEVERITY_LABELS[issue.severity]}</td>
                  <td style={cellStyle}>{issue.reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </div>
  );
}

/** Shared table cell style. */
const cellStyle = { borderBottom: "1px solid #eee", padding: "4px 8px", textAlign: "left" } as const;
