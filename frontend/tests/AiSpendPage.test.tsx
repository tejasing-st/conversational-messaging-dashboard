/**
 * Tests for the AI spend page (spec 4 T036; FR-310 to FR-313).
 */
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import App from "../src/App";
import AiSpendPage from "../src/pages/AiSpendPage";
import { json } from "./SpendPage.test";

const UNAVAILABLE = "The dashboard can't reach the data right now. Please try again in a minute.";
const PURPOSES = [
  ["judge", "AI judge", 3, 0.33], ["rewrite", "Transcript rewrite", 1, 0.86],
  ["question", "Questions", 2, 0.01], ["insights", "AI takeaways", 0, 0],
  ["call_summary", "Call summaries", 0, 0],
] as const;

/**
 * A SpendReport.
 * @param overrides - Fields to replace.
 * @returns The report.
 */
function report(overrides: Record<string, unknown> = {}) {
  return {
    as_of: "2026-12-29T14:03:00Z", logged_usd: 1.2, outside_usd: 3.5, total_usd: 4.7,
    cap_usd: 250, left_usd: 245.3,
    by_purpose: PURPOSES.map(([key, label, calls, cost]) => ({ key, label, calls, input_tokens: calls * 1000, output_tokens: calls * 100, cost_usd: cost })),
    by_model: [{ key: "claude-sonnet-5-6", label: "claude-sonnet-5-6", calls: 6, input_tokens: 6000, output_tokens: 600, cost_usd: 1.2 }],
    recent: Array.from({ length: 20 }, (_, i) => ({ id: 100 - i, at: "2026-12-29T14:00:00Z", model: "claude-sonnet-5-6",
      purpose: "question", purpose_label: "Questions from the service", input_tokens: 1000, output_tokens: 100,
      cost_usd: 0.004, call_id: null })),
    ...overrides,
  };
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("AI spend page", () => {
  it("is the last page link, with Upload data pushed to the right end of the bar", () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>(() => {})));
    render(<App />);
    const buttons = within(screen.getByRole("navigation", { name: "Main" })).getAllByRole("button");
    const labels = buttons.map((button) => button.textContent);
    expect(labels.at(-2)).toBe("AI spend");
    expect(labels.at(-1)).toBe("Upload data");
    expect(buttons.at(-1)).toHaveClass("tab-end");
  });

  it("shows Loading… while fetching", () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>(() => {})));
    render(<AiSpendPage />);
    expect(screen.getByText("Loading…")).toBeInTheDocument();
  });

  it("shows the totals block, purpose and model tables, and the 20 recent calls", async () => {
    const fetchMock = vi.fn().mockImplementation(() => Promise.resolve(json(200, report())));
    vi.stubGlobal("fetch", fetchMock);
    render(<AiSpendPage />);
    const totals = await screen.findByRole("region", { name: "Totals" });
    expect(within(totals).getByText("$4.70")).toBeInTheDocument();
    expect(within(totals).getByText("Spend outside the app")).toBeInTheDocument();
    expect(within(totals).getByText("$3.50")).toBeInTheDocument();
    expect(within(totals).getByText("$250.00")).toBeInTheDocument();
    expect(within(totals).getByText("$245.30")).toBeInTheDocument();
    const purposes = screen.getByRole("table", { name: "By purpose" });
    expect(within(purposes).getAllByRole("row")).toHaveLength(6);
    expect(within(purposes).getByText("Call summaries")).toBeInTheDocument();
    const models = screen.getByRole("table", { name: "By model" });
    expect(within(models).getAllByText("claude-sonnet-5-6").length).toBe(1);
    const recent = screen.getByRole("table", { name: "Recent AI calls" });
    expect(within(recent).getAllByRole("row")).toHaveLength(21);
    // The purpose label is shown as the service sends it; the UI keeps no label list of its own.
    expect(within(recent).getAllByText("Questions from the service")).toHaveLength(20);
    expect(fetchMock.mock.calls[0][0]).toMatch(/\/api\/ai\/spend$/);
  });

  it("downloads the markdown report", async () => {
    const fetchMock = vi.fn((url: string) => Promise.resolve(url.endsWith("/report.md")
      ? new Response("# AI spend", { status: 200, headers: { "content-type": "text/markdown" } })
      : json(200, report())));
    vi.stubGlobal("fetch", fetchMock);
    const createUrl = vi.fn(() => "blob:report");
    vi.stubGlobal("URL", Object.assign(URL, { createObjectURL: createUrl, revokeObjectURL: vi.fn() }));
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    render(<AiSpendPage />);
    await userEvent.click(await screen.findByRole("button", { name: "Download report" }));
    expect(fetchMock.mock.calls.some(([url]) => url.endsWith("/api/ai/spend/report.md"))).toBe(true);
    await vi.waitFor(() => expect(click).toHaveBeenCalled());
    expect(createUrl).toHaveBeenCalled();
  });

  it("shows zeros and a no-calls line for an empty log", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, report({
      logged_usd: 0, outside_usd: 0, total_usd: 0, left_usd: 250, by_model: [], recent: [],
      by_purpose: PURPOSES.map(([key, label]) => ({ key, label, calls: 0, input_tokens: 0, output_tokens: 0, cost_usd: 0 })) })))));
    render(<AiSpendPage />);
    expect(await screen.findByText("No AI calls yet.")).toBeInTheDocument();
    const totals = screen.getByRole("region", { name: "Totals" });
    expect(within(totals).getByText("Left").nextSibling).toHaveTextContent("$250.00");
    expect(within(totals).getByText("Total").nextSibling).toHaveTextContent("$0.00");
  });

  it("shows the error with Try again when the AI service is down", async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(json(502, { message: UNAVAILABLE, details: { service: "AI" } }))
      .mockResolvedValueOnce(json(200, report()));
    vi.stubGlobal("fetch", fetchMock);
    render(<AiSpendPage />);
    expect(await screen.findByText(UNAVAILABLE)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("region", { name: "Totals" })).toBeInTheDocument();
  });

  it("needs no key: it never asks for the AI status", async () => {
    const fetchMock = vi.fn().mockImplementation(() => Promise.resolve(json(200, report())));
    vi.stubGlobal("fetch", fetchMock);
    render(<AiSpendPage />);
    await screen.findByRole("region", { name: "Totals" });
    expect(fetchMock.mock.calls.every(([url]) => !(url as string).endsWith("/api/ai/status"))).toBe(true);
  });
});
