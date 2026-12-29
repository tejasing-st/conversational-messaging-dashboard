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
    const fetchMock = vi.fn().mockResolvedValue(json(200, HISTORY));
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<CallHistoryPage />);
    await search(user, "  c_000113  ");
    await screen.findAllByRole("region", { name: /Version/ });
    expect(fetchMock.mock.calls[0][0]).toMatch(/\/api\/calls\/c_000113\/history$/);
  });

  it("encodes special characters in the ID", async () => {
    const fetchMock = vi.fn().mockResolvedValue(json(200, { call_id: "a/b", versions: [] }));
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
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(json(200, HISTORY)));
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
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(json(200, HISTORY)));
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
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(json(404, problem)));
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
