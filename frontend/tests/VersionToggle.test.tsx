/**
 * Tests for the version toggle (task T057, spec FR-018): opens in "latest version" mode, shows
 * the caption next to the toggle, refetches with the chosen mode, and always shows the active
 * choice.
 */
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import VersionToggle from "../src/components/VersionToggle";
import DashboardPage from "../src/pages/DashboardPage";
import { withAiStatus } from "./SpendPage.test";

const CAPTION =
  "All versions counts every update of a call, so one call can be counted more than once.";

/**
 * Build a minimal MetricsSummary for a version mode.
 * @param mode - "latest" or "all".
 * @param total - Total calls to report.
 * @returns The summary object.
 */
function summary(mode: "latest" | "all", total: number) {
  const ratio = { value: 1, numerator: total, denominator: total, denominator_label: "calls", note: null };
  return {
    version_mode: mode,
    has_data: true,
    total_calls: total,
    answer_rate: ratio,
    outcome_breakdown: [{ label: "Booked", count: total, share: 1, denominator: total }],
    total_revenue: 0,
    revenue_per_call: { ...ratio, value: 0, numerator: 0 },
    average_booking_value: { ...ratio, value: 0, numerator: 0, denominator_label: "booked calls" },
    calls_by_day: [{ date: "2026-10-12", count: total }],
    average_duration_seconds: ratio,
    calls_by_campaign: [{ label: "No campaign", count: total, share: 1, denominator: total }],
  };
}

/**
 * Create a fetch Response with a JSON body.
 * @param body - JSON body.
 * @returns The Response.
 */
function json(body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status: 200,
    headers: { "content-type": "application/json" },
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("VersionToggle component", () => {
  it("shows both choices, marks the active one and shows the caption", () => {
    render(<VersionToggle value="latest" onChange={() => {}} />);
    expect(screen.getByRole("radio", { name: "Latest version of each call" })).toBeChecked();
    expect(screen.getByRole("radio", { name: "All versions" })).not.toBeChecked();
    expect(screen.getByText(CAPTION)).toBeInTheDocument();
  });

  it("reports the chosen mode", async () => {
    const onChange = vi.fn();
    render(<VersionToggle value="latest" onChange={onChange} />);
    await userEvent.setup().click(screen.getByRole("radio", { name: "All versions" }));
    expect(onChange).toHaveBeenCalledWith("all");
  });
});

describe("Dashboard with version toggle", () => {
  it("opens in latest mode and shows the active choice", async () => {
    const fetchMock = vi.fn().mockResolvedValue(json(summary("latest", 5000)));
    vi.stubGlobal("fetch", withAiStatus(fetchMock));
    render(<DashboardPage />);
    expect(await screen.findByRole("group", { name: "Total calls" })).toHaveTextContent("5,000");
    expect(fetchMock.mock.calls[0][0]).toMatch(/version_mode=latest$/);
    expect(screen.getByRole("radio", { name: "Latest version of each call" })).toBeChecked();
    expect(screen.getByText("Showing: latest version of each call")).toBeInTheDocument();
    expect(screen.getByText(CAPTION)).toBeInTheDocument();
  });

  it("refetches with the chosen mode and updates the active label", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(json(summary("latest", 5000)))
      .mockResolvedValueOnce(json(summary("all", 5411)));
    vi.stubGlobal("fetch", withAiStatus(fetchMock));
    const user = userEvent.setup();
    render(<DashboardPage />);
    await screen.findByRole("group", { name: "Total calls" });

    await user.click(screen.getByRole("radio", { name: "All versions" }));
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(fetchMock.mock.calls[1][0]).toMatch(/version_mode=all$/);
    const total = await screen.findByRole("group", { name: "Total calls" });
    expect(total).toHaveTextContent("5,411");
    expect(screen.getByText("Showing: all versions")).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: "All versions" })).toBeChecked();
  });

  it("keeps the toggle visible while loading", () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>(() => {})));
    render(<DashboardPage />);
    expect(screen.getByText("Loading…")).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: "Latest version of each call" })).toBeChecked();
  });
});
