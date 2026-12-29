/**
 * Tests for the Upload page (task T031): file picker per type, required Merge/Replace choice,
 * "Processing…" message, upload summary with issues, plain errors and the FR-020c "Try again".
 */
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import UploadPage from "../src/pages/UploadPage";

const UNAVAILABLE = "The dashboard can't reach the data right now. Please try again in a minute.";

/**
 * Build an UploadSummary-shaped response body.
 * @param overrides - Fields to change from the defaults.
 * @returns The summary object.
 */
function summary(overrides: Record<string, unknown> = {}) {
  return {
    upload_id: 1,
    file_type: "calls",
    mode: "merge",
    uploaded_at: "2026-12-28T10:00:00Z",
    rows_loaded: 4,
    rows_ignored_as_repeats: 1,
    rows_skipped: 2,
    warnings: 1,
    issues_total: 3,
    issues: [
      { row_number: 3, severity: "skipped", reason: "The outcome 'converted' is not allowed." },
      { row_number: 5, severity: "skipped", reason: "duration_seconds must be zero or more." },
      { row_number: 6, severity: "warning", reason: "Booked call has no revenue." },
    ],
    ...overrides,
  };
}

/**
 * Create a fetch Response with a JSON body.
 * @param status - HTTP status.
 * @param body - JSON body.
 * @returns The Response.
 */
function json(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

/**
 * Render the page and return the Calls section with a user-event instance.
 * @returns The section element and the user-event instance.
 */
function setup() {
  const user = userEvent.setup();
  render(<UploadPage />);
  const section = screen.getByRole("region", { name: "Calls" });
  return { user, section };
}

/**
 * Pick a file and a mode in a section, then press its Upload button.
 * @param user - user-event instance.
 * @param section - The file type's section.
 * @param mode - "Merge" or "Replace".
 */
async function pickAndUpload(
  user: ReturnType<typeof userEvent.setup>,
  section: HTMLElement,
  mode: "Merge" | "Replace" = "Merge",
) {
  const file = new File(["call_id\nc_1\n"], "calls.csv", { type: "text/csv" });
  await user.upload(within(section).getByLabelText("Choose file"), file);
  await user.click(within(section).getByRole("radio", { name: new RegExp(mode) }));
  await user.click(within(section).getByRole("button", { name: "Upload" }));
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("UploadPage", () => {
  it("shows one section per file type, each with a file picker and Merge/Replace", () => {
    render(<UploadPage />);
    for (const name of ["Calls", "Campaigns", "Locations"]) {
      const section = screen.getByRole("region", { name });
      expect(within(section).getByLabelText("Choose file")).toBeInTheDocument();
      expect(within(section).getByRole("radio", { name: /Merge/ })).not.toBeChecked();
      expect(within(section).getByRole("radio", { name: /Replace/ })).not.toBeChecked();
    }
  });

  it("keeps Upload disabled until both a file and a mode are chosen", async () => {
    const { user, section } = setup();
    const button = within(section).getByRole("button", { name: "Upload" });
    expect(button).toBeDisabled();
    await user.upload(
      within(section).getByLabelText("Choose file"),
      new File(["x"], "calls.csv", { type: "text/csv" }),
    );
    expect(button).toBeDisabled();
    await user.click(within(section).getByRole("radio", { name: /Replace/ }));
    expect(button).toBeEnabled();
  });

  it("sends the file to the gateway with the chosen type and mode", async () => {
    const fetchMock = vi.fn().mockImplementation(() => Promise.resolve(json(200, summary())));
    vi.stubGlobal("fetch", fetchMock);
    const { user, section } = setup();
    await pickAndUpload(user, section, "Replace");
    await within(section).findByText(/Rows loaded/);
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toMatch(/\/api\/uploads\/calls\?mode=replace$/);
    expect(init.method).toBe("POST");
    expect((init.body as FormData).get("file")).toBeInstanceOf(File);
  });

  it("shows Processing… while the upload runs", async () => {
    let finish: (r: Response) => void = () => {};
    vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>((resolve) => (finish = resolve))));
    const { user, section } = setup();
    await pickAndUpload(user, section);
    expect(within(section).getByText("Processing…")).toBeInTheDocument();
    finish(json(200, summary()));
    await within(section).findByText(/Rows loaded/);
    expect(within(section).queryByText("Processing…")).not.toBeInTheDocument();
  });

  it("shows the totals and the issues returned", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, summary()))));
    const { user, section } = setup();
    await pickAndUpload(user, section);
    const result = await within(section).findByRole("status");
    expect(result).toHaveTextContent("Rows loaded: 4");
    expect(result).toHaveTextContent("Ignored as repeats: 1");
    expect(result).toHaveTextContent("Rows skipped: 2");
    expect(result).toHaveTextContent("Loaded with a warning: 1");
    const rows = within(within(section).getByRole("table")).getAllByRole("row");
    expect(rows).toHaveLength(4); // header + 3 issues
    expect(rows[1]).toHaveTextContent("3");
    expect(rows[1]).toHaveTextContent("Skipped");
    expect(rows[3]).toHaveTextContent("Warning");
    expect(rows[3]).toHaveTextContent("Booked call has no revenue.");
    expect(within(section).queryByText(/showing first 100/i)).not.toBeInTheDocument();
  });

  it("shows a file-level issue without a line number", async () => {
    const body = summary({
      issues_total: 1,
      issues: [{ row_number: null, severity: "warning", reason: "Extra columns ignored: notes." }],
    });
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, body))));
    const { user, section } = setup();
    await pickAndUpload(user, section);
    const rows = within(await within(section).findByRole("table")).getAllByRole("row");
    expect(rows[1]).toHaveTextContent("Whole file");
  });

  it("says only the first 100 issues are shown when there are more", async () => {
    const issues = Array.from({ length: 100 }, (_, n) => ({
      row_number: n + 2,
      severity: "skipped",
      reason: "Bad row.",
    }));
    const body = summary({ issues_total: 250, issues });
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, body))));
    const { user, section } = setup();
    await pickAndUpload(user, section);
    expect(await within(section).findByText("Showing first 100 of 250 issues.")).toBeInTheDocument();
  });

  it("shows the plain message from a rejected file", async () => {
    const problem = {
      message: "The calls file is missing required columns: outcome.",
      details: { missing_columns: ["outcome"] },
    };
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(422, problem))));
    const { user, section } = setup();
    await pickAndUpload(user, section);
    const alert = await within(section).findByRole("alert");
    expect(alert).toHaveTextContent("The calls file is missing required columns: outcome.");
    expect(within(section).queryByRole("button", { name: "Try again" })).not.toBeInTheDocument();
  });

  it("shows the FR-020c message with Try again on 502, and Try again re-sends", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(json(502, { message: UNAVAILABLE, details: { service: "Ingestion" } }))
      .mockResolvedValueOnce(json(200, summary()));
    vi.stubGlobal("fetch", fetchMock);
    const { user, section } = setup();
    await pickAndUpload(user, section);
    expect(await within(section).findByRole("alert")).toHaveTextContent(UNAVAILABLE);
    await user.click(within(section).getByRole("button", { name: "Try again" }));
    await within(section).findByText(/Rows loaded/);
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("shows the FR-020c message when the gateway cannot be reached at all", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    const { user, section } = setup();
    await pickAndUpload(user, section);
    expect(await within(section).findByRole("alert")).toHaveTextContent(UNAVAILABLE);
    expect(within(section).getByRole("button", { name: "Try again" })).toBeInTheDocument();
  });
});
