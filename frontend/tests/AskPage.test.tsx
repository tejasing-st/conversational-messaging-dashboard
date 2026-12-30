/**
 * Tests for the Ask a question page (spec 4 T023; FR-301 to FR-309, FR-325).
 */
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import App from "../src/App";
import AskPage from "../src/pages/AskPage";
import { json } from "./SpendPage.test";

const UNAVAILABLE = "The dashboard can't reach the data right now. Please try again in a minute.";
const OFF = "AI questions are off. Add a Claude key to turn them on.";
const CAP = "AI spend has reached the $250 cap. Nothing else will be sent.";

const OPTIONS = {
  metrics: [
    { key: "booking_rate", label: "Booking rate", kind: "percent", denominator_label: "answered calls", description: "Booked out of answered" },
    { key: "calls", label: "Calls", kind: "count", denominator_label: null, description: "Number of calls" },
  ],
  groupings: [{ key: "none", label: "No grouping" }, { key: "channel", label: "Channel" }],
  campaigns: [{ key: "cmp_social", label: "Social Ads" }],
  channels: [{ key: "social", label: "Social" }, { key: "paid_search", label: "Paid Search" }],
  locations: [{ key: "loc_1", label: "Downtown" }],
  agents: [],
  agent_types: [{ key: "human", label: "Human" }, { key: "ai", label: "AI" }],
  outcomes: [{ key: "booked", label: "Booked" }],
  data_range: { start: "2026-10-10", end: "2026-10-12" },
  examples: ["Which channel had the highest booking rate?", "Example two?", "Example three?"],
  quick_questions: ["Which channel had the highest booking rate?", "Example two?", "Example three?", "Quick four?"],
  question_groups: [
    { topic: "Calls", questions: ["How many calls?", "Calls by day?"] },
    { topic: "Spend", questions: ["Spend by campaign?", "Cost per lead by campaign?", "Return on spend?"] },
  ],
};

/**
 * AI status as the gateway returns it.
 * @param overrides - Fields to replace.
 * @returns The status.
 */
function status(overrides: Record<string, unknown> = {}) {
  return {
    ai_enabled: true, model: "claude-sonnet-5-6", judge_spend_usd: 0, judge_limit_usd: 15,
    total_spend_usd: 1, project_cap_usd: 250, limit_reached: false, cap_reached: false,
    message: null, ...overrides,
  };
}

const STRUCTURED = {
  metric: "booking_rate", group_by: "channel", filters: { campaigns: [], channels: [], locations: [], agent_types: [], outcomes: [] },
  version_mode: "latest", sort: "highest", limit: null, notes: [],
};

/**
 * A grouped QueryAnswer with two rows.
 * @param overrides - Fields to replace.
 * @returns The answer.
 */
function answer(overrides: Record<string, unknown> = {}) {
  return {
    question: STRUCTURED,
    reading: "Booking rate · grouped by channel · all dates · latest version of each call · out of answered calls",
    metric_label: "Booking rate", metric_kind: "percent", denominator_label: "answered calls",
    rows: [
      { key: "social", label: "Social", value: { value: 0.5, numerator: 20, denominator: 40, denominator_label: "answered calls", note: null,
        confidence: { level: "Medium", reason: "Medium: based on 40 calls", calls: 40, missing_outcome: 0 } } },
      { key: "paid_search", label: "Paid Search", value: { value: null, numerator: 0, denominator: 0, denominator_label: "answered calls", note: "No answered calls yet", confidence: null } },
    ],
    has_rows: true, empty_message: null, data_range: OPTIONS.data_range, period: null,
    notes: ["Spend counts whole campaigns; the outcome filter narrows calls only."],
    ...overrides,
  };
}

/**
 * A QuestionResult.
 * @param overrides - Fields to replace.
 * @returns The result.
 */
function result(overrides: Record<string, unknown> = {}) {
  return {
    status: "answered", structured: STRUCTURED, answer: answer(), notes: ["I read 'best' as highest booking rate."],
    unknown_names: [], message: null, examples: [], cached: false, cost_usd: 0.004, ...overrides,
  };
}

/**
 * A fetch mock that answers by path. Unknown paths never resolve.
 * @param handlers - Responses keyed by "METHOD path".
 * @returns The mock.
 */
function routes(handlers: Record<string, () => Response>) {
  return vi.fn((url: string, init?: RequestInit) => {
    const path = new URL(url).pathname;
    const key = `${init?.method ?? "GET"} ${path}`;
    const handler = handlers[key];
    return handler ? Promise.resolve(handler()) : new Promise<Response>(() => {});
  });
}

/**
 * The standard handlers: options, status, and the two answer routes.
 * @param extra - Handlers to add or replace.
 * @returns The handlers.
 */
function base(extra: Record<string, () => Response> = {}) {
  return {
    "GET /api/query/options": () => json(200, OPTIONS),
    "GET /api/ai/status": () => json(200, status()),
    "POST /api/ai/questions": () => json(200, result()),
    "POST /api/query": () => json(200, answer()),
    ...extra,
  };
}

/** Paths the mock was called with, as "METHOD path". */
function calledPaths(mock: ReturnType<typeof routes>) {
  return mock.mock.calls.map(([url, init]) => `${(init as RequestInit | undefined)?.method ?? "GET"} ${new URL(url as string).pathname}`);
}

/**
 * Type a question and press Ask.
 * @param text - The question.
 */
async function ask(text = "Which channel is best?") {
  const box = await screen.findByLabelText("Your question");
  await userEvent.type(box, text);
  await userEvent.click(screen.getByRole("button", { name: "Ask" }));
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("Ask a question page", () => {
  it("has an Ask a question link right after Dashboard in the main navigation", () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>(() => {})));
    render(<App />);
    const labels = within(screen.getByRole("navigation", { name: "Main" }))
      .getAllByRole("button")
      .map((button) => button.textContent);
    expect(labels.indexOf("Ask a question")).toBe(labels.indexOf("Dashboard") + 1);
  });

  it("shows Loading… while the options load", () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>(() => {})));
    render(<AskPage />);
    expect(screen.getByText("Loading…")).toBeInTheDocument();
  });

  it("limits the question to 500 characters with a counter and disables Ask when empty", async () => {
    vi.stubGlobal("fetch", routes(base()));
    render(<AskPage />);
    const box = await screen.findByLabelText("Your question");
    expect(box).toHaveAttribute("maxLength", "500");
    expect(screen.getByRole("button", { name: "Ask" })).toBeDisabled();
    expect(screen.getByText("0 / 500")).toBeInTheDocument();
    await userEvent.type(box, "Calls?");
    expect(screen.getByText("6 / 500")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Ask" })).toBeEnabled();
  });

  it("shows the reading, notes, AI label, answer table and chart for a grouped answer", async () => {
    vi.stubGlobal("fetch", routes(base()));
    const { container } = render(<AskPage />);
    await ask();
    expect(await screen.findByText(answer().reading)).toBeInTheDocument();
    expect(screen.getByText("I read 'best' as highest booking rate.")).toBeInTheDocument();
    expect(screen.getByText(answer().notes[0])).toBeInTheDocument();
    expect(screen.getByLabelText("This text was written by AI")).toBeInTheDocument();
    const table = screen.getByRole("table", { name: "Answer" });
    const rows = within(table).getAllByRole("row");
    expect(within(rows[1]).getByText("Social")).toBeInTheDocument();
    expect(within(rows[1]).getByText("50.0%")).toBeInTheDocument();
    expect(within(rows[1]).getByText("20 of 40 answered calls")).toBeInTheDocument();
    expect(within(rows[1]).getByText("Medium")).toBeInTheDocument();
    expect(within(rows[2]).getByText("—")).toBeInTheDocument();
    expect(within(rows[2]).getByText("No answered calls yet")).toBeInTheDocument();
    expect(container.querySelector(".recharts-wrapper")).not.toBeNull();
  });

  it("shows no chart for an ungrouped answer", async () => {
    const single = answer({ question: { ...STRUCTURED, group_by: "none" },
      rows: [{ key: "all", label: "All calls", value: { value: 120, numerator: null, denominator: null, denominator_label: null, note: null, confidence: null } }] });
    vi.stubGlobal("fetch", routes(base({ "POST /api/ai/questions": () => json(200, result({ answer: single, structured: single.question })) })));
    const { container } = render(<AskPage />);
    await ask();
    expect(await screen.findByRole("table", { name: "Answer" })).toBeInTheDocument();
    expect(container.querySelector(".recharts-wrapper")).toBeNull();
  });

  it("shows the message and examples for an unsupported question, with no numbers", async () => {
    vi.stubGlobal("fetch", routes(base({ "POST /api/ai/questions": () => json(200, result({
      status: "unsupported", structured: null, answer: null, notes: [],
      message: "I can't answer that yet. I can only read figures.", examples: OPTIONS.examples })) })));
    render(<AskPage />);
    await ask("delete the Social Ads campaign");
    expect(await screen.findByText("I can't answer that yet. I can only read figures.")).toBeInTheDocument();
    expect(within(screen.getByRole("region", { name: "AI reading" })).getByText("Example two?")).toBeInTheDocument();
    expect(screen.queryByRole("table", { name: "Answer" })).toBeNull();
  });

  it("lists unknown names with their suggestions", async () => {
    vi.stubGlobal("fetch", routes(base({ "POST /api/ai/questions": () => json(200, result({
      status: "unknown_names", structured: null, answer: null,
      message: "Some names in the question aren't in the loaded data.",
      unknown_names: [{ field: "channels", name: "Socail", suggestions: ["Social"] },
        { field: "channels", name: "Billboards", suggestions: [] }] })) })));
    render(<AskPage />);
    await ask();
    expect(await screen.findByText(/Socail/)).toHaveTextContent("Did you mean: Social?");
    expect(screen.getByText(/Billboards/)).toHaveTextContent("No close match");
  });

  it("shows the unreadable message", async () => {
    vi.stubGlobal("fetch", routes(base({ "POST /api/ai/questions": () => json(200, result({
      status: "unreadable", structured: null, answer: null, notes: [],
      message: "The AI couldn't read that question. Try rephrasing it." })) })));
    render(<AskPage />);
    await ask();
    expect(await screen.findByText("The AI couldn't read that question. Try rephrasing it.")).toBeInTheDocument();
  });

  it("shows the empty-match message", async () => {
    const empty = answer({ rows: [], has_rows: false, notes: [],
      empty_message: "No calls match this question. The data covers Oct 10, 2026 – Oct 12, 2026." });
    vi.stubGlobal("fetch", routes(base({ "POST /api/ai/questions": () => json(200, result({ answer: empty })) })));
    render(<AskPage />);
    await ask();
    expect(await screen.findByText(String(empty.empty_message))).toBeInTheDocument();
  });

  it("answers dropdown changes through /api/query and never the AI", async () => {
    const mock = routes(base());
    vi.stubGlobal("fetch", mock);
    render(<AskPage />);
    await userEvent.selectOptions(await screen.findByLabelText("Metric"), "booking_rate");
    await userEvent.selectOptions(screen.getByLabelText("Group by"), "channel");
    expect(await screen.findByRole("table", { name: "Answer" })).toBeInTheDocument();
    const paths = calledPaths(mock);
    expect(paths).toContain("POST /api/query");
    expect(paths).not.toContain("POST /api/ai/questions");
    const body = JSON.parse((mock.mock.calls.at(-1)?.[1] as RequestInit).body as string);
    expect(body).toMatchObject({ metric: "booking_rate", group_by: "channel", version_mode: "latest" });
    expect(screen.queryByLabelText("This text was written by AI")).toBeNull();
  });

  it("asks for the latest version of each call and shows no version switch", async () => {
    const mock = routes(base());
    vi.stubGlobal("fetch", mock);
    render(<AskPage />);
    await ask();
    await screen.findByRole("table", { name: "Answer" });
    const call = mock.mock.calls.find(([url]) => (url as string).endsWith("/api/ai/questions"));
    expect(JSON.parse((call?.[1] as RequestInit).body as string)).toEqual({ question: "Which channel is best?", version_mode: "latest" });
    expect(screen.queryByText("Count calls by")).toBeNull();
    expect(screen.queryByRole("radio", { name: "All versions" })).toBeNull();
  });

  it("with no key shows the off message, and the dropdowns still answer", async () => {
    const mock = routes(base({ "GET /api/ai/status": () => json(200, status({ ai_enabled: false })) }));
    vi.stubGlobal("fetch", mock);
    render(<AskPage />);
    expect(await screen.findByText(OFF)).toBeInTheDocument();
    expect(screen.getByLabelText("Your question")).toBeDisabled();
    await userEvent.selectOptions(screen.getByLabelText("Metric"), "calls");
    expect(await screen.findByRole("table", { name: "Answer" })).toBeInTheDocument();
  });

  it("uses cap_reached, not limit_reached, for the cap message", async () => {
    vi.stubGlobal("fetch", routes(base({ "GET /api/ai/status": () => json(200, status({ limit_reached: true })) })));
    const { unmount } = render(<AskPage />);
    await screen.findByLabelText("Your question");
    expect(screen.queryByText(CAP)).toBeNull();
    expect(screen.getByLabelText("Your question")).toBeEnabled();
    unmount();
    vi.stubGlobal("fetch", routes(base({ "GET /api/ai/status": () => json(200, status({ limit_reached: true, cap_reached: true })) })));
    render(<AskPage />);
    expect(await screen.findByText(CAP)).toBeInTheDocument();
    expect(screen.getByLabelText("Your question")).toBeDisabled();
  });

  it("shows can't reach with Try again when the AI service is down", async () => {
    let fail = true;
    vi.stubGlobal("fetch", routes(base({ "POST /api/ai/questions": () => {
      if (fail) { fail = false; return json(502, { message: UNAVAILABLE, details: { service: "AI" } }); }
      return json(200, result());
    } })));
    render(<AskPage />);
    await ask();
    expect(await screen.findByText(UNAVAILABLE)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("table", { name: "Answer" })).toBeInTheDocument();
  });

  it("shows Reading your question… while the AI works", async () => {
    vi.stubGlobal("fetch", routes(base({ "POST /api/ai/questions": undefined as unknown as () => Response })));
    render(<AskPage />);
    await ask();
    expect(screen.getByText("Reading your question…")).toBeInTheDocument();
  });

  it("shows a filter the AI read with two values and keeps both when another field changes", async () => {
    const two = { ...STRUCTURED, filters: { ...STRUCTURED.filters, channels: ["social", "paid_search"] } };
    const mock = routes(base({ "POST /api/ai/questions": () => json(200, result({ structured: two, answer: answer({ question: two }) })) }));
    vi.stubGlobal("fetch", mock);
    render(<AskPage />);
    await ask("Booking rate for social and paid search?");
    await screen.findByRole("table", { name: "Answer" });
    const channel = screen.getByLabelText("Channel") as HTMLSelectElement;
    expect(channel.selectedOptions[0].textContent).toBe("Social + Paid Search");
    await userEvent.selectOptions(screen.getByLabelText("Group by"), "none");
    const body = JSON.parse((mock.mock.calls.at(-1)?.[1] as RequestInit).body as string);
    expect(body.filters.channels).toEqual(["social", "paid_search"]);
    await userEvent.selectOptions(screen.getByLabelText("Channel"), "social");
    const after = JSON.parse((mock.mock.calls.at(-1)?.[1] as RequestInit).body as string);
    expect(after.filters.channels).toEqual(["social"]);
  });

  it("when the AI service is down the dropdowns still answer, and only the question box can't reach", async () => {
    let statusFails = true;
    const mock = routes(base({ "GET /api/ai/status": () => {
      if (statusFails) { statusFails = false; return json(502, { message: UNAVAILABLE, details: { service: "AI" } }); }
      return json(200, status());
    } }));
    vi.stubGlobal("fetch", mock);
    render(<AskPage />);
    expect(await screen.findByText(UNAVAILABLE)).toBeInTheDocument();
    expect(screen.getByLabelText("Your question")).toBeDisabled();
    await userEvent.selectOptions(screen.getByLabelText("Metric"), "calls");
    expect(await screen.findByRole("table", { name: "Answer" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByLabelText("Your question")).toBeEnabled();
    expect(screen.queryByText(UNAVAILABLE)).toBeNull();
  });

  it("answers an 'every version' reading for the latest version of each call, with a note", async () => {
    const read = { ...STRUCTURED, version_mode: "all", limit: 3 };
    const mock = routes(base({ "POST /api/ai/questions": () => json(200, result({ structured: read, answer: answer({ question: read }) })) }));
    vi.stubGlobal("fetch", mock);
    render(<AskPage />);
    await ask("Top 3 channels by booking rate, every version?");
    expect(await screen.findByText("Counted the latest version of each call.")).toBeInTheDocument();
    expect(screen.getByRole("table", { name: "Answer" })).toBeInTheDocument();
    // Worked out again through Analytics (no AI cost), for the latest version, keeping the limit.
    const rerun = JSON.parse((mock.mock.calls.at(-1)?.[1] as RequestInit).body as string);
    expect(calledPaths(mock).at(-1)).toBe("POST /api/query");
    expect(rerun).toMatchObject({ version_mode: "latest", limit: 3 });
    await userEvent.selectOptions(screen.getByLabelText("Sort"), "lowest");
    const body = JSON.parse((mock.mock.calls.at(-1)?.[1] as RequestInit).body as string);
    expect(body).toMatchObject({ version_mode: "latest", limit: 3, sort: "lowest" });
  });

  it("has an Answered filter that sends true, false or null", async () => {
    const mock = routes(base());
    vi.stubGlobal("fetch", mock);
    render(<AskPage />);
    await userEvent.selectOptions(await screen.findByLabelText("Metric"), "calls");
    const answered = screen.getByLabelText("Answered");
    const last = () => JSON.parse((mock.mock.calls.at(-1)?.[1] as RequestInit).body as string).filters.answered;
    await userEvent.selectOptions(answered, "yes");
    expect(last()).toBe(true);
    await userEvent.selectOptions(answered, "no");
    expect(last()).toBe(false);
    await userEvent.selectOptions(answered, "");
    expect(last()).toBeNull();
  });
});

describe("Ask page ready-made questions", () => {
  /**
   * The question body of each AI question request.
   * @param mock - The fetch mock.
   * @returns The questions sent, in order.
   */
  function sentQuestions(mock: ReturnType<typeof routes>) {
    return mock.mock.calls
      .filter(([url, init]) => (init as RequestInit | undefined)?.method === "POST" && new URL(url as string).pathname === "/api/ai/questions")
      .map(([, init]) => JSON.parse((init as RequestInit).body as string).question as string);
  }

  it("shows the service's one-click questions as buttons, in order", async () => {
    vi.stubGlobal("fetch", routes(base()));
    render(<AskPage />);
    const group = await screen.findByRole("group", { name: "Sample questions" });
    const labels = within(group).getAllByRole("button").map((b) => b.textContent);
    expect(labels).toEqual(OPTIONS.quick_questions);
  });

  it("a sample button fills the box and asks it straight away", async () => {
    const mock = routes(base());
    vi.stubGlobal("fetch", mock);
    render(<AskPage />);
    const group = await screen.findByRole("group", { name: "Sample questions" });
    await userEvent.click(within(group).getByRole("button", { name: "Example two?" }));
    expect(screen.getByLabelText("Your question")).toHaveValue("Example two?");
    expect(await screen.findByRole("table", { name: "Answer" })).toBeInTheDocument();
    expect(sentQuestions(mock)).toEqual(["Example two?"]);
  });

  it("lists every ready-made question by topic, and picking one asks it", async () => {
    const mock = routes(base());
    vi.stubGlobal("fetch", mock);
    render(<AskPage />);
    const browse = await screen.findByLabelText("Browse questions");
    const groups = within(browse).getAllByRole("group").map((g) => g.getAttribute("label"));
    expect(groups).toEqual(OPTIONS.question_groups.map((g) => g.topic));
    const total = OPTIONS.question_groups.reduce((n, g) => n + g.questions.length, 0);
    expect(within(browse).getAllByRole("option")).toHaveLength(total + 1);
    const pick = OPTIONS.question_groups[1].questions[1];
    await userEvent.selectOptions(browse, pick);
    expect(screen.getByLabelText("Your question")).toHaveValue(pick);
    expect(await screen.findByRole("table", { name: "Answer" })).toBeInTheDocument();
    expect(sentQuestions(mock)).toEqual([pick]);
    expect(browse).toHaveValue("");
  });

  it("ready-made questions are off with no key", async () => {
    vi.stubGlobal("fetch", routes(base({ "GET /api/ai/status": () => json(200, status({ ai_enabled: false })) })));
    render(<AskPage />);
    const group = await screen.findByRole("group", { name: "Sample questions" });
    for (const b of within(group).getAllByRole("button")) expect(b).toBeDisabled();
    expect(screen.getByLabelText("Browse questions")).toBeDisabled();
  });

  it("ready-made questions wait while a question is being answered", async () => {
    vi.stubGlobal("fetch", routes(base({ "POST /api/ai/questions": () => new Promise<Response>(() => {}) as never })));
    render(<AskPage />);
    const group = await screen.findByRole("group", { name: "Sample questions" });
    await userEvent.click(within(group).getAllByRole("button")[0]);
    expect(await screen.findByText("Reading your question…")).toBeInTheDocument();
    expect(within(group).getAllByRole("button")[1]).toBeDisabled();
    expect(screen.getByLabelText("Browse questions")).toBeDisabled();
  });
});

describe("Ask page answer panel", () => {
  it("shows no panel and no Answer button before anything is asked", async () => {
    vi.stubGlobal("fetch", routes(base()));
    render(<AskPage />);
    await screen.findByLabelText("Your question");
    expect(screen.queryByRole("complementary", { name: "Answer panel" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Answer" })).toBeNull();
  });

  it("opens the side panel with the answer when a question is asked, controls stay on the page", async () => {
    vi.stubGlobal("fetch", routes(base()));
    render(<AskPage />);
    await ask();
    const panel = await screen.findByRole("complementary", { name: "Answer panel" });
    expect(within(panel).getByRole("heading", { name: "Answer" })).toBeInTheDocument();
    expect(await within(panel).findByRole("table", { name: "Answer" })).toBeInTheDocument();
    expect(within(panel).getByText(answer().reading)).toBeInTheDocument();
    // The question box, picker and dropdowns are not inside the panel.
    expect(within(panel).queryByLabelText("Your question")).toBeNull();
    expect(within(panel).queryByLabelText("Metric")).toBeNull();
    expect(screen.getByLabelText("Metric")).toBeInTheDocument();
    expect(document.body.classList.contains("side-panel-open")).toBe(true);
  });

  it("shows the loading text and the AI's message inside the panel", async () => {
    vi.stubGlobal("fetch", routes(base({ "POST /api/ai/questions": () => json(200, result({
      status: "unreadable", structured: null, answer: null, notes: [],
      message: "The AI couldn't read that question. Try rephrasing it." })) })));
    render(<AskPage />);
    await ask();
    const panel = await screen.findByRole("complementary", { name: "Answer panel" });
    expect(await within(panel).findByText("The AI couldn't read that question. Try rephrasing it.")).toBeInTheDocument();
  });

  it("closes on Escape or the close button, and the Answer button reopens it", async () => {
    vi.stubGlobal("fetch", routes(base()));
    render(<AskPage />);
    await ask();
    await screen.findByRole("table", { name: "Answer" });
    const toggle = screen.getByRole("button", { name: "Answer" });
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByRole("complementary", { name: "Answer panel" })).toBeNull();
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(toggle).toHaveFocus();
    expect(document.body.classList.contains("side-panel-open")).toBe(false);
    await userEvent.click(toggle);
    const panel = screen.getByRole("complementary", { name: "Answer panel" });
    expect(within(panel).getByRole("table", { name: "Answer" })).toBeInTheDocument();
    await userEvent.click(within(panel).getByRole("button", { name: "Close answer" }));
    expect(screen.queryByRole("complementary", { name: "Answer panel" })).toBeNull();
  });

  it("reopens and updates on a dropdown change, keeping focus on the dropdown", async () => {
    const mock = routes(base());
    vi.stubGlobal("fetch", mock);
    render(<AskPage />);
    await ask();
    await screen.findByRole("table", { name: "Answer" });
    await userEvent.keyboard("{Escape}");
    const sort = screen.getByLabelText("Sort");
    await userEvent.selectOptions(sort, "lowest");
    const panel = await screen.findByRole("complementary", { name: "Answer panel" });
    expect(await within(panel).findByRole("table", { name: "Answer" })).toBeInTheDocument();
    expect(sort).toHaveFocus();
    expect(calledPaths(mock)).toContain("POST /api/query");
  });
});

describe("Ask a question page with several questions in one message (FR-302a)", () => {
  const CPL = answer({
    question: { ...STRUCTURED, metric: "cost_per_lead", group_by: "campaign" },
    reading: "Cost per lead · grouped by campaign · all dates",
    metric_label: "Cost per lead", metric_kind: "money", denominator_label: "leads",
    rows: [{ key: "cmp_social", label: "Social Ads", value: { value: 25, numerator: 500, denominator: 20, denominator_label: "leads", note: null,
      confidence: { level: "High", reason: "High", calls: 200, missing_outcome: 0 } } }],
    notes: [],
  });

  /**
   * A result for a message with three questions: answered, unsupported, answered.
   * @param third - Overrides for the third question's result.
   * @returns The result.
   */
  function multi(third: Record<string, unknown> = {}) {
    return result({
      question: "Which channel had the highest booking rate?",
      parts: [
        result({ question: "Which agent was friendliest?", status: "unsupported", structured: null, answer: null, notes: [],
          message: "I can't answer that yet.", examples: [], cost_usd: 0 }),
        result({ question: "What was the cost per lead for each campaign?", structured: CPL.question, answer: CPL,
          notes: ["I read 'each campaign' as grouped by campaign."], cost_usd: 0, ...third }),
      ],
    });
  }

  it("shows one heading and answer per question, in the order asked", async () => {
    vi.stubGlobal("fetch", routes(base({ "POST /api/ai/questions": () => json(200, multi()) })));
    render(<AskPage />);
    await ask("three questions");
    const panel = await screen.findByRole("complementary", { name: "Answer panel" });
    const headings = await within(panel).findAllByRole("heading", { level: 4 });
    expect(headings.map((h) => h.textContent)).toEqual([
      "Which channel had the highest booking rate?",
      "Which agent was friendliest?",
      "What was the cost per lead for each campaign?",
    ]);
    expect(within(panel).getAllByRole("table", { name: "Answer" })).toHaveLength(2);
    expect(within(panel).getByText("I can't answer that yet.")).toBeInTheDocument();
    expect(within(panel).getByText("$25.00")).toBeInTheDocument();
    expect(within(panel).getByText("I read 'each campaign' as grouped by campaign.")).toBeInTheDocument();
    expect(within(panel).getByText("The dropdowns change the answer to the first question only.")).toBeInTheDocument();
  });

  it("works a later answer out again for the latest version when the AI read every version", async () => {
    const every = { ...CPL, question: { ...CPL.question, version_mode: "all" } };
    const mock = routes(base({
      "POST /api/ai/questions": () => json(200, multi({ answer: every, structured: every.question })),
      "POST /api/query": () => json(200, CPL),
    }));
    vi.stubGlobal("fetch", mock);
    render(<AskPage />);
    await ask("three questions");
    const panel = await screen.findByRole("complementary", { name: "Answer panel" });
    expect(await within(panel).findByText("Counted the latest version of each call.")).toBeInTheDocument();
    const sent = mock.mock.calls
      .filter(([url]) => new URL(url as string).pathname === "/api/query")
      .map(([, init]) => JSON.parse(String((init as RequestInit).body)));
    expect(sent).toContainEqual(expect.objectContaining({ metric: "cost_per_lead", version_mode: "latest" }));
  });

  it("shows no question headings for a single question", async () => {
    vi.stubGlobal("fetch", routes(base()));
    render(<AskPage />);
    await ask();
    const panel = await screen.findByRole("complementary", { name: "Answer panel" });
    await within(panel).findByRole("table", { name: "Answer" });
    expect(within(panel).queryAllByRole("heading", { level: 4 })).toHaveLength(0);
  });
});
