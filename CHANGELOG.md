# Changelog

All notable changes to this project are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

The project is built with [GitHub Spec Kit](https://github.github.com/spec-kit/quickstart.html).
The constitution is written once. After that, each feature spec goes through the same steps:
**Specify → Clarify → Plan → Tasks → Analyze → Implement**. Each release below is one spec, and
its entries are grouped by those steps. Implementation entries are grouped by user story, in
the order they were built. Specs live under [`specs/`](specs/). Version numbers count specs;
they are not git tags.

## [Unreleased]

### Added

- Deployment with Docker Compose on one server (`compose.yaml`, `deploy/`, `docs/deploy.md`):
  an image per Python service, a Caddy front proxy that serves the built UI, proxies `/api`,
  gets HTTPS certificates by itself and asks for a login (basic auth; refuses to start without
  one). Only the proxy is published; SQLite data lives in named volumes; `.env` stays out of
  every image.

- Ask a question answers up to 3 questions in one message (FR-302a). One AI call reads them all;
  the answer panel shows each question as a heading with its own answer, and a note covers any
  past the 3rd. Question prompt `question-v2`: readings saved under the older prompt are read
  again once. The golden eval set gains a three-question case.

- AI model per purpose (constitution v1.1.0): call summaries, question readings and transcript
  rewrites default to Claude Haiku 5.5; the judge and takeaways stay on Sonnet 5.6. Set
  `AI_MODEL` for one model everywhere or `AI_MODEL_<PURPOSE>` for one purpose. `GET /ai/status`
  lists the model per purpose. Saved answers are kept.
- Every cost-log row records the prompt version, how long the call took and how it ended. The
  AI spend report adds "Answer quality by purpose" (unusable answers, average seconds, prompt
  versions).
- Golden eval set (`services/ai/evals/golden.json`), `POST /ai/evals` and
  `scripts/run_evals.py --yes-spend`, which writes `docs/evals.md`. Eval calls are logged as
  "Model evaluation" inside the $250 cap. First run: $0.23; Haiku 25/25, Sonnet 23/25.

- Dashboard: a "Booking rate" tile after "Answer rate", counted out of answered calls (30.5%,
  "1,204 of 3,945 answered calls" on the sample data; 28.2% across all versions), with its
  confidence badge. It matches the booking rate on Agents, Paths and Ask. AI takeaways on the
  Dashboard can cite it ("Booking rate (of answered calls)").

### Changed

- The app no longer stops AI calls at $250 or judge calls at $15 (owner decision). Every call is
  still logged with model, purpose, tokens and cost, and the AI spend page shows the total; the
  Claude key's own limit applies. Removed: the cap and amount-left lines, `cap_reached`,
  `limit_reached`, `project_cap_usd` and `judge_limit_usd` in the AI API, and the cap messages
  on every AI feature. Constitution v1.2.0; spec 3 FR-221, FR-222; spec 4 FR-310, FR-322,
  FR-323, FR-328.

- `.env.example` no longer sets `AI_MODEL`, which put every purpose on Sonnet and overrode the
  per-purpose defaults; it is shown commented out instead.

- The app opens on the Dashboard instead of Upload data.

- Calls count on their location's local date (each location's timezone), not the UTC date: the
  Dashboard chart is now "Calls per day (location time)", and the spend period and Ask date
  filters and day/week groups use the same dates. On the sample data 322 of 5,000 calls move one
  day; the period is Aug 31 – Oct 29, 2026, still 60 days, so spend figures don't change.

- Tab names, written for marketers: "Spend" is now "Campaign spend", "Paths" is "Call steps",
  "Scoring" is "Call quality" and "Call history" is "Find a call". Each page title matches its
  tab; the other tabs keep their names.
- Removed the "Count calls by" switch (Latest / All versions) from every page. Every page counts
  the latest version of each call; Find a call still shows every version. On Ask, a question read
  as "every version" is answered for the latest version with the note "Counted the latest version
  of each call." The services keep their version mode option.
- Layout: the header and every page use the full window width (the 1,140 px limit is gone),
  and charts on Dashboard, Spend and Ask fill the width they are given.
- Dashboard: "Calls by outcome" and "Calls by campaign" sit side by side, with "Calls per day"
  across the full width below; the campaign chart grows so every campaign name shows.
- Ask a question: the answer (reading, notes, table, chart, or what the AI said instead) opens
  in a side panel on the right, the same panel as AI takeaways, while the question box, ready-made
  questions and "What's being answered" dropdowns stay on the page. It opens on Ask, a picked
  question or a dropdown change, updates while open, closes on Escape, and an "Answer" button in
  the header reopens it. AI takeaways and the Ask answer share one panel component.

### Fixed (convergence, specs 1–4)

- Ask a question: the dropdowns keep working when the AI service is down (options and AI
  status load separately; only the question box shows "can't reach" with "Try again"); a
  version mode or top-N limit the AI read now carries over to later dropdown changes; new
  "Answered" filter (Any / Answered / Not answered).
- AI takeaways: with no key the header button is replaced by the "off" text; at the $250 cap
  saved takeaways still load under the cap message.
- Call history: at the cap the saved summary loads by itself; a failed AI status shows "can't
  reach" with "Try again"; the Agent field shows the agent's name (ID when no agents file).
- Agents: answered calls with no agent ID count in "Type unknown" and a "No agent recorded" row.
- Upload: rows ignored as exact repeats no longer list row warnings.

### Changed

- The Ask page's ready-made questions are served by Analytics in `GET /query/options`
  (`quick_questions`, `question_groups`); `frontend/src/askQuestions.ts` is removed.
- AI spend: each recent call carries `purpose_label` from the AI service; the page keeps no
  label list of its own.
- Specs 1–4 record the owner decisions from convergence: the compact version switch, upload
  message exceptions, takeaways on five pages in a side panel, the summary fingerprint, the
  judge error rule, nav order, the 30 s page-figure timeout and the paid e2e harness.

### Added

- README: one screenshot per feature in Quick start (`docs/screenshots/`), taken on the sample
  data with results showing. README wording updated for the takeaways panel on all five pages
  and the Ask page's sample questions.
- Ask a question: one-click sample-question buttons under the question box (the service's
  examples first, then a few more, up to 6) and a "Browse questions" dropdown with 42
  ready-made questions grouped by topic (calls and answering, bookings and leads, revenue,
  spend and return, agents, call quality, trends). Picking either fills the box and asks it
  straight away. Both are off with no key or at the cap, and wait while a question is being
  answered. Every ready-made question was asked against the sample data and all 42 were
  answered with the expected reading ($0.31). The plain "For example:" line is replaced.

### Changed

- AI takeaways: the "AI takeaways" button in the page header now opens the panel and writes
  the takeaways straight away; the "Get AI takeaways" button inside the panel is gone. The
  panel looks the same on every page and in every state: placeholder cards while loading, one
  message box for off, cap, no figures, errors and unchecked answers (with "Try again" where a
  retry helps), and one card per takeaway. Reopening keeps the takeaways at no cost; changing
  the version mode or agent filter while open writes new ones, and an answer for figures the
  page no longer shows is ignored. A failed request is never repeated without "Try again".

### Fixed

- Scoring: the "Scored … Run cost" line now stays on screen after an AI judge run. A refresh
  keeps the current view instead of clearing it, so the judge panel isn't unmounted. A new test
  delays the refresh response, as a real network does; the old test passed only because
  instant mock responses hid the cleared render.
- Ask a question: when the requested dates match no calls, the reading names those dates
  ("Jan 1, 2025 – Jan 31, 2025", "from …" or "until …") instead of "all dates".
- Ask a question: when the AI reads a filter with several values (for example channels Paid
  search and Social), the "What's being answered" dropdown shows "Paid search + Social" and
  keeps both values. Before, it showed only the first value, so the form disagreed with the
  reading and editing it dropped the others. Found by end-to-end AI testing.
- AI service: a request refused because its worst-case cost would pass the $250 cap now says
  spend is "too close to the $250 cap", not that the cap "has reached", which matched neither
  the spend figure nor the status (cap_reached false).
- AI call summaries are saved per call version *and* conversation. Re-uploading conversations
  with a different transcript, step list or objection flag (same call version) used to return
  the old summary, describing a transcript no longer on screen. The old summary cache table is
  dropped once on start-up. The AI judge still keys on call version only (follow-up).
- Analytics runs each page and query computation in a worker thread. On a 12,000-call merged
  dataset, one Paths computation (about 3 s) on the event loop held up every other request, so
  the AI service's 10 s reads timed out (16 of 700 questions, 10 of 14 takeaways) while several
  pages were asked for at once. The AI service also now waits up to 30 s for page figures.
- AI service tests no longer touch the real `services/ai/data/ai.db`. The health test built the
  app with default settings, so a test run opened (and migrated) the live database. It now uses
  a temporary database, and a test fixture fails any test that opens the real file.

### Changed

- AI takeaways open in a panel on the right, from an "AI takeaways" button in the page header,
  instead of a card above the page. The panel keeps its takeaways while closed, closes on
  Escape or ×, and the page moves left on wide screens so nothing is covered.
- UI refresh: a shared stylesheet (type, colours, buttons, fields, tables), a top bar with the
  page tabs (active tab underlined), and teal primary buttons for each page's main action.
- The "Count calls by" choice is now a small Latest / All versions switch at the right of each
  page title. Its caption moved to an info mark (hover) and the switch's screen-reader
  description. The separate "Showing: …" line is gone; the switch shows the active choice.
- Paths: the Agents filter uses the same switch style, next to the version switch.
- The navigation bar puts **Upload data** at the right end, after AI spend. The app still opens
  on the Upload page.

### Added

- AI takeaways on the Agents, Paths and Scoring pages (as well as Dashboard and Spend). Agents
  names each group and agent; Paths sends its agent filter and saves takeaways per filter, with
  path differences shown as signed points; Scoring covers band shares and the AI judge's counts
  but never the judge's transcript-based reasons or call IDs.
- Messy synthetic dataset ([test-data/synthetic/](test-data/synthetic/), built by
  `scripts/generate_synthetic.py`; 4,737 transcripts rewritten once by the AI) and an AI
  end-to-end harness (`scripts/ai_e2e.py`) that drives questions, takeaways, summaries, the
  judge and rewrites at scale and checks every answer.
- Architecture diagram ([docs/architecture.svg](docs/architecture.svg), PNG copy) in the README.
- Technical overview page ([docs/technical-overview.html](docs/technical-overview.html)): architecture
  and rejected alternatives, data model and freshness, messy data, failure modes, testing,
  scaling and AI cost.

## [0.4.0] - 2026-12-29 — Spec 004: AI questions, spend and insights (F10–F12)

Spec: [specs/004-ai-questions-insights](specs/004-ai-questions-insights/spec.md)

### Specify

- Wrote the spec for four user stories, each with acceptance scenarios and requirements
  FR-301 to FR-326:
  - Ask my own question about the calls.
  - See what the AI has cost.
  - Get plain-English takeaways.
  - Summarise one call.
- Core views keep working with no key. Every AI call is logged and stops at the $250 cap.

### Clarify

- One configured model, Sonnet 5.6, writes question readings, takeaways and summaries.
- A takeaway's cited figure must equal the page's value at the page's rounding, and every
  number in its sentence must be one of its cited figures' shown values.
- Questions can ask about Good / OK / Poor / no-conversation shares; paths stay on the Paths
  page.
- The AI spend export is both `make ai-spend` (writes `docs/ai-spend.md`) and a "Download
  report" button with the same document.
- Only checked takeaways are saved, so a failed check can be retried.
- The Ask page's version mode is sent with the question.
- The AI spend breakdown always lists all five purposes, with zeros.

### Plan

- The AI service reads a question into a structured question from an allowed list, then calls
  Analytics `POST /query` itself. The Ask page's dropdowns call `/api/query` directly, with no
  AI.
- The AI service fetches the page figures for takeaways from Analytics itself, so the UI can't
  change what the AI sees.
- Saved answers are keyed on the latest upload ID from a new Ingestion `GET /data-state`.
- Navigation: Upload data · Dashboard · Ask a question · Spend · Agents · Paths · Scoring ·
  Call history · AI spend.
- Wrote the research decisions (R1–R14), data model, contracts for every service and the
  quickstart with 26 validation scenarios.

### Tasks

- Broke the work into 69 tasks (T001–T069) in seven phases, with tests first in each phase.

### Analyze

- `AiStatus` gains `cap_reached`; spec 4 screens use it instead of `limit_reached`, which also
  covers the $15 judge limit.
- Not qualified share follows the grouping: out of answered calls by agent or agent type,
  otherwise out of all calls.
- Spend grouped by agent, agent type or outcome shows a dash with "Spend isn't tracked by …".

### Implement

- **Setup:** fake model client helpers for queued results; the "AI-written" label.
- **Foundational:**
  - Ingestion: `GET /data-state`, `GET /call-versions?call_id=`, `GET /conversations/{call_id}`.
  - AI service: saved readings, takeaways and summaries tables; Analytics and Ingestion client
    methods; one shared runner for every spec 4 AI call (cache, key check, $250 cap,
    reservation, logging); `cap_reached` in `/ai/status`.
  - Gateway passes `Content-Disposition` through; UI `apiPost` and `formatByKind`.
- **US1 Ask a question:**
  - Analytics query engine: 19 metrics, 9 groupings, filters, spend rules, notes and a plain
    reading sentence, built on the existing Dashboard, Spend and Agents calculations.
    `GET /query/options` and `POST /query`.
  - AI service `POST /ai/questions`: reads the question, matches names (with close
    suggestions), and returns answered, unsupported, unknown names or unreadable.
  - Ask a question page with the reading panel, answer table and bar chart.
- **US2 AI spend:** `GET /ai/spend` and `GET /ai/spend/report.md` from one renderer;
  `scripts/export_ai_spend.py` and `make ai-spend`; the AI spend page with "Download report".
- **US3 AI takeaways:** `POST /ai/takeaways` flattens the page's figures, checks every cited
  value and every number in each statement, and saves only checked results. "Get AI takeaways"
  on Dashboard and Spend.
- **US4 Call summaries:** Analytics `CallHistory.has_conversation`; `POST /ai/call-summaries`
  sends only the transcript, steps, objection flag, outcome, duration and agent type, and saves
  per call version. "Summarise this call" in Call history.
- **Polish:**
  - Performance tests: every question grouping computes in under 0.5 s on the sample data; the
    spend report builds in under 0.5 s with 1,000 log rows.
  - All READMEs updated.
  - 20-question reading set (`services/ai/tests/question_set.json`) and
    `scripts/check_question_set.py`. Paid run: 19 of 20 read correctly for $0.15 (SC-301).
  - Paid run of the quickstart scenarios: 25 of 26 pass, with results in quickstart.md.
    Spec 4 AI spend was $0.32 (SC-307: under $10). `docs/ai-spend.md` is exported with
    `make ai-spend`.
  - Fix found in that run: the question prompt now tells the model to copy unknown campaign,
    location and other names as written. Before, it answered "unsupported", so the app showed
    no close-name suggestions.
- **Open:** quickstart scenario 26 (SC-309: a marketer asks and reads an answer unaided within
  2 minutes) needs a person.

## [0.3.0] - 2026-12-29 — Spec 003: Agent analysis and scoring (F6–F9)

Spec: [specs/003-agent-analysis-scoring](specs/003-agent-analysis-scoring/spec.md)

### Specify

- Wrote the spec for four user stories, each with acceptance scenarios and requirements
  FR-201 to FR-229:
  - Compare human and AI agents.
  - See which conversation paths lead to bookings.
  - Score calls with rules and compare them with an AI judge.
  - Know how far to trust each number.

### Clarify

- Handle objection is a required key step only when the caller raised an objection. This added
  a new `objection_raised` column to the conversations file.
- Answered calls without a conversation form their own "No conversation data" group and are
  not banded.
- The AI judge sample is balanced by rule band and includes at least 20 AI-agent calls.
- "Missing outcome" for confidence means an empty outcome only. Missed and voicemail count as
  outcomes.
- The $15 judge limit is a lifetime total and is shown on the Scoring page.
- The one-off transcript rewrite uses Sonnet with the Claude key from `.env`.

### Plan

- Added a fourth service, AI (port 8003). It is the only service that holds the Claude key. It
  runs the judge and the rewrite and keeps the verdict cache and the cost log in its own SQLite
  file.
- Wrote the research decisions, data model, contracts for every service, and the quickstart
  with 16 validation scenarios.
- Model calls use the Anthropic SDK with structured output and server-side refusal
  fallbacks. Every call reserves a worst-case cost before it runs and is logged after.

### Tasks

- Broke the work into 68 tasks (T001–T068) in seven phases: Setup, Foundational, one phase per
  user story, and Polish. Each phase writes its tests first.

### Analyze

- The judge agreement rate is computed in Analytics, so it carries confidence from the same
  shared rule as every other rate.
- Judge results are stored per call version, and the judge always uses the latest version.
- The $250 guard counts app-logged spend plus a configured offset (`AI_SPEND_OFFSET_USD`).
- Added a test that uploading conversations or agents leaves Dashboard and Spend unchanged.

### Implement

- **Setup:**
  - AI service skeleton.
  - `run.sh`, `stop.sh` and `make` updated for port 8003.
  - Sample `agents.csv`: 32 agents, agt_25–agt_28 marked AI.
- **Foundational:**
  - Ingestion accepts `conversations` and `agents` uploads and serves `GET /conversations` and
    `GET /agents`.
  - Shared confidence rule in Analytics. Low: under 30 calls or over 25% with no outcome.
    High: at least 100 calls and under 10% with no outcome. Medium: everything else.
  - Shared scoring rules.
  - Repeatable `scripts/generate_conversations.py`, which writes 3,945 sample conversations.
- **US1 Agents page:**
  - Human vs AI group summaries, then one row per agent with booking, lead and non-lead rates.
  - Good / OK / Poor shares for each agent.
  - Locations for each agent.
  - "Type unknown" group for agents missing from the agents file.
- **US2 Paths page:**
  - Step sequences with at least 30 calls, then "Other paths" and "No conversation data".
  - Booking rate and ± points against the overall rate.
  - Step table showing the booking rate with and without each step.
  - All / human / AI filter.
- **US3 Scoring page and AI judge:**
  - Rule bands for All, Human and AI agents, plus a "Not answered" count and the rules text.
  - "Score a sample with AI" button. It judges a 100-call sample, up to 8 calls at a time,
    caches verdicts, and retries failed calls on the next run.
  - Agreement rate and disagreements table.
  - $15 judge limit and $250 project cap.
  - The page still works with no key or with the AI service down.
- **US4 Confidence badges:**
  - Every rate and share on Dashboard and Spend carries a High / Medium / Low badge with a
    plain reason. Each page shows a one-line explanation of the levels.
  - No values changed.
- **Polish:**
  - `POST /ai/rewrites` and `scripts/rewrite_transcripts.py`. They rewrote 132 sample
    transcripts once with `claude-sonnet-5-6` for $0.8638. Steps and outcomes are unchanged.
  - AI service README; all other READMEs updated.
  - Performance test: each view computes in under 0.5 s.
  - Docstring audit and secret check.
  - Quickstart results recorded. The first AI judge run scored all 100 sample calls in 25 s
    for $0.3343, with 65% agreement with the rules. A repeat run cost $0.00 because results
    are cached.

### Open

- T068: quickstart scenario 16 needs a person to time the marketer questions.

## [0.2.0] - 2026-12-29 — Spec 002: Spend and non-lead view (F4–F5)

Spec: [specs/002-spend-nonlead-view](specs/002-spend-nonlead-view/spec.md)

### Specify

- Wrote the spec for four user stories, each with acceptance scenarios:
  - Spend and cost per result by campaign.
  - Spend that drew non-lead callers.
  - Compare channels and locations.
  - Latest vs all versions on the Spend page.

### Clarify

- Settled the chart type, the above-average non-lead tag, rounding rules and the page
  load-time target.

### Plan

- Spend is estimated as daily budget × days from the first to the last call. Location spend
  splits each campaign's budget by its share of calls at each location.
- Wrote the research decisions, data model, contracts and quickstart.

### Tasks

- Broke the work into 49 tasks (T001–T049), grouped by user story, with tests first.

### Analyze

- Channel and location rows show "No paid campaigns" at $0 spend.
- With no campaigns file loaded, spend is unknown and the page says "Upload a campaigns file
  to see spend."
- The no-campaigns-file edge case now names the single "Unknown campaign" row.

### Implement

- **Setup and foundational:** spend period, row kinds and shared spend calculations;
  `GET /metrics/spend`; Spend page shell and navigation.
- **US1 Campaign spend:** campaign table with cost per call, lead and booking, and return on
  spend. The totals line covers paid campaigns only.
- **US2 Non-leads:**
  - Non-lead share and spend on non-leads.
  - "Above average non-leads" tag.
  - Stacked chart of spend on non-leads by campaign.
- **US3 Channels and locations:** channel and location spend tables.
- **US4 Version toggle:** latest version / all versions switch on the Spend page.
- **Polish:** spend performance test, documentation, quickstart results.

### Open

- T049: quickstart scenarios 13 and 14 (browser timing, and a person answering unaided) need a
  person.

## [0.1.0] - 2026-12-28 — Spec 001: Call data upload, cleaning and core dashboard (F1–F3)

Spec: [specs/001-call-data-dashboard](specs/001-call-data-dashboard/spec.md)

### Specify

- Wrote the spec for four user stories, with a clarification session and a spec quality
  checklist:
  - Upload call data.
  - See core call performance.
  - Choose latest or all call versions.
  - View a call's history.
- Added synthetic sample data: 5,411 call rows (5,000 calls), 12 campaigns and 8 locations.

### Clarify

- Owner decisions on upload edge cases, metric definitions, display names and formats, the
  error shape, timeouts, and the source of the gateway spec.

### Plan

- Three FastAPI services: gateway (8000), ingestion (8001) and analytics (8002), plus a React
  and TypeScript UI (5173).
- Only Ingestion stores data (SQLite). UI types are generated from the gateway's OpenAPI spec.
- Wrote the research decisions, data model, contracts and quickstart.

### Tasks

- Broke the work into 80 tasks (T001–T080), grouped by user story, with tests first, plus a
  readiness checklist.

### Analyze

- Every rate and average shows its denominator (FR-022).
- Latest version is the default mode.
- Each story updates its README, OpenAPI spec and generated types.
- Tasks cite data-model fields explicitly.
- `run.sh` installs dependencies.

### Implement

- **Setup and foundational:**
  - Services managed with uv; `run.sh` and `Makefile` (dev, test, openapi, typegen).
  - Shared `{"message", "details"}` error shape.
  - Gateway forwarding with 10 s reads and 60 s uploads, answering 502 when a service is down.
  - OpenAPI export and merge script.
- **US1 Upload:**
  - File and row checks with spreadsheet line numbers and plain reasons.
  - Warnings for usable but odd rows.
  - Merge or Replace.
  - All-or-nothing per file.
- **US2 Dashboard:**
  - Total calls, answer rate, outcomes, revenue, revenue per call, average booking value,
    average call length, calls per day and calls per campaign.
  - Each figure shows its denominator caption.
- **US3 Versions:** latest version / all versions toggle.
- **US4 Call history:** every version of a call, with changed fields highlighted.
- **Polish:** repeat-merge contract test, READMEs, root README, docstring and plain-language
  audits.

### Tooling

- `stop.sh` / `make stop`: stops this app's processes and frees its ports. Another program on a
  port is named and left running; `--force` stops it too.

### Open

- T080: quickstart scenario 11 needs a person to time the dashboard.

## [0.0.0] - 2026-12-28 — Project foundation

### Constitution

- Initialized the project with the Spec Kit scaffold, `.gitignore`, and a gitignored `.env`.
- Ratified constitution v1.0.0 with eight principles:
  1. Microservice architecture.
  2. Thin frontend.
  3. Test-first development.
  4. Fully documented code.
  5. AI governance and cost control.
  6. Data integrity and messy-data handling.
  7. Marketer-friendly output.
  8. Secrets hygiene.

[0.3.0]: specs/003-agent-analysis-scoring/
[0.2.0]: specs/002-spend-nonlead-view/
[0.1.0]: specs/001-call-data-dashboard/
[0.0.0]: .specify/memory/constitution.md
