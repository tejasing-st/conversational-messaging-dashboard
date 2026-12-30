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

/**
 * Answer the AI takeaways panel's status request apart from the page's mocked fetches, so
 * tests that count or order page requests are unaffected (spec 4).
 * @param pageFetch - The mock for page requests.
 * @returns A fetch that answers /api/ai/status itself and passes everything else on.
 */
export function withAiStatus(pageFetch: (...args: never[]) => unknown) {
  return (url: string, init?: RequestInit) => url.endsWith("/api/ai/status")
    ? Promise.resolve(new Response(JSON.stringify({ ai_enabled: false, cap_reached: false, limit_reached: false }),
      { status: 200, headers: { "content-type": "application/json" } }))
    : (pageFetch as unknown as (u: string, i?: RequestInit) => Promise<Response>)(url, init);
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("Spend page: navigation and states", () => {
  it("has a Spend link right after Ask a question in the main navigation (spec 4 order)", () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>(() => {})));
    render(<App />);
    const labels = within(screen.getByRole("navigation", { name: "Main" }))
      .getAllByRole("button")
      .map((button) => button.textContent);
    expect(labels.indexOf("Campaign spend")).toBe(labels.indexOf("Ask a question") + 1);
  });

  it("requests the latest-version spend view", async () => {
    const fetchMock = vi.fn().mockImplementation(() => Promise.resolve(json(200, spendView())));
    vi.stubGlobal("fetch", withAiStatus(fetchMock));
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
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, spendView()))));
    render(<SpendPage />);
    expect(await screen.findByText("Sep 1, 2026 – Oct 30, 2026, 60 days")).toBeInTheDocument();
  });

  it("says 1 day for a single-day period", async () => {
    const view = spendView({ period: { start: "2026-10-05", end: "2026-10-05", days: 1 } });
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, view))));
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
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, empty))));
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
    vi.stubGlobal("fetch", withAiStatus(fetchMock));
    render(<SpendPage />);
    expect(await screen.findByRole("alert")).toHaveTextContent(UNAVAILABLE);
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText(/60 days/)).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });
});

/**
 * Find the campaign table.
 * @returns The table element.
 */
async function campaignTable(): Promise<HTMLElement> {
  return within(await screen.findByRole("region", { name: "Spend by campaign" })).getByRole("table");
}

/**
 * Return the cells of the body row whose first cell is the given label.
 * @param table - The table.
 * @param label - Row label.
 * @returns The row's cells.
 */
function rowCells(table: HTMLElement, label: string): HTMLElement[] {
  const row = within(table)
    .getAllByRole("row")
    .find((r) => within(r).queryAllByRole("cell")[0]?.textContent?.startsWith(label));
  if (!row) throw new Error(`No row ${label}`);
  return within(row).getAllByRole("cell");
}

/**
 * Return the cell under a column header in a row.
 * @param table - The table.
 * @param label - Row label.
 * @param column - Column header text.
 * @returns The cell.
 */
function cell(table: HTMLElement, label: string, column: string): HTMLElement {
  const headers = within(table).getAllByRole("columnheader").map((h) => h.textContent);
  const index = headers.indexOf(column);
  if (index < 0) throw new Error(`No column ${column}`);
  return rowCells(table, label)[index];
}

describe("Spend page: campaign table and totals (US1)", () => {
  it("has the campaign columns in order", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, spendView()))));
    render(<SpendPage />);
    const headers = within(await campaignTable()).getAllByRole("columnheader").map((h) => h.textContent);
    expect(headers.slice(0, 10)).toEqual([
      "Campaign", "Spend", "Calls", "Leads", "Bookings", "Booked revenue",
      "Cost per call", "Cost per lead", "Cost per booking", "Return on spend",
    ]);
  });

  it("formats money, counts and return on spend (FR-020b, FR-106)", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, spendView()))));
    render(<SpendPage />);
    const table = await campaignTable();
    expect(cell(table, "Search - Brand Terms", "Spend")).toHaveTextContent("$9,000.00");
    expect(cell(table, "Search - Brand Terms", "Calls")).toHaveTextContent("600");
    expect(cell(table, "Search - Brand Terms", "Booked revenue")).toHaveTextContent("$30,690.00");
    expect(cell(table, "Search - Brand Terms", "Cost per call")).toHaveTextContent("$15.00");
    expect(cell(table, "Search - Brand Terms", "Return on spend")).toHaveTextContent("$3.41 per $1");
  });

  it("captions every cost with its denominator (FR-120)", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, spendView()))));
    render(<SpendPage />);
    const table = await campaignTable();
    expect(cell(table, "Search - Brand Terms", "Cost per lead")).toHaveTextContent(
      "$42.06$9,000.00 across 214 leads",
    );
    expect(cell(table, "Search - Brand Terms", "Return on spend")).toHaveTextContent(
      "$30,690.00 booked revenue from $9,000.00 spend",
    );
  });

  it("shows a dash with the note for rows without spend (FR-107)", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, spendView()))));
    render(<SpendPage />);
    const table = await campaignTable();
    expect(cell(table, "Website - Organic", "Spend")).toHaveTextContent("$0.00");
    expect(cell(table, "Website - Organic", "Cost per lead")).toHaveTextContent("—No budget");
    expect(cell(table, "No campaign", "Spend")).toHaveTextContent("—No campaign");
    expect(cell(table, "No campaign", "Return on spend")).toHaveTextContent("—No campaign");
  });

  it("keeps rows in the order the gateway sent", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, spendView()))));
    render(<SpendPage />);
    const table = await campaignTable();
    const labels = within(table)
      .getAllByRole("row")
      .slice(1)
      .map((r) => within(r).queryAllByRole("cell")[0]?.textContent ?? "");
    expect(labels.slice(0, 3)).toEqual(["Search - Brand Terms", "Website - Organic", "No campaign"]);
  });

  it("shows the totals line with its caption (FR-108)", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, spendView()))));
    render(<SpendPage />);
    const table = await campaignTable();
    expect(cell(table, "Total", "Spend")).toHaveTextContent("$9,000.00");
    expect(cell(table, "Total", "Return on spend")).toHaveTextContent("$3.41 per $1");
    expect(screen.getByText("Totals include paid campaigns only.")).toBeInTheDocument();
  });

  it("shows unknown total spend with its note", async () => {
    const view = spendView();
    const note = "Upload a campaigns file to see spend.";
    const dash = fig(null, null, null, null, note);
    view.totals = { ...view.totals, spend: null as unknown as number, spend_note: note as unknown as null,
      cost_per_call: dash, cost_per_lead: dash, cost_per_booking: dash, return_on_spend: dash };
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, view))));
    render(<SpendPage />);
    expect(cell(await campaignTable(), "Total", "Spend")).toHaveTextContent(`—${note}`);
  });
});

describe("Spend page: non-leads, tag and chart (US2)", () => {
  it("adds non-lead share and spend on non-leads columns", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, spendView()))));
    render(<SpendPage />);
    const table = await campaignTable();
    const headers = within(table).getAllByRole("columnheader").map((h) => h.textContent);
    expect(headers.slice(10)).toEqual(["Non-lead share", "Spend on non-leads"]);
  });

  it("captions non-lead share with its calls (FR-110, FR-120)", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, spendView()))));
    render(<SpendPage />);
    const table = await campaignTable();
    expect(cell(table, "Search - Brand Terms", "Non-lead share")).toHaveTextContent(
      "25.0%150 of 600 calls",
    );
    expect(cell(table, "Search - Brand Terms", "Spend on non-leads")).toHaveTextContent("$2,250.00");
    expect(cell(table, "No campaign", "Non-lead share")).toHaveTextContent("27.8%40 of 144 calls");
    expect(cell(table, "No campaign", "Spend on non-leads")).toHaveTextContent("—No campaign");
  });

  it("shows the all-calls non-lead share on the totals line (FR-112)", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, spendView()))));
    render(<SpendPage />);
    const table = await campaignTable();
    expect(cell(table, "Total", "Non-lead share")).toHaveTextContent(
      "25.0%150 of 600 callsAll calls 32.4% — 1,620 of 5,000 calls",
    );
    expect(cell(table, "Total", "Spend on non-leads")).toHaveTextContent("$2,250.00");
  });

  it("tags only rows flagged above average (FR-112a)", async () => {
    const view = spendView();
    view.campaigns[0] = paidRow("Search - Brand Terms", 9000, 600, 214, 100, 30690, 150, true);
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, view))));
    render(<SpendPage />);
    const table = await campaignTable();
    expect(within(table).getAllByText("Above average non-leads")).toHaveLength(1);
    expect(rowCells(table, "Search - Brand Terms")[0]).toHaveTextContent("Above average non-leads");
  });

  it("draws a stacked bar chart with a legend, one bar per chart item (FR-117a)", async () => {
    const view = spendView({
      chart: [
        { label: "Search - Brand Terms", non_lead_spend: 2250, other_spend: 6750 },
        { label: "Search - Core Services", non_lead_spend: 7000, other_spend: 17000 },
      ],
    });
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, view))));
    const { container } = render(<SpendPage />);
    const chart = await screen.findByRole("region", { name: "Spend on non-leads by campaign" });
    expect(within(chart).getByText("Spend on non-leads")).toBeInTheDocument();
    expect(within(chart).getByText("Other spend")).toBeInTheDocument();
    const series = container.querySelectorAll(".recharts-bar");
    expect(series).toHaveLength(2);
    series.forEach((bars) =>
      expect(bars.querySelectorAll(".recharts-bar-rectangle")).toHaveLength(2),
    );
  });
});

describe("Spend page: channel and location tables (US3)", () => {
  it("shows channel and location tables after the campaign table, same columns", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, spendView()))));
    render(<SpendPage />);
    const regions = (await screen.findAllByRole("region")).map((r) => r.getAttribute("aria-labelledby"));
    const titles = regions.map((id) => document.getElementById(id ?? "")?.textContent);
    expect(titles.slice(-3)).toEqual(["Spend by campaign", "Spend by channel", "Spend by location"]);
    const channel = within(screen.getByRole("region", { name: "Spend by channel" })).getByRole("table");
    const location = within(screen.getByRole("region", { name: "Spend by location" })).getByRole("table");
    const headers = (t: HTMLElement) => within(t).getAllByRole("columnheader").map((h) => h.textContent);
    expect(headers(channel)[0]).toBe("Channel");
    expect(headers(location)[0]).toBe("Location");
    expect(headers(channel).slice(1)).toEqual(headers(location).slice(1));
    expect(headers(channel)).toHaveLength(12);
  });

  it("shows channel and location rows with their notes", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, spendView()))));
    render(<SpendPage />);
    const channel = within(await screen.findByRole("region", { name: "Spend by channel" })).getByRole("table");
    expect(cell(channel, "Organic", "Cost per call")).toHaveTextContent("—No paid campaigns");
    const location = within(screen.getByRole("region", { name: "Spend by location" })).getByRole("table");
    expect(cell(location, "Austin", "Spend")).toHaveTextContent("$5,400.00");
    expect(cell(location, "Unknown location", "Spend on non-leads")).toHaveTextContent("—No paid campaigns");
  });

  it("shows the location caption from the response (FR-116)", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, spendView()))));
    render(<SpendPage />);
    const location = await screen.findByRole("region", { name: "Spend by location" });
    expect(within(location).getByText(LOCATION_CAPTION)).toBeInTheDocument();
  });

  it("has no totals line in channel and location tables", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, spendView()))));
    render(<SpendPage />);
    const channel = within(await screen.findByRole("region", { name: "Spend by channel" })).getByRole("table");
    expect(within(channel).queryByText("Total")).not.toBeInTheDocument();
  });
});

describe("Spend page: version toggle (US4)", () => {
  it("opens on latest version of each call with the toggle and caption (FR-119)", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, spendView()))));
    render(<SpendPage />);
    await screen.findByText(/60 days/);
    expect(screen.getByRole("radio", { name: "Latest version of each call" })).toBeChecked();
    expect(
      screen.getByText("All versions counts every update of a call, so one call can be counted more than once."),
    ).toBeInTheDocument();
  });

  it("refetches with version_mode=all when switched", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(json(200, spendView()))
      .mockResolvedValueOnce(json(200, spendView({ version_mode: "all" })));
    vi.stubGlobal("fetch", withAiStatus(fetchMock));
    render(<SpendPage />);
    await screen.findByText(/60 days/);
    await userEvent.click(screen.getByRole("radio", { name: "All versions" }));
    await screen.findByText(/60 days/);
    expect(fetchMock.mock.calls[1][0]).toMatch(/\/api\/metrics\/spend\?version_mode=all$/);
    expect(screen.getByRole("radio", { name: "All versions" })).toBeChecked();
  });

  it("ignores a late answer from the previous mode", async () => {
    let finishLatest: (r: Response) => void = () => {};
    const fetchMock = vi
      .fn()
      .mockImplementationOnce(() => new Promise<Response>((resolve) => (finishLatest = resolve)))
      .mockResolvedValueOnce(json(200, spendView({ version_mode: "all",
        period: { start: "2026-09-01", end: "2026-10-30", days: 60 } })));
    vi.stubGlobal("fetch", withAiStatus(fetchMock));
    render(<SpendPage />);
    await userEvent.click(screen.getByRole("radio", { name: "All versions" }));
    await screen.findByText(/60 days/);
    finishLatest(json(200, spendView({ period: { start: "2026-10-01", end: "2026-10-01", days: 1 } })));
    await new Promise((r) => setTimeout(r, 0));
    expect(screen.queryByText(/1 day$/)).not.toBeInTheDocument();
    expect(screen.getByText(/60 days/)).toBeInTheDocument();
  });
});

describe("Spend page confidence badges (spec 3 T058)", () => {
  const medium = { level: "Medium", reason: "Medium: based on 60 calls", calls: 60, missing_outcome: 2 };

  it("shows a badge next to each non-dash figure and the explanation line", async () => {
    const row = paidRow("Search - Brand Terms", 9000, 600, 214, 100, 30690, 150);
    for (const key of ["cost_per_call", "cost_per_lead", "cost_per_booking", "return_on_spend",
      "non_lead_share", "spend_on_non_leads"] as const) {
      (row[key] as Record<string, unknown>).confidence = medium;
    }
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, spendView({
      campaigns: [row, dashRow("No campaign", "no_campaign", null, "No campaign", 144, 40)],
    })))));
    render(<SpendPage />);
    const section = await screen.findByRole("region", { name: "Spend by campaign" });
    const cells = within(section).getByText("Search - Brand Terms").closest("tr")!;
    expect(within(cells).getAllByLabelText("Confidence Medium: based on 60 calls")).toHaveLength(6);
    const dashCells = within(section).getByText("No campaign", { selector: "td" }).closest("tr")!;
    expect(within(dashCells).queryByLabelText(/^Confidence /)).not.toBeInTheDocument();
    expect(screen.getByText(/^Confidence: High = at least 100 calls/)).toBeInTheDocument();
  });

  it("shows a badge on the all-calls non-lead share in the totals", async () => {
    const view = spendView();
    const totals = view.totals as unknown as Record<string, Record<string, unknown>>;
    totals.all_calls_non_lead_share.confidence = {
      level: "High", reason: "High: based on 5000 calls", calls: 5000, missing_outcome: 10 };
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, view))));
    render(<SpendPage />);
    const section = await screen.findByRole("region", { name: "Spend by campaign" });
    expect(within(section).getByLabelText("Confidence High: based on 5000 calls")).toBeInTheDocument();
  });
});

describe("Spend page AI takeaways (spec 4 T047)", () => {
  it("opening the panel writes takeaways for the spend page", async () => {
    const fetchMock = vi.fn((url: string) => {
      if (url.endsWith("/api/ai/status")) {
        return Promise.resolve(json(200, { ai_enabled: true, cap_reached: false, limit_reached: false }));
      }
      if (url.endsWith("/api/ai/takeaways")) {
        return Promise.resolve(json(200, { status: "unchecked", dropped: 3, cached: false, cost_usd: 0, takeaways: [],
          message: "The AI answer could not be checked against the page, so no takeaways are shown." }));
      }
      return Promise.resolve(json(200, spendView()));
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<SpendPage />);
    const toggle = await screen.findByRole("button", { name: "AI takeaways" });
    expect(toggle.closest(".page-header")).not.toBeNull();
    await userEvent.click(toggle);
    expect(await screen.findByText(/could not be checked/)).toBeInTheDocument();
    const call = fetchMock.mock.calls.find(([url]) => url.endsWith("/api/ai/takeaways")) as unknown as [string, RequestInit];
    expect(JSON.parse(call[1].body as string)).toEqual({ page: "spend", version_mode: "latest" });
  });
});
