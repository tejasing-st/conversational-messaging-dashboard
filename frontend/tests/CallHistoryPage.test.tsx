/**
 * Tests for the Call History page (task T065, spec FR-019, FR-020c): call ID input, loading
 * message, versions in order, changed fields highlighted, not-found message, "Try again".
 */
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import CallHistoryPage from "../src/pages/CallHistoryPage";

const UNAVAILABLE = "The dashboard can't reach the data right now. Please try again in a minute.";

/**
 * Display-ready fields for one version.
 * @param outcome - Outcome display text.
 * @returns The fields object.
 */
function fields(outcome: string) {
  return {
    "Start time": "Oct 14, 2026 21:40:19 UTC",
    Duration: "6m 30s",
    Campaign: "No campaign",
    Outcome: outcome,
    Revenue: "—",
  };
}

/** A two-version history like the brief's call c_000113. */
const HISTORY = {
  call_id: "c_000113",
  versions: [
    { updated_at: "2026-10-14T21:47:04Z", fields: fields("Unknown / not yet classified"), changed_fields: [] },
    { updated_at: "2026-10-16T21:12:26Z", fields: fields("Qualified lead"), changed_fields: ["Outcome"] },
  ],
};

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
 * Type a call ID and press the search button.
 * @param user - user-event instance.
 * @param id - Text to type.
 */
async function search(user: ReturnType<typeof userEvent.setup>, id: string) {
  await user.type(screen.getByLabelText("Call ID"), id);
  await user.click(screen.getByRole("button", { name: "Show history" }));
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("CallHistoryPage", () => {
  it("does not search until an ID is typed", () => {
    render(<CallHistoryPage />);
    expect(screen.getByRole("button", { name: "Show history" })).toBeDisabled();
  });

  it("asks the gateway for the trimmed, encoded call ID", async () => {
    const fetchMock = vi.fn().mockImplementation(() => Promise.resolve(json(200, HISTORY)));
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<CallHistoryPage />);
    await search(user, "  c_000113  ");
    await screen.findAllByRole("region", { name: /Version/ });
    expect(fetchMock.mock.calls[0][0]).toMatch(/\/api\/calls\/c_000113\/history$/);
  });

  it("encodes special characters in the ID", async () => {
    const fetchMock = vi.fn().mockImplementation(() => Promise.resolve(json(200, { call_id: "a/b", versions: [] })));
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<CallHistoryPage />);
    await search(user, "a/b");
    expect(fetchMock.mock.calls[0][0]).toMatch(/\/api\/calls\/a%2Fb\/history$/);
  });

  it("shows Loading… while fetching", async () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>(() => {})));
    const user = userEvent.setup();
    render(<CallHistoryPage />);
    await search(user, "c_000113");
    expect(screen.getByText("Loading…")).toBeInTheDocument();
  });

  it("lists versions in order with their update time", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, HISTORY))));
    const user = userEvent.setup();
    render(<CallHistoryPage />);
    await search(user, "c_000113");
    const versions = await screen.findAllByRole("region", { name: /Version/ });
    expect(versions).toHaveLength(2);
    expect(versions[0]).toHaveAccessibleName("Version 1 of 2: updated Oct 14, 2026 21:47:04 UTC");
    expect(versions[1]).toHaveAccessibleName("Version 2 of 2: updated Oct 16, 2026 21:12:26 UTC");
    expect(screen.getByText("2 versions of call c_000113")).toBeInTheDocument();
  });

  it("highlights only the changed fields", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, HISTORY))));
    const user = userEvent.setup();
    render(<CallHistoryPage />);
    await search(user, "c_000113");
    const versions = await screen.findAllByRole("region", { name: /Version/ });

    expect(within(versions[0]).getByText("First version")).toBeInTheDocument();
    expect(within(versions[0]).queryByText("Changed")).not.toBeInTheDocument();

    const changedRows = within(versions[1])
      .getAllByRole("row")
      .filter((row) => row.getAttribute("data-changed") === "true");
    expect(changedRows).toHaveLength(1);
    expect(changedRows[0]).toHaveTextContent("Outcome");
    expect(changedRows[0]).toHaveTextContent("Qualified lead");
    expect(changedRows[0]).toHaveTextContent("Changed");
    expect(within(versions[1]).getByText("Changed: Outcome")).toBeInTheDocument();
  });

  it("shows the plain not-found message without Try again", async () => {
    const problem = { message: "No call found with ID 'c_404'. Check the ID and try again.", details: null };
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(404, problem))));
    const user = userEvent.setup();
    render(<CallHistoryPage />);
    await search(user, "c_404");
    expect(await screen.findByRole("alert")).toHaveTextContent(problem.message);
    expect(screen.queryByRole("button", { name: "Try again" })).not.toBeInTheDocument();
  });

  it("shows the FR-020c message with Try again on 502, which searches again", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(json(502, { message: UNAVAILABLE, details: { service: "Analytics" } }))
      .mockResolvedValueOnce(json(200, HISTORY));
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<CallHistoryPage />);
    await search(user, "c_000113");
    expect(await screen.findByRole("alert")).toHaveTextContent(UNAVAILABLE);
    await user.click(screen.getByRole("button", { name: "Try again" }));
    await screen.findAllByRole("region", { name: /Version/ });
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });
});

/**
 * Let pending promises and re-renders finish.
 * @returns Nothing; resolves after a short wait.
 */
async function waitForSettled() {
  await new Promise((resolve) => setTimeout(resolve, 20));
}

describe("CallHistoryPage AI summary (spec 4 T056)", () => {
  const OFF = "AI summaries are off. Add a Claude key to turn them on.";
  const CAP = "AI spend has reached the $250 cap. Nothing else will be sent.";
  const SUMMARY = {
    call_id: "c_000113", updated_at: "2026-10-16T21:12:26Z",
    summary: "The caller asked about a repair and became a qualified lead.",
    went_well: ["Friendly greeting", "Asked about the problem"], could_be_better: ["Offer a booking time"],
    cached: false, cost_usd: 0.003,
  };

  /**
   * A fetch mock answering history, status and summary requests.
   * @param opts - History flag, status overrides and summary responses in order.
   * @returns The mock.
   */
  function mockFetch(opts: {
    conversation?: boolean; status?: Record<string, unknown>; summaries?: (() => Response)[];
    statusFailures?: number;
  } = {}) {
    const summaries = [...(opts.summaries ?? [])];
    let statusFailures = opts.statusFailures ?? 0;
    return vi.fn((url: string) => {
      if (url.endsWith("/api/ai/status")) {
        if (statusFailures > 0) {
          statusFailures -= 1;
          return Promise.resolve(json(502, { message: UNAVAILABLE, details: { service: "AI" } }));
        }
        return Promise.resolve(json(200, { ai_enabled: true, cap_reached: false, limit_reached: false, ...opts.status }));
      }
      if (url.endsWith("/api/ai/call-summaries")) {
        const next = summaries.shift();
        return next ? Promise.resolve(next()) : new Promise<Response>(() => {});
      }
      return Promise.resolve(json(200, { ...HISTORY, has_conversation: opts.conversation ?? true }));
    });
  }

  it("shows no button and the no-conversation line when the call has no conversation", async () => {
    vi.stubGlobal("fetch", mockFetch({ conversation: false }));
    const user = userEvent.setup();
    render(<CallHistoryPage />);
    await search(user, "c_000113");
    expect(await screen.findByText("No conversation data for this call.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Summarise this call" })).toBeNull();
  });

  it("shows the summary, what went well and what could be better under the AI label", async () => {
    const mock = mockFetch({ summaries: [() => json(200, SUMMARY)] });
    vi.stubGlobal("fetch", mock);
    const user = userEvent.setup();
    render(<CallHistoryPage />);
    await search(user, "c_000113");
    await user.click(await screen.findByRole("button", { name: "Summarise this call" }));
    const panel = await screen.findByRole("region", { name: "AI summary" });
    expect(within(panel).getByText(SUMMARY.summary)).toBeInTheDocument();
    expect(within(panel).getByText("What went well")).toBeInTheDocument();
    expect(within(panel).getByText("Friendly greeting")).toBeInTheDocument();
    expect(within(panel).getByText("What could be better")).toBeInTheDocument();
    expect(within(panel).getByText("Offer a booking time")).toBeInTheDocument();
    expect(within(panel).getByLabelText("This text was written by AI")).toBeInTheDocument();
    const call = mock.mock.calls.find(([url]) => url.endsWith("/api/ai/call-summaries")) as unknown as [string, RequestInit];
    expect(JSON.parse(call[1].body as string)).toEqual({ call_id: "c_000113" });
  });

  it("says when the summary was saved", async () => {
    vi.stubGlobal("fetch", mockFetch({ summaries: [() => json(200, { ...SUMMARY, cached: true, cost_usd: 0 })] }));
    const user = userEvent.setup();
    render(<CallHistoryPage />);
    await search(user, "c_000113");
    await user.click(await screen.findByRole("button", { name: "Summarise this call" }));
    expect(await screen.findByText(/Saved summary for this version/)).toBeInTheDocument();
  });

  it("shows the no-key text instead of the button", async () => {
    vi.stubGlobal("fetch", mockFetch({ status: { ai_enabled: false } }));
    const user = userEvent.setup();
    render(<CallHistoryPage />);
    await search(user, "c_000113");
    expect(await screen.findByText(OFF)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Summarise this call" })).toBeNull();
  });

  it("uses cap_reached, not limit_reached, for the cap message", async () => {
    vi.stubGlobal("fetch", mockFetch({ status: { limit_reached: true, cap_reached: true } }));
    const user = userEvent.setup();
    render(<CallHistoryPage />);
    await search(user, "c_000113");
    expect(await screen.findByText(CAP)).toBeInTheDocument();
  });

  it("at the cap loads and shows the saved summary under the cap message", async () => {
    vi.stubGlobal("fetch", mockFetch({ status: { cap_reached: true },
      summaries: [() => json(200, { ...SUMMARY, cached: true, cost_usd: 0 })] }));
    const user = userEvent.setup();
    render(<CallHistoryPage />);
    await search(user, "c_000113");
    expect(await screen.findByText(SUMMARY.summary)).toBeInTheDocument();
    expect(screen.getByText(CAP)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Summarise this call" })).toBeNull();
  });

  it("at the cap with no saved summary shows only the cap message", async () => {
    vi.stubGlobal("fetch", mockFetch({ status: { cap_reached: true },
      summaries: [() => json(409, { message: CAP, details: null })] }));
    const user = userEvent.setup();
    render(<CallHistoryPage />);
    await search(user, "c_000113");
    const panel = await screen.findByRole("region", { name: "AI summary" });
    expect(await within(panel).findByText(CAP)).toBeInTheDocument();
    await waitForSettled();
    expect(within(panel).queryByRole("alert")).toBeNull();
    expect(within(panel).getAllByText(CAP)).toHaveLength(1);
  });

  it("shows can't reach with Try again when the AI status can't be loaded", async () => {
    vi.stubGlobal("fetch", mockFetch({ statusFailures: 1 }));
    const user = userEvent.setup();
    render(<CallHistoryPage />);
    await search(user, "c_000113");
    const panel = await screen.findByRole("region", { name: "AI summary" });
    expect(await within(panel).findByText(UNAVAILABLE)).toBeInTheDocument();
    await user.click(within(panel).getByRole("button", { name: "Try again" }));
    expect(await within(panel).findByRole("button", { name: "Summarise this call" })).toBeEnabled();
  });

  it("shows can't reach with Try again", async () => {
    vi.stubGlobal("fetch", mockFetch({ summaries: [
      () => json(502, { message: UNAVAILABLE, details: { service: "AI" } }),
      () => json(200, SUMMARY),
    ] }));
    const user = userEvent.setup();
    render(<CallHistoryPage />);
    await search(user, "c_000113");
    await user.click(await screen.findByRole("button", { name: "Summarise this call" }));
    const alert = await screen.findByText(UNAVAILABLE);
    expect(alert).toBeInTheDocument();
    await user.click(screen.getAllByRole("button", { name: "Try again" }).at(-1) as HTMLElement);
    expect(await screen.findByText(SUMMARY.summary)).toBeInTheDocument();
  });
});
