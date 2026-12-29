---

description: "Task list for Spend and Non-Lead View"
---

# Tasks: Spend and Non-Lead View

**Input**: Design documents from `/specs/002-spend-nonlead-view/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: Included. Constitution Principle III makes test-first (TDD) mandatory: every test task
MUST be written and observed failing before its implementation task starts.

**Documentation**: Constitution Principle IV applies to every task: Google-style docstrings on
every Python module, class and function; TSDoc on every TypeScript function and component.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

- Services: `services/<name>/src/<name>/`, tests in `services/<name>/tests/`
- UI: `frontend/src/`, tests in `frontend/tests/`
- Spec 1 code is in place; only new (+) and changed files from plan.md are touched
- Data rules: data-model.md sections "Derived values", "Row kinds", "Tables", "Ordering",
  "Invariants"; response shape: contracts/analytics-spend.openapi.yaml

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Confirm the spec 1 baseline before changing it. No new dependencies (plan.md).

- [X] T001 Run `make test` and record that all spec 1 suites pass (ingestion, analytics, gateway, frontend) before any spec 2 change; stop and report if any fail
- [X] T002 [P] Add small spend test fixtures to services/analytics/tests/conftest.py: campaigns covering every data-model.md "Row kinds" value (paid, paid_no_calls, no_budget) plus call builders for no-campaign and unknown-campaign calls, across 2 locations and 2 channels, with known expected spend over a 3-day period

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Response models, period and spend rules, the endpoint skeleton, gateway route,
generated types and the page shell that every story builds on.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T003 [P] Write failing unit tests for the period (data-model.md "Derived values" `period_start`, `period_end`, `period_days`: UTC dates of `started_at`, both ends counted, single-day = 1) and campaign spend (`daily_budget_usd × period_days`, FR-103) in services/analytics/tests/unit/test_spend_period.py
- [X] T004 [P] Write failing unit tests for row-kind classification (data-model.md "Row kinds": paid, paid_no_calls, no_budget, no_campaign, unknown_campaign with their spend value and note text) and for ordering (data-model.md "Ordering", FR-118) in services/analytics/tests/unit/test_spend_rows.py
- [X] T005 Add Pydantic models matching contracts/analytics-spend.openapi.yaml (Figure, RowKind, SpendRow, SpendTotals, ChartBar, Period, SpendView) to services/analytics/src/analytics/models.py; Figure.denominator is a number (not integer) so return on spend can divide by spend
- [X] T006 Create services/analytics/src/analytics/spend.py with: period computation, campaign spend, row-kind classification with notes, a `_figure(numerator, denominator, label, note)` helper that returns value null plus note on a zero or missing denominator (FR-120), and the ordering function; make T003 and T004 pass
- [X] T007 [P] Write a failing contract test for GET /metrics/spend basics in services/analytics/tests/contract/test_spend_endpoint.py: 200 with SpendView shape; 422 Problem for a bad or missing version_mode; 502 Problem when Ingestion is down; with no calls loaded `has_data` false, period and totals null, empty lists, `empty_message` "No calls loaded yet. Upload a calls file to see spend.", fixed `location_caption`
- [X] T008 Add `compute_spend_view(calls, campaigns, locations, version_mode)` returning an empty-state SpendView when there are no calls and a period plus empty tables otherwise in services/analytics/src/analytics/spend.py, and the route GET /metrics/spend (reuse the summary route's Ingestion client and 502 handling) in services/analytics/src/analytics/api.py; make T007 pass
- [X] T009 [P] Write a failing gateway test that GET /api/metrics/spend?version_mode=latest forwards unchanged to Analytics /metrics/spend with a 10 s timeout, passes 422 through and returns 502 when Analytics is down in services/gateway/tests/test_spend_route.py
- [X] T010 Add the GET /api/metrics/spend route (10 s read timeout, same `forward()` as the metrics route) in services/gateway/src/gateway/routes.py; make T009 pass
- [X] T011 Add `/api/metrics/spend` to ROUTE_MAP in scripts/export_openapi.py, run `make openapi` and `make typegen`, and commit regenerated services/analytics/openapi.json, services/gateway/openapi.json and frontend/src/api/types.ts
- [X] T012 [P] Write failing Vitest tests in frontend/tests/SpendPage.test.tsx: "Spend" nav link next to "Dashboard"; "Loading…" while fetching; the empty-state message when `has_data` is false; the spec 1 "can't reach the data" message with "Try again" on 502 (FR-121); the period text "Sep 1, 2026 – Oct 30, 2026, 60 days" (FR-102)
- [X] T013 Add `getSpend(versionMode)` in frontend/src/api/client.ts, create frontend/src/pages/SpendPage.tsx (fetch with stale-response guard as in DashboardPage, loading, empty, error and period display, version fixed to "latest" until US4), and add the "Spend" nav link next to "Dashboard" in frontend/src/App.tsx; make T012 pass

**Checkpoint**: Spend page opens, shows the period, empty and error states; endpoint and route return a valid SpendView.

---

## Phase 3: User Story 1 - See spend and cost per result by campaign (Priority: P1) 🎯 MVP

**Goal**: Campaign table with spend, calls, leads, bookings, booked revenue, cost per call/lead/booking, return on spend, and a paid-only totals line.

**Independent Test**: Load the sample data, open the Spend page, compare every campaign row and the totals with an independent calculation (quickstart #1–#5).

### Tests for User Story 1 ⚠️

- [X] T014 [P] [US1] Write failing unit tests for campaign rows in services/analytics/tests/unit/test_spend_campaigns.py:
  - FR-104/FR-104a rows: one per campaign with calls; budgeted no-call campaigns; one "No campaign" and one "Unknown campaign" row; $0 campaigns without calls left out.
  - Counts and money: calls, leads, bookings and booked revenue per data-model.md "Derived values"; cost per call, lead and booking; return on spend.
  - "—" rules: null values with notes per data-model.md "Row kinds" and FR-107, including "No leads yet" / "No bookings yet".
  - Return on spend on zero revenue: value 0 (FR edge case "$0.00 per $1").
- [X] T015 [P] [US1] Write failing unit tests for totals (data-model.md "Tables" Totals: total spend includes paid_no_calls spend; counts and cost numbers over paid rows only; caption "Totals include paid campaigns only."; spend null with note "Upload a campaigns file to see spend." when no campaigns are loaded) in services/analytics/tests/unit/test_spend_totals.py
- [X] T016 [P] [US1] Create the independent reference calculation services/analytics/tests/spend_reference.py (reads sample-data CSVs with the csv module only, no imports from `analytics`) for period, campaign rows and totals, and a failing test services/analytics/tests/unit/test_sample_data_spend.py comparing compute_spend_view to it within $0.01 for latest mode, including 60 days and $85,800.00 total spend (SC-101, SC-102)
- [X] T017 [P] [US1] Extend frontend/tests/SpendPage.test.tsx with failing tests: campaign table columns and labels; money and percentages formatted with format.ts (FR-020b); return on spend shown as "$3.41 per $1"; "—" plus note for null figures; denominator captions such as "$9,000.00 across 214 leads" (FR-120); totals line with its caption; rows rendered in response order

### Implementation for User Story 1

- [X] T018 [US1] Implement campaign rows (data-model.md "Tables" Campaign rows, "Row kinds", "Derived values") and their ordering in services/analytics/src/analytics/spend.py, using spec 1's `latest_versions` and `campaign_label` from metrics.py; make T014 pass
- [X] T019 [US1] Implement totals (data-model.md "Tables" Totals) in services/analytics/src/analytics/spend.py; make T015 and T016 pass
- [X] T020 [P] [US1] Add `formatReturnOnSpend(value)` returning "$3.41 per $1" (full-precision input, rounded on display per FR-120a) in frontend/src/format.ts, with a unit test in frontend/tests/format.test.ts written first
- [X] T021 [US1] Render the campaign table and totals line in frontend/src/pages/SpendPage.tsx (formatting only, no calculations); make T017 pass

**Checkpoint**: Campaign table and totals match the reference for the sample data (quickstart #1–#5).

---

## Phase 4: User Story 2 - See how much spend drew non-lead callers (Priority: P2)

**Goal**: Non-lead share, spend on non-leads, all-calls non-lead share, the "Above average non-leads" tag and the stacked bar chart.

**Independent Test**: For every row and the totals, non-lead share = not qualified ÷ all calls and spend on non-leads = spend × share; tag and chart as in quickstart #2, #5–#7.

### Tests for User Story 2 ⚠️

- [X] T022 [P] [US2] Write failing unit tests in services/analytics/tests/unit/test_spend_nonleads.py:
  - Non-lead share per data-model.md "Derived values": missed, voicemail and unknown outcomes are in the denominator but not the count (FR-109, FR-110).
  - Spend on non-leads: `spend × share` per row (FR-111); null with note for no-spend kinds; totals sum over paid rows.
  - All-calls non-lead share on the totals (FR-112).
  - `above_average_non_leads`: strictly above only; no tag at 0 calls (FR-112a).
  - No call dropped for its outcome (FR-113).
- [X] T023 [P] [US2] Write failing unit tests for chart bars (data-model.md "Tables" Chart bars: one per campaign row with spend > 0 in table order, `non_lead_spend` + `other_spend` = spend, paid_no_calls all "other") in services/analytics/tests/unit/test_spend_chart.py
- [X] T024 [P] [US2] Extend services/analytics/tests/spend_reference.py and test_sample_data_spend.py with non-lead share, spend on non-leads ($29,938.22 latest total), all-calls share (32.4%, 1,620 of 5,000) and tags, so they fail first
- [X] T025 [P] [US2] Extend frontend/tests/SpendPage.test.tsx with failing tests: non-lead share with caption "25.0% — 150 of 600 calls"; spend on non-leads column; "Above average non-leads" tag shown only when the flag is true; stacked bar chart with legend "Spend on non-leads" / "Other spend" and readable labels, one bar per chart item

### Implementation for User Story 2

- [X] T026 [US2] Add non-lead counts, non-lead share, spend on non-leads, the all-calls share and the tag flag to campaign rows and totals in services/analytics/src/analytics/spend.py; make T022 and T024 pass
- [X] T027 [US2] Add chart bars to SpendView in services/analytics/src/analytics/spend.py; make T023 pass
- [X] T028 [US2] Render non-lead columns, the tag and the Recharts stacked bar chart (fixed size like DashboardPage charts) above the campaign table in frontend/src/pages/SpendPage.tsx; make T025 pass

**Checkpoint**: Non-lead numbers, tags and chart match the reference (quickstart #2, #5–#7).

---

## Phase 5: User Story 3 - Compare channels and locations (Priority: P3)

**Goal**: Channel and location tables with the same columns and rules, including the location spend split and its caption.

**Independent Test**: Channel and location rows match the reference; calls add up to total calls, location spend adds up to total spend within $0.01 (quickstart #8, #9).

### Tests for User Story 3 ⚠️

- [X] T029 [P] [US3] Write failing unit tests for channel rows in services/analytics/tests/unit/test_spend_channels.py:
  - Grouping per data-model.md "Tables" Channel rows: calls by each call's own channel, including no-campaign and unknown-campaign calls.
  - Spend: sum of campaigns whose channel matches; a call whose channel differs from its campaign's.
  - Labels: channel display names (spec 1 FR-020a).
  - Same columns, "—" rules and tag as campaign rows (FR-117).
  - $0 channel (e.g. Organic) is `no_paid_campaigns` with note "No paid campaigns"; with no campaigns loaded every row is `no_campaigns_loaded` with note "Upload a campaigns file to see spend." (data-model.md "Row kinds", FR-117).
- [X] T030 [P] [US3] Write failing unit tests for location rows in services/analytics/tests/unit/test_spend_locations.py:
  - Spend split per data-model.md "Tables" Location rows: 40%/60% of $9,000 gives $3,600/$5,400; no-campaign and $0 calls add calls but no spend.
  - Special rows: "Unknown location"; "Not linked to a location" for paid_no_calls campaigns.
  - Invariants per data-model.md "Invariants": calls sum to total calls; spend sums to total spend within $0.01 (SC-103).
  - A location whose calls all have no campaign is `no_paid_campaigns` ("No paid campaigns"); with no campaigns loaded every row is `no_campaigns_loaded` (data-model.md "Row kinds", FR-117).
- [X] T031 [P] [US3] Extend services/analytics/tests/spend_reference.py and test_sample_data_spend.py with channel and location rows (Paid search $58,800.00; location spend sums to $85,800.00), failing first
- [X] T032 [P] [US3] Extend frontend/tests/SpendPage.test.tsx with failing tests: channel table and location table below the campaign table, same columns, the location caption text from the response

### Implementation for User Story 3

- [X] T033 [US3] Implement channel rows in services/analytics/src/analytics/spend.py; make T029 pass
- [X] T034 [US3] Implement location rows with the spend split in services/analytics/src/analytics/spend.py; make T030 and T031 pass
- [X] T035 [US3] Render the channel and location tables and the location caption in frontend/src/pages/SpendPage.tsx, reusing the campaign table component; make T032 pass

**Checkpoint**: All three tables match the reference (quickstart #8, #9).

---

## Phase 6: User Story 4 - Switch between latest and all versions (Priority: P4)

**Goal**: The dashboard's version toggle and caption on the Spend page; all-versions numbers correct and spend unchanged.

**Independent Test**: Toggle on the sample data: calls 5,000 → 5,411, spend stays $85,800.00, spend on non-leads $28,303.57 (quickstart #10).

### Tests for User Story 4 ⚠️

- [X] T036 [P] [US4] Write failing tests for all-versions mode in services/analytics/tests/unit/test_spend_all_versions.py:
  - Calls, outcomes and revenue count every version.
  - The period uses all versions' `started_at`.
  - Spend is unchanged when the period is the same (FR-119).
- [X] T037 [P] [US4] Extend services/analytics/tests/spend_reference.py and test_sample_data_spend.py to check every number in "all" mode against the reference (SC-102; 5,411 calls, $28,303.57 spend on non-leads), failing first
- [X] T038 [P] [US4] Extend frontend/tests/SpendPage.test.tsx with failing tests: VersionToggle present with "Latest version of each call" selected first; switching refetches with version_mode=all; the spec 1 all-versions caption is shown; a stale response from the previous mode is ignored

### Implementation for User Story 4

- [X] T039 [US4] Fix any failures from T036/T037 in services/analytics/src/analytics/spend.py (the version_mode path is wired in T008; this task makes the all-versions rules pass). Result 2026-12-29: T036/T037 passed on first run because T008 already wired the mode; mutation check (forcing latest-only) made 9 tests fail, so the tests do guard the path
- [X] T040 [US4] Add the existing VersionToggle component and caption to frontend/src/pages/SpendPage.tsx and pass the selected mode to `getSpend`; make T038 pass

**Checkpoint**: Toggle works; both modes match the reference (quickstart #10).

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Docs, contract sync, performance and end-to-end validation

- [X] T041 [P] Write a timing test asserting compute_spend_view over the sample data runs in under 0.5 s (headroom for the 2 s page target, SC-107) in services/analytics/tests/unit/test_spend_performance.py
- [X] T042 Re-run `make openapi` and `make typegen` and confirm services/*/openapi.json and frontend/src/api/types.ts have no uncommitted changes
- [X] T043 [P] Update services/analytics/README.md: GET /metrics/spend, link to specs/002-spend-nonlead-view/data-model.md for spend definitions
- [X] T044 [P] Update services/gateway/README.md route map with /api/metrics/spend
- [X] T045 [P] Update frontend/README.md pages list with the Spend page
- [X] T046 [P] Update root README.md (features list and quick tour) to mention the Spend page
- [X] T047 Audit all new and changed Python and TypeScript code for docstrings / TSDoc (Constitution IV) in services/analytics/src/analytics/spend.py, models.py, api.py, services/gateway/src/gateway/routes.py, frontend/src/pages/SpendPage.tsx, frontend/src/api/client.ts, frontend/src/format.ts
- [X] T048 Review every new label, note, caption and message for plain language and display names only (FR-121) in services/analytics/src/analytics/spend.py and frontend/src/pages/SpendPage.tsx
- [ ] T049 Run every scenario in specs/002-spend-nonlead-view/quickstart.md (scenario 14 needs a person: leave open and note it) and record results in specs/002-spend-nonlead-view/quickstart.md
  - Note (2026-12-29): scenarios 1–12 pass (results table in quickstart.md); scenario 13 browser timing and scenario 14 need a person, so this task stays open.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies
- **Foundational (Phase 2)**: Depends on Setup; blocks all user stories
- **US1 (Phase 3)**: Depends on Foundational
- **US2 (Phase 4)**: Depends on US1 (adds columns, totals and chart on top of campaign rows)
- **US3 (Phase 5)**: Depends on US1 (reuses the row builder); can run alongside US2 on the backend, but both edit spend.py and SpendPage.tsx, so run them in sequence
- **US4 (Phase 6)**: Depends on Foundational; its full reference check needs US1–US3 numbers, so run it last among the stories
- **Polish (Phase 7)**: Depends on all user stories

### Within Each User Story

- Tests MUST be written and FAIL before implementation (Constitution III)
- spend.py rules before the page; the page only renders the response

### Parallel Opportunities

- T002 in Setup
- T003, T004, T007, T009, T012 in Foundational (different files)
- All test tasks marked [P] within each story phase
- T043–T046 in Polish

---

## Parallel Example: User Story 1

```bash
# Write all US1 tests together (all fail first):
T014 test_spend_campaigns.py
T015 test_spend_totals.py
T016 spend_reference.py + test_sample_data_spend.py
T017 SpendPage.test.tsx (campaign table)
```

## Parallel Example: User Story 2

```bash
T022 test_spend_nonleads.py
T023 test_spend_chart.py
T024 spend_reference.py (non-leads)
T025 SpendPage.test.tsx (non-leads, tag, chart)
```

## Parallel Example: User Story 3

```bash
T029 test_spend_channels.py
T030 test_spend_locations.py
T031 spend_reference.py (channels, locations)
T032 SpendPage.test.tsx (channel, location tables)
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational
3. Complete Phase 3: User Story 1
4. **STOP and VALIDATE**: campaign table and totals on the sample data (quickstart #1–#5)

### Incremental Delivery

1. Setup + Foundational → Spend page shell, endpoint and route
2. US1 → campaign spend and cost per result (MVP)
3. US2 → non-lead share, spend on non-leads, tag, chart
4. US3 → channel and location tables
5. US4 → latest/all toggle
6. Polish → performance check, READMEs, OpenAPI sync, docs audit, quickstart run

---

## Notes

- [P] tasks = different files, no dependencies
- [Story] label maps task to specific user story for traceability
- Each finished phase is committed to master (owner preference)
- Stop at any checkpoint to validate the story independently
- Never commit secrets; `.env` is gitignored

## Phase 8: Convergence

- [ ] T050 Make the Spend page's version toggle meet the visible-caption and visible-label rule: resolved by the same change as spec 001 T081 in frontend/src/components/VersionToggle.tsx (visible caption next to the toggle and the full "Latest version of each call" label, or an owner decision recorded in FR-119 / spec 001 FR-018); update the SpendPage Vitest check so it no longer passes on screen-reader-only text, per US4/AC1, US4/AC2, FR-119 (partial)
