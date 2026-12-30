/**
 * Tests for the Dashboard page (task T047): every metric and chart from a mocked response,
 * denominator captions (FR-022), formats (FR-020b), display names only (FR-020), loading,
 * empty and error states (FR-005b, FR-020c).
 */
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import DashboardPage from "../src/pages/DashboardPage";
import { withAiStatus } from "./SpendPage.test";

const UNAVAILABLE = "The dashboard can't reach the data right now. Please try again in a minute.";

/**
 * Build a number-with-note object as the API returns it.
 * @param value - The value, or null.
 * @param numerator - Top of the calculation.
 * @param denominator - Count divided by.
 * @param label - Plain name of the denominator.
 * @param note - Note when value is null.
 * @returns The object.
 */
function nwn(
  value: number | null,
  numerator: number | null,
  denominator: number,
  label: string,
  note: string | null = null,
) {
  return { value, numerator, denominator, denominator_label: label, note };
}

/** A full MetricsSummary response for 5,000 calls. */
function summary(overrides: Record<string, unknown> = {}) {
  return {
    version_mode: "latest",
    has_data: true,
    total_calls: 5000,
    answer_rate: nwn(0.8, 4000, 5000, "calls"),
    booking_rate: nwn(0.3055, 1222, 4000, "answered calls"),
    outcome_breakdown: [
      { label: "Booked", count: 1222, share: 0.2444, denominator: 5000 },
      { label: "Qualified lead", count: 1000, share: 0.2, denominator: 5000 },
      { label: "Not qualified", count: 800, share: 0.16, denominator: 5000 },
      { label: "Missed", count: 1000, share: 0.2, denominator: 5000 },
      { label: "Voicemail", count: 500, share: 0.1, denominator: 5000 },
      { label: "Unknown / not yet classified", count: 478, share: 0.0956, denominator: 5000 },
    ],
    total_revenue: 256620.0,
    revenue_per_call: nwn(51.324, 256620.0, 5000, "calls"),
    average_booking_value: nwn(210.0, 256620.0, 1222, "booked calls"),
    calls_by_day: [
      { date: "2026-10-12", count: 120 },
      { date: "2026-10-13", count: 0 },
      { date: "2026-10-14", count: 98 },
    ],
    average_duration_seconds: nwn(314.2, 1571000, 5000, "calls"),
    calls_by_campaign: [
      { label: "Search - Brand", count: 3000, share: 0.6, denominator: 5000 },
      { label: "No campaign", count: 1500, share: 0.3, denominator: 5000 },
      { label: "Unknown campaign", count: 500, share: 0.1, denominator: 5000 },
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
 * Find a metric tile by its title.
 * @param title - The tile's heading text.
 * @returns The tile element.
 */
async function tile(title: string): Promise<HTMLElement> {
  return screen.findByRole("group", { name: title });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("DashboardPage", () => {
  it("asks the gateway for latest-version metrics", async () => {
    const fetchMock = vi.fn().mockImplementation(() => Promise.resolve(json(200, summary())));
    vi.stubGlobal("fetch", withAiStatus(fetchMock));
    render(<DashboardPage />);
    await tile("Total calls");
    expect(fetchMock.mock.calls[0][0]).toMatch(/\/api\/metrics\/summary\?version_mode=latest$/);
  });

  it("shows Loading… while fetching", async () => {
    let finish: (r: Response) => void = () => {};
    vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>((resolve) => (finish = resolve))));
    render(<DashboardPage />);
    expect(screen.getByText("Loading…")).toBeInTheDocument();
    finish(json(200, summary()));
    await tile("Total calls");
    expect(screen.queryByText("Loading…")).not.toBeInTheDocument();
  });

  it("shows each headline number with its format and denominator caption", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, summary()))));
    render(<DashboardPage />);
    expect(await tile("Total calls")).toHaveTextContent("5,000");

    const answer = await tile("Answer rate");
    expect(answer).toHaveTextContent("80.0%");
    expect(answer).toHaveTextContent("4,000 of 5,000 calls");

    const bookingRate = await tile("Booking rate");
    expect(bookingRate).toHaveTextContent("30.6%");
    expect(bookingRate).toHaveTextContent("1,222 of 4,000 answered calls");

    expect(await tile("Total revenue")).toHaveTextContent("$256,620.00");

    const perCall = await tile("Revenue per call");
    expect(perCall).toHaveTextContent("$51.32");
    expect(perCall).toHaveTextContent("across 5,000 calls");

    const booking = await tile("Average booking value");
    expect(booking).toHaveTextContent("$210.00");
    expect(booking).toHaveTextContent("across 1,222 booked calls");

    const duration = await tile("Average call length (includes ring time)");
    expect(duration).toHaveTextContent("5m 14s");
    expect(duration).toHaveTextContent("across 5,000 calls");
  });

  it("shows the outcome breakdown with counts, shares and caption", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, summary()))));
    render(<DashboardPage />);
    const section = await screen.findByRole("region", { name: "Calls by outcome" });
    const rows = within(within(section).getByRole("table")).getAllByRole("row");
    expect(rows).toHaveLength(7); // header + 6 outcomes
    expect(rows[1]).toHaveTextContent("Booked");
    expect(rows[1]).toHaveTextContent("1,222");
    expect(rows[1]).toHaveTextContent("24.4%");
    expect(rows[6]).toHaveTextContent("Unknown / not yet classified");
    expect(section).toHaveTextContent("Shares of all 5,000 calls");
  });

  it("shows calls by campaign including No campaign and Unknown campaign", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, summary()))));
    render(<DashboardPage />);
    const section = await screen.findByRole("region", { name: "Calls by campaign" });
    const rows = within(within(section).getByRole("table")).getAllByRole("row");
    expect(rows.map((r) => r.textContent)).toEqual([
      expect.stringContaining("Campaign"),
      expect.stringContaining("Search - Brand"),
      expect.stringContaining("No campaign"),
      expect.stringContaining("Unknown campaign"),
    ]);
    expect(rows[1]).toHaveTextContent("60.0%");
    expect(section).toHaveTextContent("Shares of all 5,000 calls");
  });

  it("labels calls by day in location time and lists every day including zero days", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, summary()))));
    render(<DashboardPage />);
    const section = await screen.findByRole("region", { name: "Calls per day (location time)" });
    const rows = within(within(section).getByRole("table")).getAllByRole("row");
    expect(rows).toHaveLength(4);
    expect(rows[2]).toHaveTextContent("Oct 13, 2026");
    expect(rows[2]).toHaveTextContent("0");
  });

  it("never shows raw codes", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, summary()))));
    const { container } = render(<DashboardPage />);
    await tile("Total calls");
    for (const code of ["not_qualified", "qualified_lead", "paid_search", "booked calls_"]) {
      expect(container.textContent).not.toContain(code);
    }
  });

  it("shows a note instead of a number when there is nothing to divide by", async () => {
    const body = summary({
      average_booking_value: nwn(null, 0, 0, "booked calls", "No booked calls yet"),
    });
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, body))));
    render(<DashboardPage />);
    const booking = await tile("Average booking value");
    expect(booking).toHaveTextContent("No booked calls yet");
    expect(booking).not.toHaveTextContent("$0.00");
  });

  it("puts the booking rate right after the answer rate", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, summary()))));
    render(<DashboardPage />);
    const bookingRate = await tile("Booking rate");
    expect((await tile("Answer rate")).nextElementSibling).toBe(bookingRate);
  });

  it("puts outcome and campaign side by side, with calls per day across the full width below", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, summary()))));
    render(<DashboardPage />);
    const outcome = await screen.findByRole("region", { name: "Calls by outcome" });
    const campaign = screen.getByRole("region", { name: "Calls by campaign" });
    const day = screen.getByRole("region", { name: "Calls per day (location time)" });
    const grid = outcome.parentElement as HTMLElement;
    expect(grid).toHaveClass("chart-grid");
    expect(Array.from(grid.children)).toEqual([outcome, campaign, day]);
    expect(day).toHaveClass("chart-wide");
    expect(outcome).not.toHaveClass("chart-wide");
  });

  it("shows a note for the booking rate when no call was answered", async () => {
    const body = summary({
      booking_rate: nwn(null, 0, 0, "answered calls", "No answered calls yet"),
    });
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, body))));
    render(<DashboardPage />);
    const bookingRate = await tile("Booking rate");
    expect(bookingRate).toHaveTextContent("No answered calls yet");
    expect(bookingRate).not.toHaveTextContent("0.0%");
  });

  it("asks for an upload when no data is loaded", async () => {
    const body = summary({ has_data: false, total_calls: 0 });
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, body))));
    render(<DashboardPage />);
    expect(
      await screen.findByText("No call data yet. Upload your files on the Upload data page."),
    ).toBeInTheDocument();
    expect(screen.queryByRole("group", { name: "Total calls" })).not.toBeInTheDocument();
  });

  it("shows the FR-020c message with Try again, which fetches again", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(json(502, { message: UNAVAILABLE, details: { service: "Analytics" } }))
      .mockResolvedValueOnce(json(200, summary()));
    vi.stubGlobal("fetch", withAiStatus(fetchMock));
    const user = userEvent.setup();
    render(<DashboardPage />);
    expect(await screen.findByRole("alert")).toHaveTextContent(UNAVAILABLE);
    await user.click(screen.getByRole("button", { name: "Try again" }));
    await tile("Total calls");
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });
});

describe("DashboardPage confidence badges (spec 3 T058)", () => {
  const high = { level: "High", reason: "High: based on 5000 calls", calls: 5000, missing_outcome: 478 };
  const low = { level: "Low", reason: "Low: based on 22 calls", calls: 22, missing_outcome: 0 };

  it("shows a badge with its reason next to each rate tile and the explanation line", async () => {
    const withBadges = summary({
      answer_rate: { ...nwn(0.8, 4000, 5000, "calls"), confidence: high },
      average_booking_value: { ...nwn(210.0, 256620.0, 1222, "booked calls"), confidence: low },
    });
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, withBadges))));
    render(<DashboardPage />);
    const answer = await tile("Answer rate");
    expect(within(answer).getByLabelText("Confidence High: based on 5000 calls")).toBeInTheDocument();
    expect(within(answer).getByText("High: based on 5000 calls")).toBeInTheDocument();
    const booking = await tile("Average booking value");
    expect(within(booking).getByText("Low")).toBeInTheDocument();
    expect(screen.getByText(/^Confidence: High = at least 100 calls/)).toBeInTheDocument();
  });

  it("shows a badge next to each share in the outcome and campaign tables", async () => {
    const withBadges = summary({
      outcome_breakdown: [{ label: "Booked", count: 1222, share: 0.2444, denominator: 5000, confidence: high }],
      calls_by_campaign: [{ label: "Search - Brand", count: 3000, share: 0.6, denominator: 5000, confidence: high }],
    });
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, withBadges))));
    render(<DashboardPage />);
    await tile("Total calls");
    for (const name of ["Calls by outcome", "Calls by campaign"]) {
      const section = screen.getByRole("region", { name });
      expect(within(section).getByLabelText("Confidence High: based on 5000 calls")).toBeInTheDocument();
    }
  });

  it("shows no badge on a rate without confidence", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(200, summary()))));
    render(<DashboardPage />);
    const answer = await tile("Answer rate");
    expect(within(answer).queryByLabelText(/^Confidence /)).not.toBeInTheDocument();
  });
});

describe("DashboardPage AI takeaways (spec 4 T047)", () => {
  it("opening the panel writes takeaways for the page's version mode", async () => {
    const fetchMock = vi.fn((url: string) => {
      if (url.endsWith("/api/ai/status")) {
        return Promise.resolve(json(200, { ai_enabled: true, cap_reached: false, limit_reached: false }));
      }
      if (url.endsWith("/api/ai/takeaways")) {
        return Promise.resolve(json(200, { status: "ok", dropped: 0, message: null, cached: false, cost_usd: 0,
          takeaways: [{ statement: "Answer rate is 80.0%.", next_step: "Keep it up.", figures: [{ label: "Answer rate", shown_value: "80.0%" }] }] }));
      }
      return Promise.resolve(json(200, summary()));
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<DashboardPage />);
    const toggle = await screen.findByRole("button", { name: "AI takeaways" });
    expect(toggle.closest(".page-header")).not.toBeNull();
    await userEvent.click(toggle);
    expect(await screen.findByText("Answer rate is 80.0%.")).toBeInTheDocument();
    const call = fetchMock.mock.calls.find(([url]) => url.endsWith("/api/ai/takeaways")) as unknown as [string, RequestInit];
    expect(JSON.parse(call[1].body as string)).toEqual({ page: "dashboard", version_mode: "latest" });
  });
});
