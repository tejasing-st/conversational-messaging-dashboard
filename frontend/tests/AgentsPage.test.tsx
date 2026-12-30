/**
 * Tests for the Agents page (spec 3 T023; FR-207 to FR-209, FR-229 to FR-231).
 */
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import App from "../src/App";
import { CONFIDENCE_EXPLANATION } from "../src/components/ConfidenceBadge";
import AgentsPage from "../src/pages/AgentsPage";
import { json, withAiStatus } from "./SpendPage.test";

const UNAVAILABLE = "The dashboard can't reach the data right now. Please try again in a minute.";
const CAPTION = "Every rate is out of answered calls.";

/**
 * Build a rate Figure with a confidence badge.
 * @param numerator - Calls counted.
 * @param answered - Answered calls.
 * @returns The figure.
 */
function rate(numerator: number, answered: number) {
  if (answered === 0) {
    return { value: null, numerator, denominator: 0, denominator_label: "answered calls",
      note: "No answered calls yet", confidence: null };
  }
  const level = answered >= 100 ? "High" : answered >= 30 ? "Medium" : "Low";
  return {
    value: numerator / answered, numerator, denominator: answered,
    denominator_label: "answered calls", note: null,
    confidence: { level, reason: `${level}: based on ${answered} calls`, calls: answered, missing_outcome: 0 },
  };
}

/**
 * Rate fields for a group or row.
 * @param answered - Answered calls.
 * @param booked - Booked calls.
 * @returns The fields.
 */
function rates(answered: number, booked: number) {
  return {
    answered,
    booking_rate: rate(booked, answered),
    lead_rate: rate(booked, answered),
    non_lead_share: rate(0, answered),
    good_share: rate(booked, answered),
    ok_share: rate(0, answered),
    poor_share: rate(0, answered),
    no_conversation_share: rate(answered - booked, answered),
  };
}

/**
 * Build an AgentsView.
 * @param overrides - Fields to replace.
 * @returns The view.
 */
function agentsView(overrides: Record<string, unknown> = {}) {
  return {
    version_mode: "latest",
    has_data: true,
    empty_message: null,
    agents_file_loaded: true,
    note: null,
    groups: [
      { label: "Human agents", agents: 2, ...rates(183, 62) },
      { label: "AI agents", agents: 1, ...rates(22, 5) },
    ],
    rows: [
      { agent_id: "agt_01", label: "Dana Ruiz", type_label: "Human", locations: ["Northside"], ...rates(150, 50) },
      { agent_id: "agt_25", label: "AI Assistant 1", type_label: "AI", locations: ["Eastside"], ...rates(22, 5) },
      { agent_id: "agt_02", label: "agt_02", type_label: "Human", locations: [], ...rates(0, 0) },
    ],
    caption: CAPTION,
    ...overrides,
  };
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("Agents page", () => {
  it("has an Agents link right after Spend in the main navigation", () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>(() => {})));
    render(<App />);
    const labels = within(screen.getByRole("navigation", { name: "Main" }))
      .getAllByRole("button")
      .map((button) => button.textContent);
    expect(labels.indexOf("Agents")).toBe(labels.indexOf("Campaign spend") + 1);
  });

  it("shows Loading… while fetching", () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>(() => {})));
    render(<AgentsPage />);
    expect(screen.getByText("Loading…")).toBeInTheDocument();
  });

  it("shows a group card for Human and AI agents with captions and badges", async () => {
    const fetchMock = vi.fn().mockImplementation(() => Promise.resolve(json(200, agentsView())));
    vi.stubGlobal("fetch", withAiStatus(fetchMock));
    render(<AgentsPage />);
    const human = await screen.findByRole("region", { name: "Human agents" });
    expect(within(human).getByText("2 agents · 183 answered calls")).toBeInTheDocument();
    expect(within(human).getAllByText("62 of 183 answered calls").length).toBeGreaterThan(0);
    expect(within(human).getAllByText("High: based on 183 calls").length).toBeGreaterThan(0);
    const ai = screen.getByRole("region", { name: "AI agents" });
    expect(within(ai).getAllByText("Low: based on 22 calls").length).toBeGreaterThan(0);
    expect(fetchMock.mock.calls[0][0]).toMatch(/\/api\/metrics\/agents\?version_mode=latest$/);
  });

  it("lists every agent in the table, with a dash for an agent with no calls", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, agentsView()))));
    render(<AgentsPage />);
    const table = await screen.findByRole("table", { name: "Every agent" });
    const rows = within(table).getAllByRole("row");
    expect(rows).toHaveLength(4);
    expect(within(rows[1]).getByText("Dana Ruiz")).toBeInTheDocument();
    expect(within(rows[1]).getByText("Northside")).toBeInTheDocument();
    expect(within(rows[1]).getAllByText("50 of 150 answered calls").length).toBeGreaterThan(0);
    expect(within(rows[3]).getAllByText("—").length).toBeGreaterThan(0);
  });

  it("shows the caption and the one-line confidence explanation", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, agentsView()))));
    render(<AgentsPage />);
    expect(await screen.findByText(CAPTION)).toBeInTheDocument();
    expect(screen.getByText(CONFIDENCE_EXPLANATION)).toBeInTheDocument();
  });

  it("shows the upload-an-agents-file note when no agents file is loaded", async () => {
    const note = "Upload an agents file to compare human and AI agents.";
    vi.stubGlobal("fetch", withAiStatus(vi.fn(() => Promise.resolve(
      json(200, agentsView({ agents_file_loaded: false, note }))))));
    render(<AgentsPage />);
    expect(await screen.findByText(note)).toBeInTheDocument();
  });

  it("shows the empty message when no calls are loaded", async () => {
    const message = "No calls loaded yet. Upload a calls file to see agents.";
    vi.stubGlobal("fetch", withAiStatus(vi.fn(() => Promise.resolve(
      json(200, agentsView({ has_data: false, empty_message: message, groups: [], rows: [] }))))));
    render(<AgentsPage />);
    expect(await screen.findByText(message)).toBeInTheDocument();
  });

  it("shows the error with Try again when the data can't be reached", async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(json(502, { message: UNAVAILABLE, details: { service: "Analytics" } }))
      .mockResolvedValueOnce(json(200, agentsView()));
    vi.stubGlobal("fetch", withAiStatus(fetchMock));
    render(<AgentsPage />);
    expect(await screen.findByText(UNAVAILABLE)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("table", { name: "Every agent" })).toBeInTheDocument();
  });

  it("asks for the latest version of each call and shows no version switch", async () => {
    const fetchMock = vi.fn().mockImplementation(() => Promise.resolve(json(200, agentsView())));
    vi.stubGlobal("fetch", withAiStatus(fetchMock));
    render(<AgentsPage />);
    await screen.findByRole("table", { name: "Every agent" });
    expect(fetchMock.mock.calls[0][0]).toMatch(/version_mode=latest$/);
    expect(screen.queryByText("Count calls by")).toBeNull();
    expect(screen.queryByRole("radio", { name: "All versions" })).toBeNull();
  });
});

describe("Agents page AI takeaways", () => {
  it("opens the side panel from the header and asks for agents takeaways", async () => {
    const fetchMock = vi.fn((url: string) => {
      if (url.endsWith("/api/ai/status")) {
        return Promise.resolve(json(200, { ai_enabled: true, cap_reached: false, limit_reached: false }));
      }
      if (url.endsWith("/api/ai/takeaways")) {
        return Promise.resolve(json(200, { status: "ok", dropped: 0, message: null, cached: false, cost_usd: 0,
          takeaways: [{ statement: "Takeaway one.", next_step: "Do it.", figures: [{ label: "A figure", shown_value: "1" }] }] }));
      }
      return Promise.resolve(json(200, agentsView()));
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<AgentsPage />);
    await screen.findByRole("table", { name: "Every agent" });
    const toggle = screen.getByRole("button", { name: "AI takeaways" });
    expect(toggle.closest(".page-header")).not.toBeNull();
    await userEvent.click(toggle);
    expect(await screen.findByText("Takeaway one.")).toBeInTheDocument();
    const call = fetchMock.mock.calls.find(([url]) => url.endsWith("/api/ai/takeaways")) as unknown as [string, RequestInit];
    expect(JSON.parse(call[1].body as string)).toEqual({ page: "agents", version_mode: "latest" });
  });
});
