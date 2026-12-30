/**
 * Tests for the Paths page (spec 3 T034; FR-210 to FR-214, FR-229 to FR-231).
 */
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import App from "../src/App";
import { CONFIDENCE_EXPLANATION } from "../src/components/ConfidenceBadge";
import PathsPage from "../src/pages/PathsPage";
import { json, withAiStatus } from "./SpendPage.test";

const UNAVAILABLE = "The dashboard can't reach the data right now. Please try again in a minute.";
const CAPTION = "Booking rate = booked ÷ answered calls.";

/**
 * Build a booking-rate Figure with confidence.
 * @param booked - Booked calls.
 * @param calls - Calls behind it.
 * @param label - Denominator label.
 * @returns The figure.
 */
function rate(booked: number, calls: number, label = "answered calls") {
  if (calls === 0) {
    return { value: null, numerator: 0, denominator: 0, denominator_label: label,
      note: "No answered calls yet", confidence: null };
  }
  const level = calls >= 100 ? "High" : calls >= 30 ? "Medium" : "Low";
  return { value: booked / calls, numerator: booked, denominator: calls, denominator_label: label,
    note: null, confidence: { level, reason: `${level}: based on ${calls} calls`, calls, missing_outcome: 0 } };
}

/**
 * Build a PathsView.
 * @param overrides - Fields to replace.
 * @returns The view.
 */
function pathsView(overrides: Record<string, unknown> = {}) {
  return {
    version_mode: "latest",
    agent_type: "all",
    has_data: true,
    empty_message: null,
    conversations_loaded: true,
    overall_booking_rate: rate(400, 1000),
    min_calls: 30,
    paths: [
      { kind: "path", label: "Greeting → Qualify → Offer booking", steps: ["Greeting", "Qualify", "Offer booking"],
        answered: 200, bookings: 150, booking_rate: rate(150, 200), difference_points: 35 },
      { kind: "path", label: "Greeting → Wrap up", steps: ["Greeting", "Wrap up"],
        answered: 40, bookings: 2, booking_rate: rate(2, 40), difference_points: -35 },
      { kind: "other_paths", label: "Other paths", steps: [], answered: 700, bookings: 230,
        booking_rate: rate(230, 700), difference_points: -7.142857 },
      { kind: "no_conversation", label: "No conversation data", steps: [], answered: 60,
        bookings: 18, booking_rate: rate(18, 60), difference_points: null },
    ],
    steps: [
      { step: "Greeting", with_step: rate(382, 940, "answered calls with this step"),
        without_step: rate(0, 0, "answered calls without this step") },
      { step: "Offer booking", with_step: rate(380, 500, "answered calls with this step"),
        without_step: rate(2, 440, "answered calls without this step") },
    ],
    caption: CAPTION,
    ...overrides,
  };
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("Paths page", () => {
  it("has a Paths link right after Agents in the main navigation", () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>(() => {})));
    render(<App />);
    const labels = within(screen.getByRole("navigation", { name: "Main" }))
      .getAllByRole("button")
      .map((button) => button.textContent);
    expect(labels.indexOf("Call steps")).toBe(labels.indexOf("Agents") + 1);
  });

  it("shows Loading… while fetching", () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>(() => {})));
    render(<PathsPage />);
    expect(screen.getByText("Loading…")).toBeInTheDocument();
  });

  it("lists paths with ± points, grouped rows last, and the overall rate", async () => {
    const fetchMock = vi.fn().mockImplementation(() => Promise.resolve(json(200, pathsView())));
    vi.stubGlobal("fetch", withAiStatus(fetchMock));
    render(<PathsPage />);
    const table = await screen.findByRole("table", { name: "Conversation paths" });
    const rows = within(table).getAllByRole("row");
    expect(rows).toHaveLength(5);
    expect(within(rows[1]).getByText("Greeting → Qualify → Offer booking")).toBeInTheDocument();
    expect(within(rows[1]).getByText("+35.0 pts")).toBeInTheDocument();
    expect(within(rows[2]).getByText("−35.0 pts")).toBeInTheDocument();
    expect(within(rows[3]).getByText("Other paths")).toBeInTheDocument();
    expect(within(rows[4]).getByText("No conversation data")).toBeInTheDocument();
    expect(within(rows[1]).getByText("150 of 200 answered calls")).toBeInTheDocument();
    expect(within(rows[1]).getByText("High")).toBeInTheDocument();
    expect(screen.getByText(/Overall booking rate/)).toHaveTextContent("40.0%");
    expect(fetchMock.mock.calls[0][0]).toMatch(/\/api\/metrics\/paths\?version_mode=latest&agent_type=all$/);
  });

  it("shows the step table with and without each step", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, pathsView()))));
    render(<PathsPage />);
    const table = await screen.findByRole("table", { name: "Booking rate with and without each step" });
    const rows = within(table).getAllByRole("row");
    expect(within(rows[2]).getByText("380 of 500 answered calls with this step")).toBeInTheDocument();
    expect(within(rows[1]).getByText("—")).toBeInTheDocument();
  });

  it("shows the caption and the one-line confidence explanation", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, pathsView()))));
    render(<PathsPage />);
    expect(await screen.findByText(CAPTION)).toBeInTheDocument();
    expect(screen.getByText(CONFIDENCE_EXPLANATION)).toBeInTheDocument();
  });

  it("asks for AI agents only when the filter changes", async () => {
    const fetchMock = vi.fn().mockImplementation(() => Promise.resolve(json(200, pathsView())));
    vi.stubGlobal("fetch", withAiStatus(fetchMock));
    render(<PathsPage />);
    await screen.findByRole("table", { name: "Conversation paths" });
    await userEvent.click(screen.getByLabelText("AI agents"));
    await screen.findByRole("table", { name: "Conversation paths" });
    expect(fetchMock.mock.calls.at(-1)?.[0]).toMatch(/version_mode=latest&agent_type=ai$/);
  });

  it("asks for the latest version of each call and shows no version switch", async () => {
    const fetchMock = vi.fn().mockImplementation(() => Promise.resolve(json(200, pathsView())));
    vi.stubGlobal("fetch", withAiStatus(fetchMock));
    render(<PathsPage />);
    await screen.findByRole("table", { name: "Conversation paths" });
    expect(fetchMock.mock.calls[0][0]).toMatch(/version_mode=latest&agent_type=all$/);
    expect(screen.queryByText("Count calls by")).toBeNull();
    expect(screen.queryByRole("radio", { name: "All versions" })).toBeNull();
  });

  it("notes when no conversations file is loaded", async () => {
    vi.stubGlobal("fetch", withAiStatus(vi.fn().mockImplementation(() => Promise.resolve(
      json(200, pathsView({ conversations_loaded: false }))))));
    render(<PathsPage />);
    expect(await screen.findByText("Upload a conversations file to see paths.")).toBeInTheDocument();
  });

  it("shows the empty message when no calls are loaded", async () => {
    const message = "No calls loaded yet. Upload a calls file to see paths.";
    vi.stubGlobal("fetch", withAiStatus(vi.fn(() => Promise.resolve(json(200, pathsView({
      has_data: false, empty_message: message, paths: [], steps: [], overall_booking_rate: null,
    }))))));
    render(<PathsPage />);
    expect(await screen.findByText(message)).toBeInTheDocument();
  });

  it("shows the error with Try again when the data can't be reached", async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(json(502, { message: UNAVAILABLE, details: { service: "Analytics" } }))
      .mockResolvedValueOnce(json(200, pathsView()));
    vi.stubGlobal("fetch", withAiStatus(fetchMock));
    render(<PathsPage />);
    expect(await screen.findByText(UNAVAILABLE)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("table", { name: "Conversation paths" })).toBeInTheDocument();
  });
});

describe("Paths page AI takeaways", () => {
  it("opens the side panel from the header and asks for paths takeaways", async () => {
    const fetchMock = vi.fn((url: string) => {
      if (url.endsWith("/api/ai/status")) {
        return Promise.resolve(json(200, { ai_enabled: true, cap_reached: false, limit_reached: false }));
      }
      if (url.endsWith("/api/ai/takeaways")) {
        return Promise.resolve(json(200, { status: "ok", dropped: 0, message: null, cached: false, cost_usd: 0,
          takeaways: [{ statement: "Takeaway one.", next_step: "Do it.", figures: [{ label: "A figure", shown_value: "1" }] }] }));
      }
      return Promise.resolve(json(200, pathsView()));
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<PathsPage />);
    await screen.findByRole("table", { name: "Conversation paths" });
    await userEvent.click(screen.getByLabelText("AI agents"));
    await screen.findByRole("table", { name: "Conversation paths" });
    const toggle = screen.getByRole("button", { name: "AI takeaways" });
    expect(toggle.closest(".page-header")).not.toBeNull();
    await userEvent.click(toggle);
    expect(await screen.findByText("Takeaway one.")).toBeInTheDocument();
    const call = fetchMock.mock.calls.find(([url]) => url.endsWith("/api/ai/takeaways")) as unknown as [string, RequestInit];
    expect(JSON.parse(call[1].body as string)).toEqual({ page: "paths", version_mode: "latest", agent_type: "ai" });
  });
});
