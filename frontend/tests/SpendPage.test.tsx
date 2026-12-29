/**
 * Tests for the Spend page (spec 2). Foundational (T012): navigation, loading, empty and
 * error states, period text. Later phases add the tables, non-lead columns, chart and toggle.
 */
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import App from "../src/App";
import SpendPage from "../src/pages/SpendPage";

const UNAVAILABLE = "The dashboard can't reach the data right now. Please try again in a minute.";
const LOCATION_CAPTION =
  "Location spend is estimated by splitting each campaign's budget by its share of calls at each location.";

/**
 * Build a Figure as the API returns it.
 * @param value - The value, or null for a dash.
 * @param numerator - Top of the calculation.
 * @param denominator - What it is divided by.
 * @param label - Plain name of the denominator.
 * @param note - Note shown with a dash.
 * @returns The figure.
 */
export function fig(
  value: number | null,
  numerator: number | null = null,
  denominator: number | null = null,
  label: string | null = null,
  note: string | null = null,
) {
  return { value, numerator, denominator, denominator_label: label, note };
}

/**
 * Build a paid spend row with consistent figures.
 * @param label - Row label.
 * @param spend - Spend in dollars.
 * @param calls - Calls in the row.
 * @param leads - Leads.
 * @param bookings - Bookings.
 * @param revenue - Booked revenue.
 * @param nonLeads - Not qualified calls.
 * @param tagged - Above-average non-leads flag.
 * @returns The row.
 */
export function paidRow(
  label: string,
  spend: number,
  calls: number,
  leads: number,
  bookings: number,
  revenue: number,
  nonLeads: number,
  tagged = false,
) {
  return {
    label,
    kind: "paid",
    spend,
    spend_note: null,
    calls,
    leads,
    bookings,
    booked_revenue: revenue,
    non_leads: nonLeads,
    cost_per_call: fig(spend / calls, spend, calls, "calls"),
    cost_per_lead: fig(spend / leads, spend, leads, "leads"),
    cost_per_booking: fig(spend / bookings, spend, bookings, "bookings"),
    return_on_spend: fig(revenue / spend, revenue, spend, "spend"),
    non_lead_share: fig(nonLeads / calls, nonLeads, calls, "calls"),
    spend_on_non_leads: fig((spend * nonLeads) / calls, spend),
    above_average_non_leads: tagged,
  };
}

/**
 * Build a row whose cost numbers are dashes (no budget, no campaign, ...).
 * @param label - Row label.
 * @param kind - Row kind.
 * @param spend - 0 or null.
 * @param note - Plain note for the dashes.
 * @param calls - Calls in the row.
 * @param nonLeads - Not qualified calls.
 * @returns The row.
 */
export function dashRow(
  label: string,
  kind: string,
  spend: number | null,
  note: string,
  calls: number,
  nonLeads: number,
) {
  const dash = fig(null, null, null, null, note);
  return {
    label,
    kind,
    spend,
    spend_note: spend === null ? note : null,
    calls,
    leads: 0,
    bookings: 0,
    booked_revenue: 0,
    non_leads: nonLeads,
    cost_per_call: dash,
    cost_per_lead: dash,
    cost_per_booking: dash,
    return_on_spend: dash,
    non_lead_share: fig(calls ? nonLeads / calls : null, nonLeads, calls, "calls"),
    spend_on_non_leads: dash,
    above_average_non_leads: false,
  };
}

/** A full SpendView response for a 60-day period. */
export function spendView(overrides: Record<string, unknown> = {}) {
  return {
    version_mode: "latest",
    has_data: true,
    empty_message: null,
    period: { start: "2026-09-01", end: "2026-10-30", days: 60 },
    totals: {
      spend: 9000,
      spend_note: null,
      calls: 600,
      leads: 214,
      bookings: 100,
      booked_revenue: 30690,
      non_leads: 150,
      cost_per_call: fig(15, 9000, 600, "calls"),
      cost_per_lead: fig(9000 / 214, 9000, 214, "leads"),
      cost_per_booking: fig(90, 9000, 100, "bookings"),
      return_on_spend: fig(3.41, 30690, 9000, "spend"),
      non_lead_share: fig(0.25, 150, 600, "calls"),
      spend_on_non_leads: fig(2250, 9000),
      all_calls_non_lead_share: fig(0.324, 1620, 5000, "calls"),
      caption: "Totals include paid campaigns only.",
    },
    campaigns: [
      paidRow("Search - Brand Terms", 9000, 600, 214, 100, 30690, 150),
      dashRow("Website - Organic", "no_budget", 0, "No budget", 670, 100),
      dashRow("No campaign", "no_campaign", null, "No campaign", 144, 40),
    ],
    channels: [
      paidRow("Paid search", 9000, 612, 214, 100, 30690, 152),
      dashRow("Organic", "no_paid_campaigns", 0, "No paid campaigns", 733, 120),
    ],
    locations: [
      paidRow("Austin", 5400, 400, 150, 70, 20000, 90),
      paidRow("Boise", 3600, 200, 64, 30, 10690, 60),
      dashRow("Unknown location", "no_paid_campaigns", 0, "No paid campaigns", 10, 2),
    ],
    chart: [{ label: "Search - Brand Terms", non_lead_spend: 2250, other_spend: 6750 }],
    location_caption: LOCATION_CAPTION,
    ...overrides,
  };
}

/**
 * Create a fetch Response with a JSON body.
 * @param status - HTTP status.
 * @param body - JSON body.
 * @returns The Response.
 */
export function json(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("Spend page: navigation and states", () => {
  it("has a Spend link right after Dashboard in the main navigation", () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>(() => {})));
    render(<App />);
    const labels = within(screen.getByRole("navigation", { name: "Main" }))
      .getAllByRole("button")
      .map((button) => button.textContent);
    expect(labels.indexOf("Spend")).toBe(labels.indexOf("Dashboard") + 1);
  });

  it("requests the latest-version spend view", async () => {
    const fetchMock = vi.fn().mockResolvedValue(json(200, spendView()));
    vi.stubGlobal("fetch", fetchMock);
    render(<SpendPage />);
    await screen.findByText(/60 days/);
    expect(fetchMock.mock.calls[0][0]).toMatch(/\/api\/metrics\/spend\?version_mode=latest$/);
  });

  it("shows Loading… while fetching", () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>(() => {})));
    render(<SpendPage />);
    expect(screen.getByText("Loading…")).toBeInTheDocument();
  });

  it("shows the period as start – end, days (FR-102)", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(json(200, spendView())));
    render(<SpendPage />);
    expect(await screen.findByText("Sep 1, 2026 – Oct 30, 2026, 60 days")).toBeInTheDocument();
  });

  it("says 1 day for a single-day period", async () => {
    const view = spendView({ period: { start: "2026-10-05", end: "2026-10-05", days: 1 } });
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(json(200, view)));
    render(<SpendPage />);
    expect(await screen.findByText("Oct 5, 2026 – Oct 5, 2026, 1 day")).toBeInTheDocument();
  });

  it("shows the empty message when no calls are loaded", async () => {
    const empty = spendView({
      has_data: false,
      empty_message: "No calls loaded yet. Upload a calls file to see spend.",
      period: null,
      totals: null,
      campaigns: [],
      channels: [],
      locations: [],
      chart: [],
    });
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(json(200, empty)));
    render(<SpendPage />);
    expect(
      await screen.findByText("No calls loaded yet. Upload a calls file to see spend."),
    ).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });

  it("shows the unavailable message with Try again on 502, and retries (FR-121)", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(json(502, { message: UNAVAILABLE, details: { service: "Analytics" } }))
      .mockResolvedValueOnce(json(200, spendView()));
    vi.stubGlobal("fetch", fetchMock);
    render(<SpendPage />);
    expect(await screen.findByRole("alert")).toHaveTextContent(UNAVAILABLE);
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText(/60 days/)).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });
});
