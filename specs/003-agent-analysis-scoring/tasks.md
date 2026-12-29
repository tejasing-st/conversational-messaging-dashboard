---

description: "Task list for Agent Analysis and Scoring"
---

# Tasks: Agent Analysis and Scoring

**Input**: Design documents from `/specs/003-agent-analysis-scoring/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: Included. Constitution Principle III makes test-first (TDD) mandatory: every test task
MUST be written and observed failing before its implementation task starts. No test calls the
real model: the AI service is tested with a fake model client.

**Documentation**: Constitution Principle IV applies to every task: Google-style docstrings on
every Python module, class and function; TSDoc on every TypeScript function and component.

**Secrets**: The Claude key is read only by the AI service, from `ANTHROPIC_API_KEY` in `.env`
or the environment (research R10). No task may print, log, return or commit it.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

- Services: `services/<name>/src/<name>/`, tests in `services/<name>/tests/`
- UI: `frontend/src/`, tests in `frontend/tests/`
- Specs 1 and 2 code is in place; only new (+) and changed (~) files from plan.md are touched
- Data rules: data-model.md ("Stored data", "Derived values", "Response shapes", "States");
  endpoints: contracts/ingestion.md, contracts/analytics.md, contracts/ai.md,
  contracts/gateway.md

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Baseline, the new AI service skeleton, run scripts and static sample data.

- [X] T001 Run `make test` and record that all spec 1 and 2 suites pass (ingestion, analytics, gateway, frontend) before any spec 3 change; stop and report if any fail
- [X] T002 Create the AI service skeleton: services/ai/pyproject.toml (fastapi, uvicorn, httpx, pydantic, anthropic; pytest dev), services/ai/src/ai/__init__.py, services/ai/src/ai/main.py (FastAPI app, `/health`), services/ai/tests/conftest.py, and a README stub in services/ai/README.md; `uv sync` succeeds
- [X] T003 Update run.sh to load `.env` into the environment when present (without echoing values) and start the AI service on AI_PORT=8003 with ANALYTICS_URL/INGESTION_URL; give the gateway AI_URL; update stop.sh to free 8003 in run.sh and stop.sh
- [X] T004 [P] Add the ai service to the `test` and `openapi` targets in Makefile, and add `ANTHROPIC_API_KEY=` (empty) plus `AI_MODEL=claude-sonnet-5-6` and `AI_SPEND_OFFSET_USD=0` with comments to .env.example
- [X] T005 [P] Create sample-data/agents.csv with columns agent_id,name,type for every agent in sample-data/calls.csv: agt_25–agt_28 type `ai`, all others `human`, with readable display names (data-model.md Agent.agent_id, Agent.name, Agent.type)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: New uploads and reads in Ingestion, the confidence rule, rule bands, the Analytics
client and the sample conversations that every story builds on.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T006 [P] Write failing validation tests for the conversations file in services/ingestion/tests/test_validation_conversations.py: required columns (422 with `missing_columns`); data-model.md Conversation.steps (split on "|", each an allowed step, empty → skipped with line number), Conversation.objection_raised (true/false case-insensitive, else skipped), Conversation.call_id (missing → skipped), Conversation.transcript (empty allowed); repeated call_id → last wins with warning
- [X] T007 [P] Write failing validation tests for the agents file in services/ingestion/tests/test_validation_agents.py: required columns; data-model.md Agent.type (human/ai case-insensitive, else skipped), Agent.name (empty allowed), Agent.agent_id (missing → skipped)
- [X] T008 Add FileType `conversations` and `agents`, Conversation and Agent models in services/ingestion/src/ingestion/models.py and the validation rules in services/ingestion/src/ingestion/validation.py; make T006 and T007 pass
- [X] T009 Write failing store/API tests in services/ingestion/tests/test_conversations_agents_api.py: upload both types with merge (key replaces) and replace (clears only that table); upload warnings for a conversation whose call_id is not in calls and for a call that was not answered; GET /conversations and GET /agents return stored rows (contracts/ingestion.md)
- [X] T010 Add `conversations` and `agents` tables, merge/replace and reads in services/ingestion/src/ingestion/store.py and the upload handling plus GET /conversations, GET /agents in services/ingestion/src/ingestion/api.py; make T009 pass
- [X] T011 [P] Write failing unit tests for the confidence rule (research R6; FR-225–FR-227) in services/analytics/tests/unit/test_confidence.py: thresholds 100/30 calls and 10%/25% empty outcome, boundaries (exactly 100, 30, 10%, 25%), reason text naming size first then gaps, zero calls → no confidence
- [X] T012 Add the Confidence model (level, reason, calls, missing_outcome) to services/analytics/src/analytics/models.py and `confidence(calls, missing_outcome)` in services/analytics/src/analytics/confidence.py; add a `figure_with_confidence` helper that builds a spec 2 Figure plus confidence; make T011 pass
- [X] T013 [P] Write failing unit tests for required key steps and rule bands (data-model.md "Derived values"; FR-202, FR-215) in services/analytics/tests/unit/test_bands.py: objection raised vs not, each Good/OK/Poor branch, answered without conversation → "No conversation data", not answered → "Not answered"
- [X] T014 Implement required key steps and `rule_band(call, conversation)` in services/analytics/src/analytics/scoring.py; make T013 pass
- [X] T015 Add `get_conversations()` and `get_agents()` to services/analytics/src/analytics/ingestion_client.py (same timeout and 502 handling as existing reads) with a test in services/analytics/tests/unit/test_ingestion_client_new.py written first
- [X] T016 [P] Write a failing test for the sample generator in services/analytics/tests/unit/test_sample_generator.py (runs under `make test`; imports scripts/generate_conversations.py by file path): same output on two runs; one row per answered sample call; only allowed steps; booked calls include offer_booking; all three bands occur; about 40% objection_raised true
- [X] T017 Write scripts/generate_conversations.py (research R11: seed from call_id, outcome-fitting steps, template transcripts) and generate sample-data/conversations.csv; make T016 pass
- [X] T018 Add test fixtures to services/analytics/tests/conftest.py: a small set of calls, conversations and agents covering human, ai and untyped agents, every band, objection raised/not, a call with no conversation and a call with an empty outcome, with hand-computed expected counts

---

## Phase 3: User Story 1 - Compare human and AI agents (Priority: P1) 🎯 MVP

**Goal**: Agents page with Human / AI / Type unknown summaries and a table of every agent.

**Independent Test**: Upload the sample locations, campaigns, calls and agents files; open
Agents; check group totals and each agent row against an independent count.

### Tests for User Story 1 ⚠️

- [X] T019 [P] [US1] Write failing unit tests for agent groups and rows (data-model.md "Response shapes" AgentGroupSummary, AgentRow; FR-207–FR-209) in services/analytics/tests/unit/test_agents.py: rates over answered calls with numerator/denominator, band shares, untyped agents in "Type unknown", agents-file-not-loaded note, sort order, agent listed in agents but with no calls shows 0
- [X] T020 [P] [US1] Write tests/agents_reference.py (no analytics imports) and a failing check of every Agents number on the sample data in services/analytics/tests/unit/test_sample_data_agents.py (SC-201)
- [X] T021 [P] [US1] Write a failing contract test for GET /metrics/agents in services/analytics/tests/contract/test_agents_endpoint.py: shape, 422 bad version_mode, 502 when Ingestion is down, empty state
- [X] T022 [P] [US1] Write a failing gateway test for GET /api/metrics/agents (10 s, pass-through, 502) in services/gateway/tests/test_agents_route.py
- [X] T023 [P] [US1] Write failing Vitest tests in frontend/tests/AgentsPage.test.tsx: group cards, agent table, "N of M calls" captions, confidence badge rendered from the response, "Upload an agents file…" note, loading/error/empty states, version toggle, the one-line confidence explanation (FR-229)

### Implementation for User Story 1

- [X] T024 [US1] Add AgentsView models to services/analytics/src/analytics/models.py and `compute_agents_view(...)` in services/analytics/src/analytics/agents.py using scoring.rule_band and confidence; make T019 and T020 pass
- [X] T025 [US1] Add GET /metrics/agents in services/analytics/src/analytics/api.py; make T021 pass
- [X] T026 [US1] Add GET /api/metrics/agents in services/gateway/src/gateway/routes.py; make T022 pass
- [X] T027 [US1] Add `/api/metrics/agents` to ROUTE_MAP in scripts/export_openapi.py; run `make openapi` and `make typegen`
- [X] T028 [P] [US1] Create frontend/src/components/ConfidenceBadge.tsx (shows level and reason from the response; nothing when absent) with its test in frontend/tests/ConfidenceBadge.test.tsx written first
- [X] T029 [US1] Add `getAgents(versionMode)` to frontend/src/api/client.ts, create frontend/src/pages/AgentsPage.tsx, add "Agents" nav after Spend in frontend/src/App.tsx, and add the `agents` and `conversations` choices to frontend/src/pages/UploadPage.tsx; make T023 pass

**Checkpoint**: Agents page works on sample data without conversations or AI.

---

## Phase 4: User Story 2 - See which conversation paths lead to bookings (Priority: P2)

**Goal**: Paths page with ranked step sequences, grouped rows, step lift and an agent-type
filter.

**Independent Test**: Upload sample data including conversations; open Paths; check each path's
calls and booking rate against an independent count; row calls add up to all answered calls.

### Tests for User Story 2 ⚠️

- [X] T030 [P] [US2] Write failing unit tests for paths (data-model.md PathRow, StepRow, PathsView; FR-210–FR-214) in services/analytics/tests/unit/test_paths.py: path labels, ≥30 threshold, "Other paths" and "No conversation data" rows last, difference in points, sort order, step with/without rates, agent_type filter recomputes the overall rate, row calls sum to answered calls
- [X] T031 [P] [US2] Extend tests/agents_reference.py and add a failing sample-data check of every Paths number in services/analytics/tests/unit/test_sample_data_paths.py (SC-201, SC-202)
- [X] T032 [P] [US2] Write a failing contract test for GET /metrics/paths (shape, agent_type values, 422 on bad agent_type, 502) in services/analytics/tests/contract/test_paths_endpoint.py
- [X] T033 [P] [US2] Write a failing gateway test for GET /api/metrics/paths in services/gateway/tests/test_paths_route.py
- [X] T034 [P] [US2] Write failing Vitest tests in frontend/tests/PathsPage.test.tsx: path table with ± points, grouped rows, step table, filter control, badges, states, version toggle (FR-230), the one-line confidence explanation (FR-229)

### Implementation for User Story 2

- [X] T035 [US2] Add PathsView models and `compute_paths_view(...)` in services/analytics/src/analytics/paths.py; make T030 and T031 pass
- [X] T036 [US2] Add GET /metrics/paths in services/analytics/src/analytics/api.py; make T032 pass
- [X] T037 [US2] Add GET /api/metrics/paths in services/gateway/src/gateway/routes.py and ROUTE_MAP in scripts/export_openapi.py; regenerate OpenAPI and types; make T033 pass
- [X] T038 [US2] Add `getPaths(versionMode, agentType)` to frontend/src/api/client.ts, create frontend/src/pages/PathsPage.tsx and add "Paths" nav in frontend/src/App.tsx; make T034 pass

**Checkpoint**: Paths page works on sample data.

---

## Phase 5: User Story 3 - Score calls and compare rules with an AI judge (Priority: P3)

**Goal**: Scoring page with rule bands for all calls, plus the optional AI judge on a balanced
sample of 100 calls, with agreement, disagreements, cost and "AI judge spend: $X of $15".

**Independent Test**: Check band counts against the rules; with a key, run the judge, see 100
calls scored with agreement and cost; a second run costs $0.00. Without a key, bands still show.

### Tests for User Story 3 ⚠️

- [X] T039 [P] [US3] Write failing unit tests for the scoring view and judge sample in services/analytics/tests/unit/test_scoring.py: judge section built from AI verdicts (data-model.md JudgeSection: agreement = agreeing ÷ scored as a Figure with confidence from the scored calls, disagreements, failures excluded from the denominator, available false with a message when the AI service is unreachable or AI is off); band summaries per agent type with Not answered and No conversation data (FR-216), rules_text (FR-217), sample of 100 balanced by band with refill, ≥20 AI-agent calls when available, deterministic for the same data, fewer than 100 when not enough (data-model.md JudgeSampleItem)
- [X] T040 [P] [US3] Add a failing sample-data check of every Scoring number in services/analytics/tests/unit/test_sample_data_scoring.py using tests/agents_reference.py (SC-201)
- [X] T041 [P] [US3] Write failing contract tests for GET /metrics/scoring (including 200 with `judge.available` false when the AI service is down) and GET /scoring/judge-sample in services/analytics/tests/contract/test_scoring_endpoint.py
- [X] T042 [P] [US3] Write failing AI store and budget tests in services/ai/tests/test_budget.py: cost from usage × price table (data-model.md CostLogEntry.input_tokens, CostLogEntry.output_tokens, CostLogEntry.cost_usd, CostLogEntry.purpose, CostLogEntry.model), reservation under a lock, judge stops at $15 of judge spend, all calls stop at $250 including AI_SPEND_OFFSET_USD, reservation replaced by actual cost
- [X] T043 [P] [US3] Write failing config tests in services/ai/tests/test_config.py: key read from the environment, else from the repo `.env` file, environment wins; no key → ai_enabled false; the key never appears in `repr`, logs or any response
- [X] T044 [P] [US3] Write failing judge tests with a fake model client in services/ai/tests/test_judge.py: prompt includes transcript, steps and call details; parsed band and reason stored per call + version (data-model.md JudgeResult.call_id + JudgeResult.updated_at unique: a retry of a failed call replaces its row, never duplicates; JudgeResult.status, JudgeResult.band, JudgeResult.reason); refusal / schema_enforcement_failed / max_tokens / bad band → status failed "AI could not score"; cached calls skipped and run_cost 0; failed calls retried next run; judge-summary returns verdicts for the current sample (data-model.md JudgeSummary) with no agreement math; limit reached part-way returns JudgeRunResult with limit_reached and message; no key → 409
- [X] T045 [P] [US3] Write failing API tests in services/ai/tests/test_api.py for GET /ai/status, POST /ai/judge-runs, GET /ai/judge-summary, GET /ai/cost-log (contracts/ai.md), including 502 naming Analytics, Ingestion or Claude
- [X] T046 [P] [US3] Write failing gateway tests for GET /api/metrics/scoring, GET /api/ai/status and POST /api/ai/judge-runs (240 s) with 502 `details.service = "AI"` in services/gateway/tests/test_scoring_ai_routes.py
- [X] T047 [P] [US3] Write failing Vitest tests in frontend/tests/ScoringPage.test.tsx: band table, rule explanation, Not answered count, AI off message, "Score a sample with AI" button and running state, agreement with "N of M calls", disagreements table, run cost, "AI judge spend: $X of $15", limit reached message, AI service down with "Try again" while bands still show, agreement read from the scoring response's judge section with its badge, version toggle (FR-230), the one-line confidence explanation (FR-229), the note that the judge uses the latest version

### Implementation for User Story 3

- [X] T048 [US3] Add ScoringView, JudgeSection and JudgeSampleItem models, services/analytics/src/analytics/ai_client.py (GET /ai/judge-summary, AI_URL, 10 s, unreachable → None), and `compute_scoring_view(...)`, `judge_sample(...)` in services/analytics/src/analytics/scoring.py; make T039 and T040 pass
- [X] T049 [US3] Add GET /metrics/scoring and GET /scoring/judge-sample in services/analytics/src/analytics/api.py; make T041 pass
- [X] T050 [US3] Implement services/ai/src/ai/config.py (settings; load `.env` when ANTHROPIC_API_KEY unset; key kept out of repr) and services/ai/src/ai/store.py (SQLite cost_log, judge_results) and services/ai/src/ai/budget.py; make T042 and T043 pass
- [X] T051 [US3] Implement services/ai/src/ai/model_client.py: async Anthropic client created with the key passed explicitly; `messages.parse` with a Pydantic output model; model from AI_MODEL; effort `medium`; server-side refusal fallbacks (research R7); returns parsed output, stop reason, usage and serving model; a FakeModelClient for tests in services/ai/tests/fakes.py
- [X] T052 [US3] Implement services/ai/src/ai/clients.py (Analytics judge sample, Ingestion conversations and call versions) and services/ai/src/ai/judge.py (prompt, up to 8 calls in parallel, cache keyed by call + version, failures, verdict list, run result); make T044 pass
- [X] T053 [US3] Implement the routes in services/ai/src/ai/api.py and wire services/ai/src/ai/main.py; make T045 pass
- [X] T054 [US3] Add GET /api/metrics/scoring, GET /api/ai/status and POST /api/ai/judge-runs (AI_URL backend) in services/gateway/src/gateway/routes.py; add them and the ai service to scripts/export_openapi.py; regenerate OpenAPI (including services/ai/openapi.json) and types; make T046 pass
- [X] T055 [US3] Add `getScoring`, `getAiStatus`, `runJudge` to frontend/src/api/client.ts (after a run, reload scoring and status), create frontend/src/pages/ScoringPage.tsx and add "Scoring" nav in frontend/src/App.tsx; make T047 pass

**Checkpoint**: Scoring page shows bands with no key; with a key the judge runs and caches.

---

## Phase 6: User Story 4 - Know how far to trust each number (Priority: P4)

**Goal**: Confidence badges on every rate on Dashboard and Spend too, with no number changed.

**Independent Test**: For chosen rates on all five pages, compute calls and empty-outcome share
by hand and check badge and reason; Dashboard and Spend numbers identical to before.

### Tests for User Story 4 ⚠️

- [X] T056 [P] [US4] Write failing tests that every rate and share in GET /metrics/summary carries confidence matching its denominator calls and empty outcomes, that all existing values are unchanged, and that every value in GET /metrics/summary and GET /metrics/spend is identical before and after uploading conversations and agents files, in services/analytics/tests/unit/test_summary_confidence.py (FR-204, FR-225, FR-228, SC-208)
- [X] T057 [P] [US4] Write failing tests that every non-null Figure in GET /metrics/spend carries confidence based on the row's calls, null figures carry none, and all values are unchanged, in services/analytics/tests/unit/test_spend_confidence.py
- [X] T058 [P] [US4] Write failing Vitest tests that DashboardPage and SpendPage render a ConfidenceBadge next to each rate and the one-line explanation (FR-229) in frontend/tests/DashboardPage.test.tsx and frontend/tests/SpendPage.test.tsx

### Implementation for User Story 4

- [X] T059 [US4] Add optional `confidence` to NullableNumberWithNote, LabeledCount and Figure in services/analytics/src/analytics/models.py and fill it in services/analytics/src/analytics/metrics.py and services/analytics/src/analytics/spend.py; make T056 and T057 pass; existing spec 1 and 2 tests still pass
- [X] T060 [US4] Regenerate OpenAPI and types, then add badges and the explanation line to frontend/src/pages/DashboardPage.tsx and frontend/src/pages/SpendPage.tsx (and the explanation line to the three new pages); make T058 pass

**Checkpoint**: Every rate on every page has a badge.

---

## Phase 7: Polish & Cross-Cutting Concerns

- [X] T061 Run scripts/rewrite_transcripts.py once with the app running and the key in `.env`: write the script first (picks every 30th answered call, sends to POST /ai/rewrites, keeps steps and outcome, writes back into sample-data/conversations.csv); add POST /ai/rewrites in services/ai/src/ai/rewrite.py and services/ai/src/ai/api.py with fake-client tests in services/ai/tests/test_rewrite.py written first (each call logged with purpose `rewrite`, blocked by the $250 guard including the offset, steps and outcome unchanged, 409 with no key); record the logged cost. Done 2026-12-29: 132 transcripts (every 30th answered call), claude-sonnet-5-6, $0.8638
- [X] T062 [P] Write services/ai/README.md (purpose, run, configuration incl. `.env` key, endpoints, guards, cost log) and update services/ingestion/README.md, services/analytics/README.md, services/gateway/README.md, frontend/README.md
- [X] T063 [P] Update README.md: new pages, the AI service, putting the key in `.env`, AI is optional, sample files to upload, spec 3 links
- [X] T064 [P] Add a performance test that agents, paths and scoring views each compute in under 0.5 s on the sample data in services/analytics/tests/unit/test_agent_views_performance.py (SC-206)
- [X] T065 Run `make openapi` and `make typegen` and confirm no diff
- [X] T066 Audit docstrings/TSDoc on all new and changed files; review all new labels, notes and reasons for plain language
- [X] T067 Check no secret is in the diff (`git diff` / `git grep` for the key prefix) and that `.env` is still ignored
- [ ] T068 Run every scenario in specs/003-agent-analysis-scoring/quickstart.md, fill in its expected sample figures from the reference check, and record results there (scenario 16 needs a person: leave open and note it). Status 2026-12-29: scenarios 1–15 pass (judge run: 100 scored, $0.3343, 65% agreement); 16 needs a person

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: no dependencies.
- **Foundational (Phase 2)**: after Setup; blocks all stories.
- **US1 (Phase 3)**: after Foundational. MVP.
- **US2 (Phase 4)**: after Foundational; independent of US1 except shared App.tsx nav edits.
- **US3 (Phase 5)**: after Foundational; independent of US1/US2 except App.tsx nav; uses the
  AI service skeleton from Setup.
- **US4 (Phase 6)**: after Foundational; best after US1–US3 so the new pages already show badges.
- **Polish (Phase 7)**: after the stories it touches; T061 needs US3's AI service.

### Within Each User Story

- Tests first and failing, then models, then compute, then endpoint, gateway, types, UI.
- Regenerate OpenAPI and types before UI work that uses new fields.

### Parallel Opportunities

- Setup: T004 and T005.
- Foundational: T006, T007, T011, T013, T016 in parallel.
- Each story: all test tasks marked [P] in parallel; UI component T028 alongside backend work.
- US2 and US3 can be built in parallel after Foundational.

---

## Parallel Example: User Story 1

```text
T019 test_agents.py, T020 reference check, T021 contract test, T022 gateway test,
T023 AgentsPage tests — all at once; then T024 → T025 → T026 → T027 → T029, with T028 alongside.
```

## Parallel Example: User Story 3

```text
T039–T047 tests at once; Analytics (T048–T049) and AI service (T050–T053) in parallel;
then T054 gateway, then T055 UI.
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Setup and Foundational.
2. US1: Agents page with human vs AI comparison.
3. Stop and validate on the sample data.

### Incremental Delivery

1. US1 Agents → US2 Paths → US3 Scoring and AI judge → US4 badges everywhere → Polish.
2. Commit each finished phase to master.

---

## Notes

- [P] tasks touch different files with no dependency on unfinished tasks.
- The AI judge and rewrite are the only parts that spend money; tests never call the real model.
- The rewrite (T061) runs once; its output is committed so normal runs never repeat it.

## Phase 8: Convergence

- [ ] T069 Count answered calls with an empty agent_id in the Agents page's "Type unknown" group (for example as a "No agent recorded" row) in services/analytics/src/analytics/agents.py, so group totals match all answered calls and agree with the Scoring page; add a unit test in services/analytics/tests/unit/test_agents.py, per FR-232, SC-202, Constitution VI (partial)
- [ ] T070 Either always add the "Type unknown" band summary in compute_scoring_view (0 answered calls, "—" shares) in services/analytics/src/analytics/scoring.py, or add "(when any exist)" to FR-216 to match FR-207, per FR-216, US3/AC1 (partial)
- [ ] T071 Decide whether a per-request Claude API error (other than a connection or auth failure) should mark only that call "AI could not score" and let the judge run continue; then either change services/ai/src/ai/judge.py and model_client.py to do that, or reword the spec's judge "call fails" edge case to match the current 502-and-retry design, per spec edge case: judge call fails (partial)
