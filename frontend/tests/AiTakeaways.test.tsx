/**
 * Tests for the AI takeaways panel (spec 4 T047; FR-314 to FR-317, FR-325).
 */
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import AiTakeaways, { TAKEAWAYS_LOADING } from "../src/components/AiTakeaways";
import { json } from "./SpendPage.test";

const UNAVAILABLE = "The dashboard can't reach the data right now. Please try again in a minute.";
const OFF = "AI takeaways are off. Add a Claude key to turn them on.";
const CAP = "AI spend has reached the $250 cap. Nothing else will be sent.";
const UNCHECKED = "The AI answer could not be checked against the page, so no takeaways are shown.";

/**
 * AI status as the gateway returns it.
 * @param overrides - Fields to replace.
 * @returns The status.
 */
function status(overrides: Record<string, unknown> = {}) {
  return { ai_enabled: true, model: "claude-sonnet-5-6", judge_spend_usd: 0, judge_limit_usd: 15,
    total_spend_usd: 1, project_cap_usd: 250, limit_reached: false, cap_reached: false, message: null, ...overrides };
}

/**
 * A TakeawaysResult.
 * @param overrides - Fields to replace.
 * @returns The result.
 */
function result(overrides: Record<string, unknown> = {}) {
  return {
    status: "ok", dropped: 0, message: null, cached: false, cost_usd: 0.01,
    takeaways: [1, 2, 3].map((i) => ({
      statement: `Statement ${i}`, next_step: `Next step ${i}`,
      figures: [{ label: `Figure ${i}`, shown_value: `${i}0.0%` }] })),
    ...overrides,
  };
}

/**
 * A fetch mock answering status and takeaways in order.
 * @param statusBody - The status.
 * @param answers - Responses for each takeaways press.
 * @returns The mock.
 */
function mockFetch(statusBody: unknown, answers: (() => Response)[]) {
  return vi.fn((url: string) => {
    if (url.endsWith("/api/ai/status")) return Promise.resolve(json(200, statusBody));
    const next = answers.shift();
    return next ? Promise.resolve(next()) : new Promise<Response>(() => {});
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

/**
 * Open the side panel from its header button.
 * @returns Nothing; resolves once the panel is open.
 */
async function openPanel() {
  await userEvent.click(await screen.findByRole("button", { name: "AI takeaways" }));
}

describe("AI takeaways", () => {
  it("writes 3 takeaways as soon as the panel opens, with next steps and figures under the AI label", async () => {
    vi.stubGlobal("fetch", mockFetch(status(), [() => json(200, result())]));
    render(<AiTakeaways page="dashboard" versionMode="latest" />);
    await openPanel();
    const list = await screen.findByRole("list", { name: "AI takeaways" });
    const items = within(list).getAllByRole("listitem");
    expect(items).toHaveLength(3);
    expect(within(items[0]).getByText("Statement 1")).toBeInTheDocument();
    expect(within(items[0]).getByText("Next step 1")).toBeInTheDocument();
    expect(within(items[0]).getByText("Next step:")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Get AI takeaways" })).toBeNull();
    expect(within(items[0]).getByText("Figure 1: 10.0%")).toBeInTheDocument();
    expect(screen.getByLabelText("This text was written by AI")).toBeInTheDocument();
  });

  it("sends the page and its version mode", async () => {
    const mock = mockFetch(status(), [() => json(200, result())]);
    vi.stubGlobal("fetch", mock);
    render(<AiTakeaways page="spend" versionMode="all" />);
    await openPanel();
    await screen.findByRole("list", { name: "AI takeaways" });
    const call = mock.mock.calls.find(([url]) => url.endsWith("/api/ai/takeaways")) as unknown as [string, RequestInit];
    expect(JSON.parse(call[1].body as string)).toEqual({ page: "spend", version_mode: "all" });
  });

  it("says when the answer was saved and cost nothing", async () => {
    vi.stubGlobal("fetch", mockFetch(status(), [() => json(200, result({ cached: true, cost_usd: 0 }))]));
    render(<AiTakeaways page="dashboard" versionMode="latest" />);
    await openPanel();
    expect(await screen.findByText(/Saved takeaways for this data/)).toBeInTheDocument();
  });

  it("shows the unchecked message and lets the marketer retry", async () => {
    vi.stubGlobal("fetch", mockFetch(status(), [
      () => json(200, result({ status: "unchecked", takeaways: [], dropped: 2, message: UNCHECKED })),
      () => json(200, result()),
    ]));
    render(<AiTakeaways page="dashboard" versionMode="latest" />);
    await openPanel();
    expect(await screen.findByText(UNCHECKED)).toBeInTheDocument();
    expect(screen.queryByRole("list", { name: "AI takeaways" })).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("list", { name: "AI takeaways" })).toBeInTheDocument();
  });

  it("with no key replaces the button with the off text and sends nothing", async () => {
    const mock = mockFetch(status({ ai_enabled: false }), []);
    vi.stubGlobal("fetch", mock);
    render(<AiTakeaways page="dashboard" versionMode="latest" />);
    expect(await screen.findByText(OFF)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "AI takeaways" })).toBeNull();
    expect(mock.mock.calls.some(([url]) => url.endsWith("/api/ai/takeaways"))).toBe(false);
  });

  it("at the cap still shows saved takeaways, with the cap message", async () => {
    vi.stubGlobal("fetch", mockFetch(status({ cap_reached: true }), [() => json(200, result({ cached: true, cost_usd: 0 }))]));
    render(<AiTakeaways page="dashboard" versionMode="latest" />);
    await openPanel();
    expect(await screen.findByRole("list", { name: "AI takeaways" })).toBeInTheDocument();
    expect(screen.getByText(CAP)).toBeInTheDocument();
  });

  it("at the cap with nothing saved shows the cap message and no Try again", async () => {
    vi.stubGlobal("fetch", mockFetch(status({ cap_reached: true }), [() => json(409, { message: CAP, details: null })]));
    render(<AiTakeaways page="dashboard" versionMode="latest" />);
    await openPanel();
    expect(await screen.findByRole("alert")).toHaveTextContent(CAP);
    expect(screen.queryByRole("button", { name: "Try again" })).toBeNull();
  });

  it("uses cap_reached, not limit_reached, for the cap message", async () => {
    vi.stubGlobal("fetch", mockFetch(status({ limit_reached: true }), []));
    const { unmount } = render(<AiTakeaways page="dashboard" versionMode="latest" />);
    await openPanel();
    expect(await screen.findByText(TAKEAWAYS_LOADING)).toBeInTheDocument();
    expect(screen.queryByText(CAP)).toBeNull();
    unmount();
    vi.stubGlobal("fetch", mockFetch(status({ limit_reached: true, cap_reached: true }), []));
    render(<AiTakeaways page="dashboard" versionMode="latest" />);
    await openPanel();
    expect(await screen.findByText(CAP)).toBeInTheDocument();
  });

  it("shows can't reach with Try again", async () => {
    vi.stubGlobal("fetch", mockFetch(status(), [
      () => json(502, { message: UNAVAILABLE, details: { service: "AI" } }),
      () => json(200, result()),
    ]));
    render(<AiTakeaways page="dashboard" versionMode="latest" />);
    await openPanel();
    expect(await screen.findByText(UNAVAILABLE)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("list", { name: "AI takeaways" })).toBeInTheDocument();
  });

  it("shows a loading line while the AI works", async () => {
    vi.stubGlobal("fetch", mockFetch(status(), []));
    render(<AiTakeaways page="dashboard" versionMode="latest" />);
    await openPanel();
    expect(await screen.findByText("Writing takeaways…")).toBeInTheDocument();
  });

  it("is closed until the header button opens it, then opens on the right", async () => {
    vi.stubGlobal("fetch", mockFetch(status(), []));
    render(<AiTakeaways page="dashboard" versionMode="latest" />);
    const toggle = await screen.findByRole("button", { name: "AI takeaways" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("complementary", { name: "AI takeaways panel" })).toBeNull();
    await userEvent.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    const panel = screen.getByRole("complementary", { name: "AI takeaways panel" });
    expect(panel).toHaveClass("side-panel");
    expect(document.body).toHaveClass("side-panel-open");
  });

  it("closes with the Close button or Escape and keeps its takeaways", async () => {
    vi.stubGlobal("fetch", mockFetch(status(), [() => json(200, result())]));
    render(<AiTakeaways page="dashboard" versionMode="latest" />);
    await openPanel();
    await screen.findByRole("list", { name: "AI takeaways" });
    await userEvent.click(screen.getByRole("button", { name: "Close AI takeaways" }));
    expect(screen.queryByRole("complementary", { name: "AI takeaways panel" })).toBeNull();
    expect(document.body).not.toHaveClass("side-panel-open");
    await openPanel();
    expect(screen.getByRole("list", { name: "AI takeaways" })).toBeInTheDocument();
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByRole("complementary", { name: "AI takeaways panel" })).toBeNull();
  });

  it("sends the agent filter on the Paths page only", async () => {
    const mock = mockFetch(status(), [() => json(200, result())]);
    vi.stubGlobal("fetch", mock);
    render(<AiTakeaways page="paths" versionMode="latest" agentType="ai" />);
    await openPanel();
    await screen.findByRole("list", { name: "AI takeaways" });
    const call = mock.mock.calls.find(([url]) => url.endsWith("/api/ai/takeaways")) as unknown as [string, RequestInit];
    expect(JSON.parse(call[1].body as string)).toEqual({ page: "paths", version_mode: "latest", agent_type: "ai" });
  });

  it("clears old takeaways when the agent filter changes", async () => {
    vi.stubGlobal("fetch", mockFetch(status(), [() => json(200, result())]));
    const { rerender } = render(<AiTakeaways page="paths" versionMode="latest" agentType="all" />);
    await openPanel();
    await screen.findByRole("list", { name: "AI takeaways" });
    rerender(<AiTakeaways page="paths" versionMode="latest" agentType="human" />);
    expect(screen.queryByRole("list", { name: "AI takeaways" })).toBeNull();
  });

  it("removes the page shift when the page unmounts with the panel open", async () => {
    vi.stubGlobal("fetch", mockFetch(status(), []));
    const { unmount } = render(<AiTakeaways page="scoring" versionMode="latest" />);
    await openPanel();
    expect(document.body).toHaveClass("side-panel-open");
    unmount();
    expect(document.body).not.toHaveClass("side-panel-open");
  });

  it("reopening keeps the takeaways and sends no new request", async () => {
    const mock = mockFetch(status(), [() => json(200, result())]);
    vi.stubGlobal("fetch", mock);
    render(<AiTakeaways page="dashboard" versionMode="latest" />);
    await openPanel();
    await screen.findByRole("list", { name: "AI takeaways" });
    await userEvent.click(screen.getByRole("button", { name: "Close AI takeaways" }));
    await openPanel();
    await screen.findByRole("list", { name: "AI takeaways" });
    expect(mock.mock.calls.filter(([url]) => url.endsWith("/api/ai/takeaways"))).toHaveLength(1);
  });

  it("writes new takeaways when the version mode changes while open", async () => {
    const mock = mockFetch(status(), [() => json(200, result()), () => json(200, result())]);
    vi.stubGlobal("fetch", mock);
    const { rerender } = render(<AiTakeaways page="dashboard" versionMode="latest" />);
    await openPanel();
    await screen.findByRole("list", { name: "AI takeaways" });
    rerender(<AiTakeaways page="dashboard" versionMode="all" />);
    await screen.findByRole("list", { name: "AI takeaways" });
    const bodies = mock.mock.calls.filter(([url]) => url.endsWith("/api/ai/takeaways"))
      .map((c) => JSON.parse((c as unknown as [string, RequestInit])[1].body as string).version_mode);
    expect(bodies).toEqual(["latest", "all"]);
  });

  it("waits for the page's figures before writing takeaways", async () => {
    const mock = mockFetch(status(), [() => json(200, result())]);
    vi.stubGlobal("fetch", mock);
    const { rerender } = render(<AiTakeaways page="dashboard" versionMode="latest" available={false} />);
    await openPanel();
    expect(await screen.findByText(/no figures on this page yet/)).toBeInTheDocument();
    expect(mock.mock.calls.some(([url]) => url.endsWith("/api/ai/takeaways"))).toBe(false);
    rerender(<AiTakeaways page="dashboard" versionMode="latest" available />);
    expect(await screen.findByRole("list", { name: "AI takeaways" })).toBeInTheDocument();
  });

  it("does not retry a failed request on its own", async () => {
    const mock = mockFetch(status(), [() => json(502, { message: UNAVAILABLE, details: { service: "AI" } })]);
    vi.stubGlobal("fetch", mock);
    render(<AiTakeaways page="dashboard" versionMode="latest" />);
    await openPanel();
    expect(await screen.findByText(UNAVAILABLE)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Close AI takeaways" }));
    await openPanel();
    expect(await screen.findByText(UNAVAILABLE)).toBeInTheDocument();
    expect(mock.mock.calls.filter(([url]) => url.endsWith("/api/ai/takeaways"))).toHaveLength(1);
  });
});
