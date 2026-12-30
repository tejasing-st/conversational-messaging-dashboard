/**
 * Tests for the Scoring page (spec 3 T047; FR-215 to FR-223, FR-229, FR-230).
 */
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import App from "../src/App";
import { CONFIDENCE_EXPLANATION } from "../src/components/ConfidenceBadge";
import ScoringPage from "../src/pages/ScoringPage";
import { json } from "./SpendPage.test";

const UNAVAILABLE = "The dashboard can't reach the data right now. Please try again in a minute.";
const RULES = "Good: booked or qualified lead with every key step.";
const NOTE = "The AI judge uses the latest version of each call.";
const AI_OFF = "AI scoring is off. Add a Claude key to turn it on.";

/**
 * Build a share Figure with confidence.
 * @param count - Calls in the band.
 * @param answered - Answered calls.
 * @param label - Denominator label.
 * @returns The figure.
 */
function share(count: number, answered: number, label = "answered calls") {
  const level = answered >= 100 ? "High" : answered >= 30 ? "Medium" : "Low";
  return { value: count / answered, numerator: count, denominator: answered, denominator_label: label,
    note: null, confidence: { level, reason: `${level}: based on ${answered} calls`, calls: answered, missing_outcome: 0 } };
}

/**
 * Build a band summary.
 * @param label - Group label.
 * @param answered - Answered calls.
 * @param notAnswered - Not answered count (All agents only).
 * @returns The summary.
 */
function summary(label: string, answered: number, notAnswered: number | null = null) {
  return { label, answered, good: share(Math.round(answered * 0.4), answered),
    ok: share(Math.round(answered * 0.3), answered), poor: share(Math.round(answered * 0.2), answered),
    no_conversation: share(answered - Math.round(answered * 0.4) - Math.round(answered * 0.3) - Math.round(answered * 0.2), answered),
    not_answered: notAnswered };
}

/**
 * Build a judge section.
 * @param overrides - Fields to replace.
 * @returns The section.
 */
function judge(overrides: Record<string, unknown> = {}) {
  return { available: true, message: null, has_run: false, sample_size: 0, scored: 0, failed: 0,
    agreement: null, disagreements: [], failures: [], note: NOTE, ...overrides };
}

/**
 * Build a ScoringView.
 * @param overrides - Fields to replace.
 * @returns The view.
 */
function scoringView(overrides: Record<string, unknown> = {}) {
  return { version_mode: "latest", has_data: true, empty_message: null, conversations_loaded: true,
    rules_text: RULES, caption: "Shares are out of answered calls.",
    summaries: [summary("All agents", 1000, 1080), summary("Human agents", 800), summary("AI agents", 200)],
    judge: judge(), ...overrides };
}

/**
 * Build an AiStatus.
 * @param overrides - Fields to replace.
 * @returns The status.
 */
function status(overrides: Record<string, unknown> = {}) {
  return { ai_enabled: true, model: "claude-sonnet-5-6", judge_spend_usd: 0.42, judge_limit_usd: 15,
    total_spend_usd: 0.42, project_cap_usd: 250, limit_reached: false, message: null, ...overrides };
}

/**
 * Stub fetch with handlers chosen by URL.
 * @param handlers - Functions returning a Response per URL part.
 * @returns The fetch mock.
 */
function routeFetch(handlers: { scoring?: () => Response; status?: () => Response; run?: () => Response }) {
  const mock = vi.fn((url: string, _init?: RequestInit) => {
    if (url.includes("/api/metrics/scoring")) return Promise.resolve((handlers.scoring ?? (() => json(200, scoringView())))());
    if (url.includes("/api/ai/status")) return Promise.resolve((handlers.status ?? (() => json(200, status())))());
    if (url.includes("/api/ai/judge-runs")) return Promise.resolve((handlers.run ?? (() => json(500, {})))());
    return Promise.reject(new Error(`unexpected ${url}`));
  });
  vi.stubGlobal("fetch", mock);
  return mock;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("Scoring page", () => {
  it("has a Scoring link right after Paths in the main navigation", () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>(() => {})));
    render(<App />);
    const labels = within(screen.getByRole("navigation", { name: "Main" }))
      .getAllByRole("button")
      .map((button) => button.textContent);
    expect(labels.indexOf("Call quality")).toBe(labels.indexOf("Call steps") + 1);
  });

  it("shows the band table, rules, Not answered count and confidence line", async () => {
    routeFetch({});
    render(<ScoringPage />);
    const table = await screen.findByRole("table", { name: "Score bands" });
    const rows = within(table).getAllByRole("row");
    expect(rows).toHaveLength(4);
    expect(within(rows[1]).getByText("All agents")).toBeInTheDocument();
    expect(within(rows[1]).getByText("400 of 1,000 answered calls")).toBeInTheDocument();
    expect(within(rows[1]).getAllByText("High").length).toBeGreaterThan(0);
    expect(screen.getByText(RULES)).toBeInTheDocument();
    expect(screen.getByText("Not answered: 1,080 calls")).toBeInTheDocument();
    expect(screen.getByText(CONFIDENCE_EXPLANATION)).toBeInTheDocument();
  });

  it("keeps the run cost line after the page refreshes with the new results", async () => {
    let runs = 0;
    const scoredJudge = judge({ has_run: true, sample_size: 100, scored: 100, agreement: share(65, 100, "calls the judge scored") });
    vi.stubGlobal("fetch", vi.fn((url: string) => {
      if (url.includes("/api/metrics/scoring")) {
        if (!runs) return Promise.resolve(json(200, scoringView()));
        // The refresh after a run arrives a little later, as it does over a real network, so the
        // page renders its loading state in between.
        return new Promise<Response>((resolve) =>
          setTimeout(() => resolve(json(200, scoringView({ judge: scoredJudge }))), 20));
      }
      if (url.includes("/api/ai/status")) return Promise.resolve(json(200, status()));
      if (url.includes("/api/ai/judge-runs")) {
        runs += 1;
        return Promise.resolve(json(200, { scored_now: 100, skipped_cached: 0, failed_now: 0, run_cost_usd: 0.33,
          judge_spend_usd: 0.75, judge_limit_usd: 15, limit_reached: false, message: null }));
      }
      return Promise.reject(new Error(`unexpected ${url}`));
    }));
    render(<ScoringPage />);
    await userEvent.click(await screen.findByRole("button", { name: "Score a sample with AI" }));
    // Wait until the refreshed view (with the judge results) is on screen.
    expect(await screen.findByText("65 of 100 calls the judge scored")).toBeInTheDocument();
    expect(screen.getByText("Run cost: $0.33")).toBeInTheDocument();
  });

  it("shows the AI-off message and no button when there is no key", async () => {
    routeFetch({
      scoring: () => json(200, scoringView({ judge: judge({ available: false, message: AI_OFF }) })),
      status: () => json(200, status({ ai_enabled: false, message: AI_OFF })),
    });
    render(<ScoringPage />);
    expect(await screen.findByText(AI_OFF)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Score a sample with AI" })).not.toBeInTheDocument();
    expect(screen.getByRole("table", { name: "Score bands" })).toBeInTheDocument();
  });

  it("shows spend, the latest-version note and runs the judge", async () => {
    let runs = 0;
    const scored = judge({
      has_run: true, sample_size: 100, scored: 98, failed: 2,
      agreement: share(83, 98, "calls the judge scored"),
      disagreements: [{ call_id: "c_000123", rule_band: "OK", judge_band: "Good", reason: "Booked quickly." }],
      failures: [{ call_id: "c_000456", reason: "AI could not score: the model declined to answer." }],
    });
    const fetchMock = routeFetch({
      scoring: () => json(200, scoringView({ judge: runs ? scored : judge() })),
      status: () => json(200, status(runs ? { judge_spend_usd: 0.87 } : {})),
      run: () => {
        runs += 1;
        return json(200, { scored_now: 98, skipped_cached: 0, failed_now: 2, run_cost_usd: 0.45,
          judge_spend_usd: 0.87, judge_limit_usd: 15, limit_reached: false, message: null });
      },
    });
    render(<ScoringPage />);
    expect(await screen.findByText("AI judge spend: $0.42 of $15")).toBeInTheDocument();
    expect(screen.getByText(NOTE)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Score a sample with AI" }));
    expect(await screen.findByText("Run cost: $0.45")).toBeInTheDocument();
    expect(await screen.findByText("AI judge spend: $0.87 of $15")).toBeInTheDocument();
    expect(screen.getByText("83 of 98 calls the judge scored")).toBeInTheDocument();
    const disagreements = screen.getByRole("table", { name: "Disagreements" });
    expect(within(disagreements).getByText("c_000123")).toBeInTheDocument();
    expect(within(disagreements).getByText("Booked quickly.")).toBeInTheDocument();
    expect(screen.getByText("AI could not score: the model declined to answer.")).toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([u, init]) => String(u).includes("/api/ai/judge-runs")
      && (init as RequestInit | undefined)?.method === "POST")).toBe(true);
  });

  it("shows a running state while the judge works", async () => {
    vi.stubGlobal("fetch", vi.fn((url: string) => {
      if (url.includes("/api/ai/judge-runs")) return new Promise<Response>(() => {});
      if (url.includes("/api/ai/status")) return Promise.resolve(json(200, status()));
      return Promise.resolve(json(200, scoringView()));
    }));
    render(<ScoringPage />);
    await userEvent.click(await screen.findByRole("button", { name: "Score a sample with AI" }));
    expect(screen.getByText(/Scoring calls with AI/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Score a sample with AI" })).toBeDisabled();
  });

  it("disables the button and says so when the limit is reached", async () => {
    const limit = "AI judge spend has reached the $15 limit, so no more calls were scored.";
    routeFetch({ status: () => json(200, status({ judge_spend_usd: 15, limit_reached: true, message: limit })) });
    render(<ScoringPage />);
    expect(await screen.findByText(limit)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Score a sample with AI" })).toBeDisabled();
  });

  it("keeps the bands and offers Try again when the AI service is down", async () => {
    // The AI service stays down until the marketer presses Try again (the takeaways button
    // also asks for the status when the page opens).
    let down = true;
    routeFetch({
      scoring: () => json(200, scoringView({ judge: judge({ available: false,
        message: "The AI judge can't be reached right now." }) })),
      status: () => (down
        ? json(502, { message: UNAVAILABLE, details: { service: "AI" } })
        : json(200, status())),
    });
    render(<ScoringPage />);
    expect(await screen.findByText(UNAVAILABLE)).toBeInTheDocument();
    expect(screen.getByRole("table", { name: "Score bands" })).toBeInTheDocument();
    down = false;
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText("AI judge spend: $0.42 of $15")).toBeInTheDocument();
  });

  it("asks for the latest version of each call and shows no version switch", async () => {
    const fetchMock = routeFetch({});
    render(<ScoringPage />);
    await screen.findByRole("table", { name: "Score bands" });
    const scoringCalls = fetchMock.mock.calls.map(([u]) => String(u)).filter((u) => u.includes("/api/metrics/scoring"));
    expect(scoringCalls.every((u) => u.endsWith("version_mode=latest"))).toBe(true);
    expect(screen.queryByText("Count calls by")).toBeNull();
    expect(screen.queryByRole("radio", { name: "All versions" })).toBeNull();
  });

  it("shows the empty message when no calls are loaded", async () => {
    const message = "No calls loaded yet. Upload a calls file to see scoring.";
    routeFetch({ scoring: () => json(200, scoringView({ has_data: false, empty_message: message, summaries: [] })) });
    render(<ScoringPage />);
    expect(await screen.findByText(message)).toBeInTheDocument();
  });
});

describe("Scoring page AI takeaways", () => {
  it("opens the side panel from the header and asks for scoring takeaways", async () => {
    const mock = vi.fn((url: string, _init?: RequestInit) => {
      if (url.includes("/api/metrics/scoring")) return Promise.resolve(json(200, scoringView()));
      if (url.includes("/api/ai/status")) return Promise.resolve(json(200, status()));
      if (url.endsWith("/api/ai/takeaways")) {
        return Promise.resolve(json(200, { status: "ok", dropped: 0, message: null, cached: false, cost_usd: 0,
          takeaways: [{ statement: "Takeaway one.", next_step: "Do it.", figures: [{ label: "A figure", shown_value: "1" }] }] }));
      }
      return Promise.reject(new Error(`unexpected ${url}`));
    });
    vi.stubGlobal("fetch", mock);
    render(<ScoringPage />);
    await screen.findByRole("table", { name: "Score bands" });
    const toggle = screen.getByRole("button", { name: "AI takeaways" });
    expect(toggle.closest(".page-header")).not.toBeNull();
    await userEvent.click(toggle);
    expect(await screen.findByText("Takeaway one.")).toBeInTheDocument();
    const call = mock.mock.calls.find(([url]) => url.endsWith("/api/ai/takeaways")) as unknown as [string, RequestInit];
    expect(JSON.parse(call[1].body as string)).toEqual({ page: "scoring", version_mode: "latest" });
  });
});
