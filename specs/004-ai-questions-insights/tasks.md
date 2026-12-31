---

description: "Task list for Custom Questions, AI Spend Report and AI Insights"
---

# Tasks: Custom Questions, AI Spend Report and AI Insights

**Input**: Design documents from `/specs/004-ai-questions-insights/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: Included. Constitution Principle III makes test-first development (TDD) mandatory.
Every test task MUST be written and observed failing before its implementation task starts. No
test calls the real model: AI tests use the fake model client in `services/ai/tests/fakes.py`.

**Documentation**: Constitution Principle IV applies to every task. Every Python module, class
and function gets a Google-style docstring. Every TypeScript function and component gets TSDoc.

**Secrets**: Only the AI service reads the Claude key, from `ANTHROPIC_API_KEY` in `.env` or the
environment. No task may print, log, return, export or commit it (FR-326).

**Paid runs**: Only T068 and T069 spend real money. Each runs only with the owner's approval.
The later end-to-end harness `scripts/ai_e2e.py` (with `scripts/generate_synthetic.py` for its
synthetic dataset) is also paid: it runs only with the owner's approval, and every call is
logged and capped like the app's own (convergence T081).

**Organization**: Tasks are grouped by user story so each story can be built and tested on its own.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

- **Code locations**:
  - Services: `services/<name>/src/<name>/`, with tests in `services/<name>/tests/`.
  - UI: `frontend/src/`, with tests in `frontend/tests/`.
- **Scope**: the code for specs 1 to 3 is already in place. Only the new (+) and changed (~)
  files listed in plan.md are touched.
- **Design documents**:
  - Shapes and rules: data-model.md ("Stored data", "Query shapes", "Response shapes",
    "States").
  - Endpoints: contracts/ingestion.md, contracts/analytics.md, contracts/ai.md and
    contracts/gateway.md.
  - Decisions: research.md R1 to R14.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Baseline and shared test helpers.

- [X] T001 Run `make test` and record that every existing suite passes (ingestion, analytics, gateway, ai, frontend) before any spec 4 change. Stop and report if any fail
- [X] T002 [P] Extend the fake model client in services/ai/tests/fakes.py. It queues a parsed result, stop reason and usage per call, and records every `system` and `prompt` it receives so tests can assert what was sent. Backends are faked with respx in each test module, as in spec 3. Done: `parsed_result()` and `QueueModelClient` added
- [X] T003 [P] Create frontend/src/components/AiLabel.tsx (an "AI-written" label; FR-325). Write its test first in frontend/tests/AiLabel.test.tsx

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Data state and call reads in Ingestion, the AI service's new tables and clients, the
shared AI-call runner (cache → key → cap → reserve → call → log → save), and the UI helpers.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T004 [P] Write failing tests in services/ingestion/tests/test_data_state_api.py (contracts/ingestion.md):
  - `GET /data-state` returns data-model.md DataState.upload_id and DataState.uploaded_at. Both are null before any upload, and they change after every finished Merge or Replace, including one with 0 new rows.
  - `GET /call-versions?call_id=X` returns only that call's versions, oldest first, or `[]`.
  - `GET /conversations/{call_id}` returns one conversation, or 404 "No conversation data for this call.". Cover an ID with a space and one with a slash.
- [X] T005 Add `DataState` (data-model.md DataState.upload_id, DataState.uploaded_at) to services/ingestion/src/ingestion/models.py, `data_state()`, `list_call_versions(call_id)` and `get_conversation(call_id)` to services/ingestion/src/ingestion/store.py, and the three routes to services/ingestion/src/ingestion/api.py; make T004 pass
- [X] T006 [P] Write failing store tests in services/ai/tests/test_store_saved.py. Cover saving, reading and replacing on the same key, and that cost_log rows are never deleted:
  - `saved_readings`: data-model.md SavedReading.question_key (lower-cased, whitespace collapsed, trimmed), SavedReading.version_mode, SavedReading.data_state (null upload → 0) and SavedReading.result.
  - `takeaways`: SavedTakeaways.page, SavedTakeaways.version_mode, SavedTakeaways.data_state and SavedTakeaways.result.
  - `call_summaries`: SavedSummary.call_id, SavedSummary.updated_at, SavedSummary.went_well and SavedSummary.could_be_better (stored as JSON lists).
- [X] T007 Add the three tables and their get and save methods to services/ai/src/ai/store.py (data-model.md SavedReading.question_key, SavedReading.version_mode, SavedReading.data_state, SavedReading.result; SavedTakeaways.page, SavedTakeaways.version_mode, SavedTakeaways.data_state, SavedTakeaways.result; SavedSummary.call_id, SavedSummary.updated_at, SavedSummary.summary, SavedSummary.went_well, SavedSummary.could_be_better); make T006 pass
- [X] T008 [P] Write failing client tests in services/ai/tests/test_clients_spec4.py. Each method uses the existing timeout (later: the page-figure reads for takeaways use 30 s; see T082) and raises `ServiceUnavailable` naming "Analytics" or "Ingestion":
  - Analytics: `query_options()`, `query(structured)`, `metrics_summary(version_mode)` and `metrics_spend(version_mode)`.
  - Ingestion: `data_state()`, `call_versions(call_id)`, `conversation(call_id)` (None on 404) and `agents()`.
- [X] T009 Add those methods to services/ai/src/ai/clients.py; make T008 pass
- [X] T010 [P] Write failing tests for the shared AI-call runner in services/ai/tests/test_feature_call.py (data-model.md "States"; research R12, R13):
  - A cache hit returns the saved result with `cached: true` and `cost_usd: 0`, with no reservation and no model call.
  - With no key, a miss raises 409 with the feature's "off" message.
  - When the cap would be passed (logged + `AI_SPEND_OFFSET_USD` + open reservations), it raises 409 "AI spend has reached the $250 cap. Nothing else will be sent.".
  - `ClaudeUnavailable` gives 502 naming "Claude", releases the reservation and saves nothing.
  - Every usage part is logged with the given data-model.md CostLogEntry.purpose (`question`, `insights` or `call_summary`).
- [X] T011 Create services/ai/src/ai/feature_call.py. It wraps `Budget.reserve`, `ModelClient.parse` and `Budget.record_usage` with a cache lookup and save callback, and the off and cap messages per feature. Add the purpose constants and labels (research R12) to services/ai/src/ai/models.py. Update the `CostLogEntry.purpose` description to list all five purposes. Make T010 pass
- [X] T012 [P] Add `apiPost(path, body)` to frontend/src/api/client.ts. It throws `ApiError` like `apiGet`. Add `formatByKind(value, kind)` (percent at 1 decimal, money to the cent, count, seconds as m:ss, ratio at 2 decimals) to frontend/src/format.ts. Write the tests first in frontend/tests/client.test.ts and frontend/tests/format.test.ts
- [X] T013 [P] Make the gateway's `forward` keep the backend's `Content-Disposition` header in services/gateway/src/gateway/routes.py. Write a failing test first in services/gateway/tests/test_forward_headers.py

- [X] T014 Add `cap_reached` to `AiStatus` (data-model.md AiStatus.cap_reached: true when logged spend + `AI_SPEND_OFFSET_USD` ≥ the cap) in services/ai/src/ai/models.py and services/ai/src/ai/api.py. Write the failing test first in services/ai/tests/test_status_cap.py. The test checks that the flag is false when only the $15 judge limit is hit, and true at the cap (research R13; analysis I1)

**Checkpoint**: Ingestion exposes the data state and single-call reads. The AI service can run a
cached, guarded, logged feature call. The UI can POST and format by kind.

---

## Phase 3: User Story 1 - Ask my own question about the calls (Priority: P1) 🎯 MVP

**Goal**: The "Ask a question" page. The AI reads the question into a structured question,
Analytics computes the answer, and the reading-panel dropdowns work with no key.

**Independent Test**: With the sample data loaded and no key, the dropdowns answer (quickstart
1–5). With a key, the prepared questions read correctly and their numbers match the other
pages. An unsupported question gets "can't answer that yet" with 3 examples.

### Tests for User Story 1 ⚠️

- [X] T015 [P] [US1] Write failing unit tests for filtering and shaping in services/analytics/tests/unit/test_query_filters.py:
  - Each filter in data-model.md Filters: Filters.date_from and Filters.date_to (inclusive, clipped to the data), Filters.campaigns (including `none`), Filters.channels, Filters.locations, Filters.agent_types, Filters.outcomes (including `unknown`) and Filters.answered. Lists OR within a field; fields AND together.
  - Version mode (StructuredQuestion.version_mode) and every StructuredQuestion.group_by value with its row labels. Day and week rows sort by date; StructuredQuestion.sort orders the other groupings.
  - StructuredQuestion.limit: 1–50, otherwise 422.
  - An unknown metric, grouping or filter key gives 422 naming the field.
  - No matching calls gives `has_rows: false` with the QueryAnswer.empty_message naming the data range.
- [X] T016 [P] [US1] Write failing unit tests for every metric in data-model.md's MetricKey table in services/analytics/tests/unit/test_query_metrics.py (research R3, R4):
  - Value, numerator, denominator and `denominator_label`.
  - Non-lead share is out of answered calls when grouped by agent or agent type, and out of calls otherwise.
  - The confidence badge appears on rates only.
  - Spend uses daily budget × days in the period. Day and week rows use paid budgets × days.
  - Spend-based metrics grouped by agent, agent type or outcome show `value: null` and the notes "Spend isn't tracked by agent", "… by agent type" and "… by outcome".
  - With an outcome, agent-type or answered filter, the "Spend counts whole campaigns…" note appears.
  - The QueryAnswer.reading sentence names the metric, grouping, dates, version mode and denominator.
- [X] T017 [P] [US1] Write services/analytics/tests/query_reference.py, with no analytics imports. Then write a failing check in services/analytics/tests/unit/test_sample_data_query.py on the sample data (SC-301, FR-303). It covers about 15 representative questions, compared against the reference and against the matching figures from `compute_summary`, `compute_spend_view` and `compute_agents_view`: answer rate overall, booking rate by agent type, cost per lead by campaign, non-lead share by channel, Good share by agent, revenue by week, and others
- [X] T018 [P] [US1] Write failing contract tests in services/analytics/tests/contract/test_query_endpoints.py (contracts/analytics.md):
  - `GET /query/options` returns every data-model.md QueryOptions field, including 3 examples. With no data it returns empty lists and `data_range` null.
  - `POST /query` returns the QueryAnswer shape, 422 with a `Problem`, and 502 when Ingestion is down.
- [X] T019 [P] [US1] Write failing tests for closest-name matching in services/ai/tests/test_names.py (research R8):
  - Matching ignores case and spaces. Channels match on display name or key, campaigns on name or ID, agents on name or ID.
  - It returns up to 3 suggestions at cutoff 0.6, and none when nothing is close.
- [X] T020 [P] [US1] Write failing tests for question reading in services/ai/tests/test_questions.py, using the fake client (research R6; data-model.md QuestionResult):
  - **Version mode**: QuestionRequest.version_mode is the reading's default; a question naming "every version" overrides it.
  - **Write-style question**: "delete the Social Ads campaign" gives `unsupported` (analysis C2).
  - **Answered**: names resolve to keys, `POST /query` is called with the resolved StructuredQuestion, and QuestionResult.notes pass through.
  - **Unsupported**: returns QuestionResult.message and 3 QuestionResult.examples, with no query call.
  - **Unknown names**: returns QuestionResult.unknown_names with suggestions, with no query call.
  - **Unreadable**: a wrong shape, `max_tokens` or a refusal returns QuestionResult.status `unreadable`. The cost is logged and nothing is saved.
  - **Saved reading**: the same text (different case or spacing) with the same version mode on the same data state gives no model call, `cached: true`, `cost_usd: 0`, and the answer recomputed. A new data state or the other version mode calls the model again.
  - **Length**: QuestionRequest.question that is empty or over 500 characters gives 422 "Questions can be up to 500 characters." with no call.
  - **Prompt**: it holds the allowed list, the known names and the data range. It holds no caller hash and no key.
  - **Logging and guards**: cost is logged with purpose `question`; no key gives 409 "AI questions are off…"; reaching the cap gives 409.
- [X] T021 [P] [US1] Write a failing contract test for `POST /ai/questions` in services/ai/tests/test_api_questions.py (contracts/ai.md, including the error mapping table)
- [X] T022 [P] [US1] Write failing gateway tests for `GET /api/query/options` (10 s), `POST /api/query` (10 s) and `POST /api/ai/questions` (60 s) in services/gateway/tests/test_query_routes.py. Each passes the status and body through, and returns 502 naming the service when it is down
- [X] T023 [P] [US1] Write failing Vitest tests in frontend/tests/AskPage.test.tsx:
  - **Question box**: 1–500 characters with a counter, and submit is disabled when empty.
  - **Answer**: the reading sentence and notes; the answer table with value, "N of M <denominator>" and a confidence badge; a bar chart only when grouped.
  - **Other results**: unsupported (message plus examples, no numbers); unknown names (names plus suggestions); unreadable message; empty-match message.
  - **Dropdowns**: changing one calls `/api/query` and never `/api/ai/questions`.
  - **Version mode**: the page's version toggle is sent with the question.
  - **No key** (`ai_enabled` false): the box shows "AI questions are off. Add a Claude key to turn them on." and the dropdowns still answer.
  - **Cap and errors**: the cap message from `cap_reached` (never `limit_reached`); AI-service-down "can't reach" with "Try again"; loading states; the AI-written label on the reading.

### Implementation for User Story 1

- [X] T024 [US1] Create services/analytics/src/analytics/query_models.py with StructuredQuestion, Filters, MetricKey, GroupKey, QueryAnswer, AnswerRow and QueryOptions (data-model.md "Query shapes": StructuredQuestion.metric, StructuredQuestion.group_by, StructuredQuestion.version_mode, StructuredQuestion.sort, StructuredQuestion.limit, StructuredQuestion.notes; Filters.date_from, Filters.date_to, Filters.campaigns, Filters.channels, Filters.locations, Filters.agent_types, Filters.outcomes, Filters.answered; QueryAnswer.reading, QueryAnswer.empty_message; QueryOptions.examples)
- [X] T025 [US1] Implement services/analytics/src/analytics/query.py: the allowed-list metric table, filters, grouping, metric engine, spend rules, notes, reading sentence, sort and top N. Reuse `latest_versions`, `campaign_label`, `campaign_spend`, `compute_period`, `rule_band` and `confidence`. Make T015, T016 and T017 pass
- [X] T026 [US1] Add `GET /query/options` and `POST /query` to services/analytics/src/analytics/api.py; make T018 pass
- [X] T027 [P] [US1] Create services/ai/src/ai/names.py; make T019 pass
- [X] T028 [US1] Create services/ai/src/ai/questions.py. It holds the system prompt, the `ModelReading` output model (structured or unsupported), name resolution through names.py, the saved-reading cache keyed by data state, and the call through feature_call.py with `max_tokens` 1,000. Add `POST /ai/questions` and the QuestionRequest and QuestionResult models (data-model.md QuestionRequest.question, QuestionRequest.version_mode; QuestionResult.status, QuestionResult.notes, QuestionResult.unknown_names, QuestionResult.examples) in services/ai/src/ai/api.py and services/ai/src/ai/models.py. Make T020 and T021 pass
- [X] T029 [US1] Add the three routes to services/gateway/src/gateway/routes.py with an `AI_FEATURE_TIMEOUT_SECONDS = 60.0` constant; make T022 pass
- [X] T030 [US1] Add `/api/query/options`, `/api/query` and `/api/ai/questions` to ROUTE_MAP in scripts/export_openapi.py; run `make openapi` and `make typegen`
- [X] T031 [US1] Create frontend/src/pages/AskPage.tsx: question box, reading panel filled from `/api/query/options`, answer table, and Recharts bar chart. Add "Ask a question" to the nav after Dashboard in frontend/src/App.tsx. Make T023 pass

**Checkpoint**: Ask works with dropdowns and no key; with a key it reads questions and its
numbers match the other pages.

---

## Phase 4: User Story 2 - See what the AI has cost (Priority: P2)

**Goal**: The "AI spend" page, plus the "Download report" button and `make ai-spend`. All three
give the same figures to the cent.

**Independent Test**: With the existing cost log, the page's totals and breakdowns equal the cost
log to the cent. The export and the button give the same markdown (quickstart 13–15).

### Tests for User Story 2 ⚠️

- [X] T032 [P] [US2] Write failing unit tests in services/ai/tests/test_spend_report.py (research R11):
  - Totals: data-model.md SpendReport.logged_usd (summed at full precision, rounded once), SpendReport.outside_usd from the offset, SpendReport.total_usd, SpendReport.cap_usd, and SpendReport.left_usd (floored at 0).
  - Breakdowns: SpendReport.by_purpose always lists all five purposes with plain labels, in fixed order, with zeros where unused (FR-311). SpendReport.by_model is cost descending. Both use BreakdownRow fields. SpendReport.recent holds the 20 newest.
  - An empty log gives $0.00 and $250.00 left.
  - The markdown renders in the data-model.md order with every figure to the cent and matches the JSON. Neither the markdown nor the JSON contains the key.
- [X] T033 [P] [US2] Write failing contract tests in services/ai/tests/test_api_spend.py:
  - `GET /ai/spend` and `GET /ai/spend/report.md` work with no key.
  - The markdown route returns `text/markdown` with `Content-Disposition: attachment; filename="ai-spend.md"`.
- [X] T034 [P] [US2] Write failing gateway tests for `GET /api/ai/spend` and `GET /api/ai/spend/report.md` (10 s; `Content-Type` and `Content-Disposition` kept; 502 "AI") in services/gateway/tests/test_ai_spend_routes.py
- [X] T035 [P] [US2] Write a failing test in services/ai/tests/test_export_script.py. It imports scripts/export_ai_spend.py by file path and runs it against a local stub server:
  - It writes the markdown to a given output path.
  - It exits non-zero with a plain message when the AI service can't be reached.
- [X] T036 [P] [US2] Write failing Vitest tests in frontend/tests/AiSpendPage.test.tsx:
  - The totals block (total, "Spend outside the app" line, cap, amount left), the purpose and model tables, and the 20 recent calls.
  - "Download report" fetches `/api/ai/spend/report.md` and saves it.
  - Empty log; AI-service-down message with "Try again"; loading state.
  - The page works with `ai_enabled` false.

### Implementation for User Story 2

- [X] T037 [US2] Create services/ai/src/ai/spend_report.py (build and markdown render) and add the SpendReport and BreakdownRow models (data-model.md SpendReport.logged_usd, SpendReport.outside_usd, SpendReport.total_usd, SpendReport.cap_usd, SpendReport.left_usd, SpendReport.by_purpose, SpendReport.by_model, SpendReport.recent) plus the two routes to services/ai/src/ai/models.py and services/ai/src/ai/api.py; make T032 and T033 pass
- [X] T038 [US2] Add the two routes to services/gateway/src/gateway/routes.py; make T034 pass
- [X] T039 [US2] Write scripts/export_ai_spend.py (stdlib only; `AI_URL` default `http://localhost:8003`; `--out` default `docs/ai-spend.md`). Add an `ai-spend` target to Makefile. Make T035 pass
- [X] T040 [US2] Add the two routes to ROUTE_MAP in scripts/export_openapi.py; run `make openapi` and `make typegen`
- [X] T041 [US2] Create frontend/src/pages/AiSpendPage.tsx and add "AI spend" as the last nav item in frontend/src/App.tsx; make T036 pass (later: "Upload data" moved to the right, after "AI spend"; see T080)

**Checkpoint**: AI spend is visible and exportable with or without a key.

---

## Phase 5: User Story 3 - Get plain-English takeaways (Priority: P3)

**Goal**: "Get AI takeaways" on Dashboard and Spend. It writes 3 to 5 takeaways from figures the
AI service fetches itself, checks every cited figure at the page's rounding, and saves the result
per page, version mode and data state.

**Independent Test**: With a fake client, every takeaway that is kept cites only page figures at
an allowed rounding, and a repeat costs $0.00. With a key, quickstart 16–18.

### Tests for User Story 3 ⚠️

- [X] T042 [P] [US3] Write failing tests for figure flattening in services/ai/tests/test_takeaway_figures.py:
  - The summary and spend views each become a list of `{id, label, kind, value}`, with stable IDs and the correct kinds.
  - Null figures are left out.
  - No call-level field appears.
- [X] T043 [P] [US3] Write failing tests for the citation check in services/ai/tests/test_takeaway_check.py (FR-316; research R9 table):
  - Accepted forms: percent at 1 decimal or whole; money to the cent or whole dollar, with or without commas; counts exact; seconds as m:ss or whole seconds; ratio at 2 or 1 decimals.
  - An unknown `figure_id` drops the takeaway. A number in the statement that is not among its cited figures' forms also drops it (FR-316, analysis I3).
  - Fewer than 3 kept gives TakeawaysResult.status `unchecked` with no takeaways and the TakeawaysResult.message. TakeawaysResult.dropped counts the removed ones.
- [X] T044 [P] [US3] Write failing run tests in services/ai/tests/test_takeaways.py, using the fake client:
  - TakeawaysRequest.page is `dashboard` or `spend` (anything else gives 422), and it fetches the matching view with TakeawaysRequest.version_mode.
  - The prompt holds only the flattened figures.
  - Saving: only `ok` results are saved per page, version mode and data state, and a repeat gives `cached: true` and `cost_usd: 0`. An `unchecked` result is not saved, so the next press calls the model again (FR-317, analysis A1). A new data state or the other version mode calls the model again.
  - Errors: purpose `insights`; 409 "AI takeaways are off…" with no key; 409 at the cap; 502 when Analytics is down.
- [X] T045 [P] [US3] Write a failing contract test for `POST /ai/takeaways` in services/ai/tests/test_api_takeaways.py
- [X] T046 [P] [US3] Write a failing gateway test for `POST /api/ai/takeaways` (60 s) in services/gateway/tests/test_takeaways_route.py
- [X] T047 [P] [US3] Write failing Vitest tests in frontend/tests/AiTakeaways.test.tsx, plus a smoke test in each of DashboardPage.test.tsx and SpendPage.test.tsx:
  - The button press shows 3 to 5 takeaways, each with its next step and figures, under the AI-written label.
  - The unchecked message; a cached repeat; the request sends the page's version mode.
  - The no-key text "AI takeaways are off. Add a Claude key to turn them on."; the cap message from `cap_reached`; "can't reach" with "Try again"; a retry after "could not be checked".

### Implementation for User Story 3

- [X] T048 [US3] Create services/ai/src/ai/takeaways.py (flattening, prompt, output model, citation check, cache and the call through feature_call.py with `max_tokens` 1,500). Add `POST /ai/takeaways` and its models (data-model.md TakeawaysRequest.page, TakeawaysRequest.version_mode; TakeawaysResult.status, TakeawaysResult.takeaways, TakeawaysResult.dropped, TakeawaysResult.message) to services/ai/src/ai/api.py and services/ai/src/ai/models.py. Make T042 to T045 pass
- [X] T049 [US3] Add `POST /api/ai/takeaways` to services/gateway/src/gateway/routes.py; make T046 pass
- [X] T050 [US3] Add it to ROUTE_MAP in scripts/export_openapi.py; run `make openapi` and `make typegen`
- [X] T051 [US3] Create frontend/src/components/AiTakeaways.tsx and add it to frontend/src/pages/DashboardPage.tsx and frontend/src/pages/SpendPage.tsx; make T047 pass

**Checkpoint**: Takeaways work on both pages; every figure shown is checked against the page.

---

## Phase 6: User Story 4 - Summarise one call (Priority: P4)

**Goal**: "Summarise this call" in Call history. It returns a summary, what went well and what
could be better. Only the allowed fields are sent, and the result is saved per call version.

**Independent Test**: With a fake client, the prompt holds only the allowed fields and a repeat
costs $0.00. A call with no conversation shows no button. With a key, quickstart 19–21.

### Tests for User Story 4 ⚠️

- [X] T052 [P] [US4] Write a failing test in services/analytics/tests/unit/test_history_conversation.py that `CallHistory.has_conversation` is true when a conversation exists for the call and false otherwise
- [X] T053 [P] [US4] Write failing tests in services/ai/tests/test_summaries.py, using the fake client (research R10):
  - **Input**: the latest version is picked by `updated_at`. The prompt holds only the transcript, steps, objection flag, outcome, duration and agent type. The caller hash and the tracking number from the fixture never appear in the prompt or the response.
  - **Output**: CallSummary.went_well and CallSummary.could_be_better are lists of 1 to 3 items.
  - **Saving**: summaries are saved per data-model.md SavedSummary.call_id + SavedSummary.updated_at. A repeat gives `cached: true` and `cost_usd: 0`; a newer version calls the model again.
  - **Errors**: 404 "No conversation data for this call." and 404 "No call with this ID."; an unusable answer gives 502 "The AI couldn't summarise this call. Try again." with the cost logged.
  - **Logging and guards**: purpose `call_summary`; 409 "AI summaries are off…" with no key; 409 at the cap.
- [X] T054 [P] [US4] Write a failing contract test for `POST /ai/call-summaries` in services/ai/tests/test_api_summaries.py
- [X] T055 [P] [US4] Write a failing gateway test for `POST /api/ai/call-summaries` (60 s) in services/gateway/tests/test_summaries_route.py
- [X] T056 [P] [US4] Write failing Vitest tests in frontend/tests/CallHistoryPage.test.tsx:
  - The button shows only when `has_conversation` is true; otherwise the page shows "No conversation data for this call.".
  - The summary, "What went well" and "What could be better" appear under the AI-written label.
  - The cached repeat; the no-key text "AI summaries are off. Add a Claude key to turn them on."; the cap message from `cap_reached`; "can't reach" with "Try again".

### Implementation for User Story 4

- [X] T057 [US4] Add `has_conversation` to `CallHistory` in services/analytics/src/analytics/models.py and set it in services/analytics/src/analytics/history.py and api.py, reading the conversation through services/analytics/src/analytics/ingestion_client.py (add `get_conversation(call_id)`); make T052 pass
- [X] T058 [US4] Create services/ai/src/ai/summaries.py (input building, prompt, output model, cache and the call through feature_call.py with `max_tokens` 800). Add `POST /ai/call-summaries` and its models (data-model.md CallSummary.summary, CallSummary.went_well, CallSummary.could_be_better) to services/ai/src/ai/api.py and services/ai/src/ai/models.py. Make T053 and T054 pass
- [X] T059 [US4] Add `POST /api/ai/call-summaries` to services/gateway/src/gateway/routes.py; make T055 pass
- [X] T060 [US4] Add it to ROUTE_MAP in scripts/export_openapi.py; run `make openapi` and `make typegen`
- [X] T061 [US4] Add the summary button and panel to frontend/src/pages/CallHistoryPage.tsx; make T056 pass

**Checkpoint**: All four stories work; every AI feature is logged, guarded and saved.

---

## Phase 7: Polish & Cross-Cutting Concerns

- [X] T062 [P] Add performance tests:
  - In services/analytics/tests/unit/test_query_performance.py: `POST /query` computes in under 0.5 s on the sample data for each grouping (SC-302, which allows 2 s end to end).
  - In services/ai/tests/test_spend_report_performance.py: the spend report builds in under 0.5 s with 1,000 log rows (SC-303).
- [X] T063 [P] Update services/analytics/README.md, services/ingestion/README.md, services/ai/README.md, services/gateway/README.md and frontend/README.md (new endpoints, pages, caches, purposes, `make ai-spend`)
- [X] T064 [P] Update README.md: the Ask a question and AI spend pages, the takeaway and summary buttons, AI being optional, and `make ai-spend`. Add a `[0.4.0]` spec 4 release to CHANGELOG.md, grouped by Spec Kit step like the earlier releases
- [X] T065 Audit docstrings and TSDoc on all new and changed files; review every new label, note, reading sentence and message for plain language
- [X] T066 Run `make openapi` and `make typegen` and confirm no diff
- [X] T067 Check that no secret is in the diff, the tracked files or `docs/ai-spend.md` (`git grep` for the key prefix), and that `.env` is still ignored
- [X] T068 **Paid, owner approval**: write the 20-question reading set with each question's expected structured question in services/ai/tests/question_set.json, and scripts/check_question_set.py (stdlib; posts each question to the running AI service and compares the reading with the expected one). Run it once and record the result and cost in quickstart.md (SC-301: at least 18 of 20)
- [X] T069 **Paid, owner approval**: run every scenario in specs/004-ai-questions-insights/quickstart.md and record the results there with the total spec 4 AI spend (SC-307 under $10). Scenario 26 needs a person: leave it open and note it. Then run `make ai-spend` and commit `docs/ai-spend.md`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: no dependencies.
- **Foundational (Phase 2)**: after Setup; blocks all stories.
- **US1 (Phase 3)**: after Foundational. This is the MVP.
- **US2 (Phase 4)**: after Foundational. It needs no AI call, so it can be built first or in
  parallel with US1. It shares only the App.tsx nav edit.
- **US3 (Phase 5)**: after Foundational; independent of US1 and US2.
- **US4 (Phase 6)**: after Foundational; independent of the other stories.
- **Polish (Phase 7)**: after the stories it touches. T068 needs US1; T069 needs all stories.

### Within Each User Story

1. Write the tests first and see them fail.
2. Then build in this order: models, then logic, then the service endpoint, the gateway route,
   OpenAPI and types, and finally the UI.
3. Regenerate the OpenAPI and types before any UI work that uses new fields.

### Parallel Opportunities

- **Setup**: T002 and T003.
- **Foundational**: T004, T006, T008, T010, T012 and T013 in parallel; T014 after T011.
- **Each story**: all its test tasks marked [P] in parallel. US1's T027 (names) runs alongside
  the Analytics work.
- **Across stories**: US2, US3 and US4 can be built in parallel after Foundational. They touch
  different AI modules. Shared files (`api.py`, `models.py`, `routes.py`, `ROUTE_MAP`) are edited
  one story at a time.

---

## Parallel Example: User Story 1

```text
T015–T023 tests at once; then Analytics (T024 → T025 → T026) and AI (T027, then T028) in
parallel; then T029 gateway → T030 OpenAPI/types → T031 UI.
```

## Parallel Example: User Story 3

```text
T042–T047 tests at once; then T048 → T049 → T050 → T051.
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Setup and Foundational.
2. US1: Ask a question, using the dropdowns with no key and the AI reading with a key.
3. Stop and validate on the sample data (quickstart 1–12).

### Incremental Delivery

1. US1 Ask → US2 AI spend → US3 takeaways → US4 call summaries → Polish.
2. Commit each finished phase to master.

---

## Notes

- [P] tasks touch different files with no dependency on unfinished tasks.
- Only T068 and T069 spend money; tests never call the real model.
- The model never produces numbers. Every figure shown comes from Analytics (FR-303), or is
  checked against figures from Analytics (FR-316).

## Phase 8: Convergence

- [X] T070 Load /api/query/options separately from /api/ai/status in frontend/src/pages/AskPage.tsx so the reading panel's dropdowns still answer when the AI service is down (only the question box shows "can't reach" with "Try again"); add a Vitest case where /api/ai/status returns 502, per edge case: AI service down, FR-305 (contradicts)
- [X] T071 When ai_enabled is false, replace the AI takeaways button with "AI takeaways are off. Add a Claude key to turn them on." in frontend/src/components/AiTakeaways.tsx (today the button shows and the message appears only inside the opened panel), or amend US3/AC4 and FR-324 to describe the open-panel behaviour, per US3/AC4, FR-324 (contradicts)
- [X] T072 Let AiTakeaways and CallSummaryPanel fetch and show saved takeaways and summaries when cap_reached is true, blocking only a new paid request; add tests, per edge case: $250 cap reached (missing)
- [X] T073 When an AI answer arrives in frontend/src/pages/AskPage.tsx, set the version toggle to the reading's version_mode and keep its limit in the panel state, so later dropdown changes keep both; add a test, per edge case: version mode, US1/AC2, FR-305 (partial)
- [X] T074 Show a "can't reach" message with "Try again" in frontend/src/components/CallSummaryPanel.tsx when /api/ai/status fails (today the button is silently disabled); add a test, per edge case: AI service down (US4) (partial)
- [X] T075 Record AI takeaways on the Agents, Paths and Scoring pages (including the Paths agent_type filter, its cache key and the "points" figure kind) in spec.md (US3, FR-314), plan.md, data-model.md (SavedTakeaways.page) and contracts/ai.md, or remove them, per US3, FR-314, data-model SavedTakeaways.page, T044 (unrequested)
- [X] T076 Record the "AI takeaways" header button, right-hand side panel and write-on-open behaviour (no inner "Get AI takeaways" button) in spec.md (FR-314, US3/AC1) and plan.md, or restore the "Get AI takeaways" button, per FR-314, US3/AC1, plan file list (unrequested)
- [X] T077 Record the Ask page's "Try:" sample-question buttons and the "Browse questions" list (42 questions in 7 topics, each pick asks at once) in spec.md and plan.md, and consider serving the list from Analytics /query/options so the UI only renders it, or remove them, per FR-306, data-model QueryOptions.examples, Constitution II (unrequested)
- [X] T078 Add an "Answered" dropdown (any / yes / no) to the reading panel's filters in frontend/src/pages/AskPage.tsx; add a test, per FR-305, FR-302 filters (partial)
- [X] T079 Record the conversation fingerprint in the saved-summary key (and the start-up drop of the old call_summaries table) in FR-320 and data-model.md SavedSummary, or remove it, per FR-320, data-model SavedSummary key (unrequested)
- [X] T080 Update plan.md and T041 to the current nav order ("Upload data" after "AI spend", on the right), or move "AI spend" back to last, per plan: nav order, T041 (contradicts)
- [X] T081 Record the paid AI end-to-end harness (scripts/ai_e2e.py) and synthetic dataset (scripts/generate_synthetic.py) in plan.md and tasks.md with a paid-run approval note, or remove them, per tasks.md: Paid runs (unrequested)
- [X] T082 Record the 30 s page-figure timeout (services/ai/src/ai/clients.py) in plan.md, T008 and contracts/ai.md, or go back to the existing timeout, per T008 (contradicts)
- [X] T083 Return a purpose label on each recent-call entry from the AI service and drop the UI's own PURPOSE_LABELS in frontend/src/pages/AiSpendPage.tsx, per Constitution II (unrequested)
- [X] T084 Set the model per purpose (DEFAULT_MODELS, AI_MODEL, AI_MODEL_<PURPOSE>) in services/ai/src/ai/config.py; each request names its model and skips refusal fallbacks on Haiku in services/ai/src/ai/model_client.py; judge, rewrite and call_model use Settings.model_for; GET /ai/status lists models; tests in services/ai/tests/test_model_routing.py, per FR-327 and constitution V
- [X] T085 Log prompt version, latency and stop reason on every cost-log row (columns added in place to an older ai.db) in services/ai/src/ai/store.py, budget.py and feature_call.py; PROMPT_VERSION in each feature module; "Answer quality by purpose" in the spend report (services/ai/src/ai/spend_report.py), per FR-321 and constitution IX
- [X] T086 Add the golden eval set (services/ai/evals/golden.json), the runner and POST /ai/evals (services/ai/src/ai/evals.py, api.py) and scripts/run_evals.py (--yes-spend, writes docs/evals.md); tests in services/ai/tests/test_evals.py and test_run_evals_script.py; run once on Haiku and Sonnet with owner approval ($0.23), per FR-328 and constitution IX
- [X] T087 Answer up to 3 questions in one message (FR-302a): ModelReadings and QuestionResult.question/parts in services/ai/src/ai/models.py and questions.py (PROMPT_VERSION question-v2; saved readings tied to the prompt version); a heading and answer per question in frontend/src/pages/AskPage.tsx; eval grading of a list of readings and a three-question golden case; tests in services/ai/tests/test_questions_multi.py and frontend/tests/AskPage.test.tsx
- [X] T088 Remove the app's $250 cap and $15 judge limit (owner decision 2026-12-30): Budget keeps reservations and logging only (services/ai/src/ai/budget.py, config.py, feature_call.py, judge.py, rewrite.py); AiStatus, JudgeRunResult, JudgeSummary and SpendReport lose the cap and limit fields; cap messages removed from frontend/src (Ask, AI takeaways, call summary, AI spend, Call quality); docs, diagram and screenshot updated; constitution v1.2.0
