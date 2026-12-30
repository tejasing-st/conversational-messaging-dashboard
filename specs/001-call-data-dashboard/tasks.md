---

description: "Task list for Call Data Upload, Cleaning and Core Dashboard"
---

# Tasks: Call Data Upload, Cleaning and Core Dashboard

**Input**: Design documents from `/specs/001-call-data-dashboard/`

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
- Ports: gateway 8000, ingestion 8001, analytics 8002, UI 5173 (research.md)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization and basic structure

- [X] T001 Create the directory layout from plan.md (services/gateway, services/ingestion, services/analytics, frontend) and extend root .gitignore with `.venv/`, `__pycache__/`, `*.db`, `node_modules/`, `dist/`
- [X] T002 [P] Initialize uv project for ingestion (Python 3.11; fastapi, uvicorn, python-multipart; dev: pytest, httpx) in services/ingestion/pyproject.toml with package services/ingestion/src/ingestion/__init__.py
- [X] T003 [P] Initialize uv project for analytics (Python 3.11; fastapi, uvicorn, httpx; dev: pytest) in services/analytics/pyproject.toml with package services/analytics/src/analytics/__init__.py
- [X] T004 [P] Initialize uv project for gateway (Python 3.11; fastapi, uvicorn, httpx, python-multipart; dev: pytest) in services/gateway/pyproject.toml with package services/gateway/src/gateway/__init__.py
- [X] T005 [P] Scaffold Vite React + TypeScript app with Recharts, Vitest, @testing-library/react and openapi-typescript in frontend/package.json
- [X] T006 Create run.sh that first installs dependencies (`uv sync` in each service, `npm install` in frontend), then starts ingestion (8001), analytics (8002), gateway (8000) and the UI (5173), reads port overrides from environment variables, and stops all processes on Ctrl+C in run.sh
- [X] T007 Create Makefile with targets `dev` (calls ./run.sh), `test` (pytest in each service + Vitest), `typegen` (openapi-typescript from gateway spec) and `openapi` (export each service's spec) in Makefile
- [X] T008 [P] Create shared test CSV fixtures (small valid calls/campaigns/locations, plus files with bad rows, missing columns, empty file, exact repeats, unknown campaign/location) in services/ingestion/tests/fixtures/

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core infrastructure that MUST be complete before ANY user story can be implemented

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T009 [P] Write failing tests for the SQLite store schema and basic read/write of CallVersion, Campaign, Location, Upload and UploadIssue in services/ingestion/tests/unit/test_store.py
- [X] T010 Implement the SQLite store with tables for data-model.md CallVersion (primary key CallVersion.call_id + CallVersion.updated_at), Campaign (key Campaign.campaign_id), Location (key Location.location_id), Upload and UploadIssue, database path from env var, in services/ingestion/src/ingestion/store.py
- [X] T011 [P] Create Pydantic models matching data-model.md entities and contracts/ingestion.openapi.yaml schemas (CallVersion, Campaign, Location, UploadSummary, UploadIssue, Problem), including enums for data-model.md Upload.file_type, Upload.mode and UploadIssue.severity, in services/ingestion/src/ingestion/models.py
- [X] T012 [P] Write failing tests for `/health` on each service and for the shared error shape (invalid inputs return 422 `{message, details}` per contracts Problem) in services/ingestion/tests/contract/test_health.py, services/analytics/tests/contract/test_health.py and services/gateway/tests/test_health.py
- [X] T013 Create FastAPI apps with `/health` (gateway `/api/health` also reports each backend's health) and an error handler that returns every error, including request validation errors, as 422/4xx/5xx Problem `{message, details}` in services/ingestion/src/ingestion/main.py, services/analytics/src/analytics/main.py and services/gateway/src/gateway/main.py
- [X] T014 [P] Write failing tests for GET `/call-versions`, `/campaigns`, `/locations` per contracts/ingestion.openapi.yaml in services/ingestion/tests/contract/test_read_endpoints.py
- [X] T015 Implement GET `/call-versions`, `/campaigns`, `/locations` in services/ingestion/src/ingestion/api.py
- [X] T016 [P] Write failing tests (mocked HTTP) for the Ingestion client, including a plain-language error when Ingestion is unreachable or exceeds the 10-second read timeout, in services/analytics/tests/unit/test_ingestion_client.py
- [X] T017 Implement the Ingestion REST client (fetch call versions, campaigns, locations; base URL from env var; 10-second timeout) in services/analytics/src/analytics/ingestion_client.py
- [X] T018 [P] Write failing tests for the gateway forwarding helper (passes request/response, including 422 Problem responses, through unchanged; 10-second read and 60-second upload timeouts; returns 502 Problem with a plain-language message when a service is unreachable or times out) in services/gateway/tests/test_forwarding.py
- [X] T019 Implement the gateway forwarding helper per contracts/gateway.md in services/gateway/src/gateway/routes.py
- [X] T020 [P] Create the UI API layer: a placeholder types file frontend/src/api/types.ts (replaced by `make typegen` once T023 exists) and a documented plain-fetch gateway client (base URL from Vite env) in frontend/src/api/client.ts
- [X] T021 [P] Create the app shell with navigation between Upload, Dashboard and Call History pages in frontend/src/App.tsx
- [X] T022 [P] Create starter READMEs (purpose, run, config env vars, data owned) in services/gateway/README.md, services/ingestion/README.md, services/analytics/README.md and frontend/README.md
- [X] T023 Implement the `make openapi` script (export each service's FastAPI spec to services/<name>/openapi.json and build the gateway spec by merging the gateway routes with schemas from services/ingestion/openapi.json and services/analytics/openapi.json, without redefining schemas, per contracts/gateway.md) and `make typegen` (openapi-typescript writes frontend/src/api/types.ts) in scripts/export_openapi.py and Makefile

**Checkpoint**: Foundation ready - user story implementation can now begin

---

## Phase 3: User Story 1 - Upload call data (Priority: P1) 🎯 MVP

**Goal**: Marketer uploads calls, campaigns and locations CSVs with Merge or Replace and sees a plain-language summary of loaded, ignored and skipped rows.

**Independent Test**: Upload the three sample CSVs into an empty system; the summary shows 8 locations, 12 campaigns and 5,411 call rows loaded, 0 skipped (quickstart #2).

### Tests for User Story 1 ⚠️

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [X] T024 [P] [US1] Write failing tests for required-column checks per file type (columns per spec FR-001a; missing columns named in a plain-language message; empty or non-CSV file rejected whole with a plain message; extra columns ignored with one warning naming them) in services/ingestion/tests/unit/test_validation_columns.py
- [X] T025 [P] [US1] Write failing tests for calls row validation covering every rule for data-model.md CallVersion.call_id, CallVersion.started_at, CallVersion.ended_at, CallVersion.duration_seconds, CallVersion.caller_number_hash, CallVersion.tracking_number, CallVersion.marketing_channel, CallVersion.location_id, CallVersion.answered, CallVersion.outcome, CallVersion.revenue_usd and CallVersion.updated_at, plus empty CallVersion.campaign_id and CallVersion.agent_id accepted, a booked row without CallVersion.revenue_usd or a non-booked row with it loaded with a warning (FR-007a), and reasons carrying the spreadsheet line number (header = line 1), in services/ingestion/tests/unit/test_validation_calls.py
- [X] T026 [P] [US1] Write failing tests for campaigns and locations row validation per data-model.md Campaign.campaign_id, Campaign.name, Campaign.channel, Campaign.daily_budget_usd, Location.location_id, Location.name and Location.timezone, plus a repeated ID in one file where the last row wins with a warning (FR-007b), in services/ingestion/tests/unit/test_validation_reference.py
- [X] T027 [P] [US1] Write failing tests for load modes: Replace clears that file type; Merge adds calls and ignores exact repeats of CallVersion.call_id + CallVersion.updated_at (also inside one file); Merge overwrites existing Campaign.campaign_id and Location.location_id; a failure partway through leaves stored data exactly as before the upload (FR-005a), in services/ingestion/tests/unit/test_store_load_modes.py
- [X] T028 [P] [US1] Write failing tests for unknown references: calls whose CallVersion.campaign_id or CallVersion.location_id is not loaded are stored and reported as warnings (FR-010a), in services/ingestion/tests/unit/test_unknown_references.py
- [X] T029 [P] [US1] Write failing contract tests for POST `/uploads/{file_type}?mode=` (200 UploadSummary with rows_loaded, rows_ignored_as_repeats, rows_skipped, warnings, issues_total and at most the first 100 issues; 422 Problem with details.missing_columns; 422 for empty/non-CSV files and invalid file_type or mode) per contracts/ingestion.openapi.yaml in services/ingestion/tests/contract/test_uploads.py
- [X] T030 [P] [US1] Write failing test that the gateway forwards POST `/api/uploads/{file_type}` to Ingestion in services/gateway/tests/test_upload_route.py
- [X] T031 [P] [US1] Write failing Vitest tests for the Upload page (file picker per type, required Merge/Replace choice, "Processing…" message while uploading, summary with loaded/ignored/skipped/warning totals and the issues returned (first 100, with "showing first 100 of N" when issues_total > 100), plain-language errors, and the FR-020c "Try again" message on 502) in frontend/tests/UploadPage.test.tsx

### Implementation for User Story 1

- [X] T032 [US1] Implement required-column, empty/non-CSV and extra-column checks per spec FR-001a and FR-006 in services/ingestion/src/ingestion/validation.py (depends on T024)
- [X] T033 [US1] Implement calls row validation per data-model.md CallVersion.call_id, CallVersion.started_at, CallVersion.ended_at, CallVersion.duration_seconds, CallVersion.caller_number_hash, CallVersion.tracking_number, CallVersion.campaign_id, CallVersion.marketing_channel, CallVersion.location_id, CallVersion.answered, CallVersion.outcome, CallVersion.revenue_usd, CallVersion.agent_id and CallVersion.updated_at, returning a plain-language reason with the row number per data-model.md UploadIssue.row_number, in services/ingestion/src/ingestion/validation.py (depends on T025, T032)
- [X] T034 [US1] Implement campaigns and locations row validation (with last-row-wins plus warning for repeated IDs, FR-007b) per data-model.md Campaign.campaign_id, Campaign.name, Campaign.channel, Campaign.daily_budget_usd, Location.location_id, Location.name and Location.timezone in services/ingestion/src/ingestion/validation.py (depends on T026, T032)
- [X] T035 [US1] Implement Replace and Merge loading per data-model.md Upload.mode as one all-or-nothing transaction per file (FR-005a), with exact-repeat ignore and reference upsert, recording data-model.md Upload.file_type, Upload.rows_loaded, Upload.rows_ignored_as_repeats, Upload.rows_skipped and UploadIssue.row_number, UploadIssue.severity, UploadIssue.reason, in services/ingestion/src/ingestion/store.py (depends on T027, T010)
- [X] T036 [US1] Implement unknown campaign/location warning detection against currently loaded reference data in services/ingestion/src/ingestion/store.py (depends on T028, T035)
- [X] T037 [US1] Implement POST `/uploads/{file_type}` wiring validation and loading, returning UploadSummary (issues capped at the first 100, issues_total = all) or 422 Problem, in services/ingestion/src/ingestion/api.py (depends on T029, T033–T036)
- [X] T038 [US1] Add the gateway route POST `/api/uploads/{file_type}` in services/gateway/src/gateway/routes.py (depends on T030, T019)
- [X] T039 [US1] Document the upload endpoints in services/ingestion/README.md and services/gateway/README.md, run `make openapi` and `make typegen`, and commit services/*/openapi.json and frontend/src/api/types.ts (depends on T037, T038, T023)
- [X] T040 [US1] Build the Upload page using only gateway responses and generated types (no client-side validation logic), with the "Processing…" message and FR-020c "Try again" message, in frontend/src/pages/UploadPage.tsx (depends on T031, T020, T039)

**Checkpoint**: User Story 1 is fully functional and testable independently, with READMEs and OpenAPI specs updated (constitution Development Workflow gate)

---

## Phase 4: User Story 2 - See core call performance (Priority: P2)

**Goal**: Marketer sees total calls, answer rate, outcome breakdown, total revenue, revenue per call, average booking value, calls by day (UTC), average duration and calls by campaign, using the latest version of each call.

**Independent Test**: Load the sample data; every dashboard number matches an independent calculation, total calls is 5,000, "Unknown / not yet classified" and "No campaign" appear (quickstart #1, #3).

### Tests for User Story 2 ⚠️

- [X] T041 [P] [US2] Write failing unit tests for latest-version selection (greatest CallVersion.updated_at per CallVersion.call_id) in services/analytics/tests/unit/test_versions.py
- [X] T042 [P] [US2] Write failing unit tests for every metric in the data-model.md "Derived metrics" table (total_calls, answer_rate from CallVersion.answered, outcome_breakdown from CallVersion.outcome with display names per spec FR-020a incl. "Unknown / not yet classified" and shares divided by all calls so they sum to 100%, every outcome counted (FR-011), total_revenue/revenue_per_call/average_booking_value from CallVersion.revenue_usd, calls_by_day from UTC date of CallVersion.started_at with zero-call days filled as 0, average_duration_seconds from CallVersion.duration_seconds), including zero-denominator values returned empty with a note and every rate, share and average returned with its numerator, denominator and denominator label (FR-022), in services/analytics/tests/unit/test_metrics.py
- [X] T043 [P] [US2] Write failing unit tests for campaign labels: name from Campaign.name, "No campaign" for empty CallVersion.campaign_id, "Unknown campaign" for unmatched IDs, names updating when campaigns are loaded later, "Unknown campaign" after a campaigns Replace drops an ID (FR-010b), and calls_by_campaign count and share (FR-017a), in services/analytics/tests/unit/test_campaign_labels.py
- [X] T044 [P] [US2] Write a failing independent-calculation test that reads sample-data/*.csv from the repository root, computes reference numbers with separate test code that imports nothing from the analytics package, and asserts all metrics (SC-002, latest mode) in services/analytics/tests/unit/test_sample_data_metrics.py
- [X] T045 [P] [US2] Write failing contract tests for GET `/metrics/summary?version_mode=latest` (has_data false when empty; 502 Problem when Ingestion is down) per contracts/analytics.openapi.yaml in services/analytics/tests/contract/test_metrics_summary.py
- [X] T046 [P] [US2] Write failing test that the gateway forwards GET `/api/metrics/summary` in services/gateway/tests/test_metrics_route.py
- [X] T047 [P] [US2] Write failing Vitest tests for the Dashboard page (renders each metric and chart from a mocked response; each rate, share and average shows a denominator caption such as "4,000 of 5,000 calls" (FR-022); duration labeled "Average call length (includes ring time)"; formats per FR-020b ($1,234.56, 80.0%, 5m 14s); no raw codes such as `not_qualified` in rendered text (FR-020); "Loading…" while fetching; empty-state "upload data" message; null values show their note; FR-020c "Try again" message on 502) in frontend/tests/DashboardPage.test.tsx

### Implementation for User Story 2

- [X] T048 [US2] Implement latest-version selection in services/analytics/src/analytics/metrics.py (depends on T041, T017)
- [X] T049 [US2] Implement all metrics, display-name labels (FR-020a), zero-day filling, zero-denominator notes and numerator/denominator/denominator-label fields (FR-022) per data-model.md "Derived metrics" in services/analytics/src/analytics/metrics.py (depends on T042, T048)
- [X] T050 [US2] Implement campaign label resolution at request time and calls_by_campaign (FR-017a) in services/analytics/src/analytics/metrics.py (depends on T043, T049)
- [X] T051 [US2] Implement GET `/metrics/summary` returning MetricsSummary in services/analytics/src/analytics/api.py (depends on T044, T045, T050)
- [X] T052 [US2] Add the gateway route GET `/api/metrics/summary` in services/gateway/src/gateway/routes.py (depends on T046, T019)
- [X] T053 [US2] Document the metrics endpoint and metric definitions in services/analytics/README.md and services/gateway/README.md, run `make openapi` and `make typegen`, and commit the generated files (depends on T051, T052, T023)
- [X] T054 [US2] Build the Dashboard page with Recharts (outcome breakdown, calls by day labeled UTC, calls by campaign) and a denominator caption under every rate, share and average (FR-022), FR-020b formats, the FR-017 duration label, "Loading…" and FR-020c "Try again" messages, rendering only gateway data, in frontend/src/pages/DashboardPage.tsx (depends on T047, T020, T053)

**Checkpoint**: User Stories 1 and 2 both work independently, with READMEs and OpenAPI specs updated (constitution Development Workflow gate)

---

## Phase 5: User Story 3 - Choose latest or all call versions (Priority: P3)

**Goal**: Marketer switches every dashboard number between "latest version of each call" and "all versions"; the active choice is always visible.

**Independent Test**: With sample data, total calls shows 5,000 in latest mode and 5,411 in all mode (quickstart #4, SC-003).

### Tests for User Story 3 ⚠️

- [X] T055 [P] [US3] Write failing unit tests that every metric uses all CallVersion rows when version_mode is `all`, and an independent-calculation test over sample-data/*.csv for all mode using separate test code that imports nothing from the analytics package (SC-002, SC-003), in services/analytics/tests/unit/test_metrics_all_versions.py
- [X] T056 [P] [US3] Write failing contract test for GET `/metrics/summary?version_mode=all` and for rejecting an invalid version_mode in services/analytics/tests/contract/test_metrics_version_mode.py
- [X] T057 [P] [US3] Write failing Vitest tests for the version toggle (dashboard opens in "latest version" mode; caption "All versions counts every update of a call, so one call can be counted more than once." shown next to the toggle; switching refetches with the chosen mode; active mode label always visible) in frontend/tests/VersionToggle.test.tsx

### Implementation for User Story 3

- [X] T058 [US3] Implement `all` version mode across all metrics in services/analytics/src/analytics/metrics.py (depends on T055, T049)
- [X] T059 [US3] Accept and validate version_mode in services/analytics/src/analytics/api.py (depends on T056, T051)
- [X] T060 [US3] Update services/analytics/README.md for version_mode, run `make openapi` and `make typegen`, and commit the generated files (depends on T059, T023)
- [X] T061 [US3] Build the version toggle component (default "latest version", with the FR-018 caption) and wire it into the Dashboard page in frontend/src/components/VersionToggle.tsx and frontend/src/pages/DashboardPage.tsx (depends on T057, T054, T060)

**Checkpoint**: User Stories 1–3 work independently, with READMEs and OpenAPI specs updated (constitution Development Workflow gate)

---

## Phase 6: User Story 4 - View a call's history (Priority: P4)

**Goal**: Marketer enters a call ID and sees every version in update-time order with changed fields highlighted.

**Independent Test**: Open call `c_000113`; two versions are shown and the outcome is highlighted as changed from empty to qualified_lead (quickstart #6).

### Tests for User Story 4 ⚠️

- [X] T062 [P] [US4] Write failing unit tests for history ordering by CallVersion.updated_at, changed_fields as display names of fields whose stored value differs between consecutive versions (empty for the first, FR-019), and display names for campaign/location ("No campaign", "Unknown campaign", "Unknown location"), in services/analytics/tests/unit/test_history.py
- [X] T063 [P] [US4] Write failing contract tests for GET `/calls/{call_id}/history` (200 CallHistory; 404 Problem for unknown ID) per contracts/analytics.openapi.yaml in services/analytics/tests/contract/test_call_history.py
- [X] T064 [P] [US4] Write failing test that the gateway forwards GET `/api/calls/{call_id}/history` in services/gateway/tests/test_history_route.py
- [X] T065 [P] [US4] Write failing Vitest tests for the Call History page (call ID input, "Loading…" while fetching, versions listed in order, changed fields highlighted from changed_fields, plain-language not-found message, FR-020c "Try again" message on 502) in frontend/tests/CallHistoryPage.test.tsx

### Implementation for User Story 4

- [X] T066 [US4] Implement history building and changed-field detection in services/analytics/src/analytics/history.py (depends on T062, T017)
- [X] T067 [US4] Implement GET `/calls/{call_id}/history` in services/analytics/src/analytics/api.py (depends on T063, T066)
- [X] T068 [US4] Add the gateway route GET `/api/calls/{call_id}/history` in services/gateway/src/gateway/routes.py (depends on T064, T019)
- [X] T069 [US4] Document the call history endpoint in services/analytics/README.md and services/gateway/README.md, run `make openapi` and `make typegen`, and commit the generated files (depends on T067, T068, T023)
- [X] T070 [US4] Build the Call History page rendering only gateway data in frontend/src/pages/CallHistoryPage.tsx (depends on T065, T020, T069)

**Checkpoint**: All user stories are independently functional, with READMEs and OpenAPI specs updated (constitution Development Workflow gate)

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Improvements that affect multiple user stories

- [X] T071 [P] Write a test that merges the same calls file twice and asserts stored call versions are unchanged and the second summary reports all rows as ignored repeats (SC-007; unchanged dashboard numbers are checked in quickstart #5) in services/ingestion/tests/contract/test_repeat_merge.py
- [X] T072 Re-run `make openapi` and `make typegen` and confirm services/*/openapi.json and frontend/src/api/types.ts have no uncommitted changes (final sync check)
- [X] T073 [P] Final review of services/ingestion/README.md for completeness (purpose, run, config env vars, endpoints, data owned)
- [X] T074 [P] Final review of services/analytics/README.md for completeness (purpose, run, config env vars, endpoints, metric definitions link)
- [X] T075 [P] Final review of services/gateway/README.md for completeness (purpose, run, config env vars, route map)
- [X] T076 [P] Final review of frontend/README.md for completeness (purpose, run, typegen, tests)
- [X] T077 Write root README.md with setup steps, the one run command (`./run.sh` / `make dev`), test command and architecture overview
- [X] T078 Audit every Python module/class/function for Google-style docstrings and every TypeScript function/component for TSDoc across services/ and frontend/src/
- [X] T079 Review all user-facing labels, errors and notes for plain language (FR-020) across services/ and frontend/src/
- [ ] T080 Run every scenario in specs/001-call-data-dashboard/quickstart.md and record results in specs/001-call-data-dashboard/quickstart.md

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies
- **Foundational (Phase 2)**: Depends on Setup; blocks all user stories
- **US1 (Phase 3)**: Depends on Foundational
- **US2 (Phase 4)**: Depends on Foundational; needs data in Ingestion (tests use fixtures, so it does not depend on US1 code)
- **US3 (Phase 5)**: Depends on US2 (extends metrics and the Dashboard page)
- **US4 (Phase 6)**: Depends on Foundational only
- **Polish (Phase 7)**: Depends on all user stories

### Within Each User Story

- Tests MUST be written and FAIL before implementation (Constitution III)
- Validation/models before store, store before endpoints, endpoints before gateway routes, gateway routes before UI wiring

### Parallel Opportunities

- T002–T005 and T008 in Setup
- All test tasks marked [P] within a phase
- US1, US2 and US4 can proceed in parallel after Foundational; US3 follows US2

---

## Parallel Example: User Story 1

```bash
# Write all US1 tests together (all fail first):
T024 test_validation_columns.py
T025 test_validation_calls.py
T026 test_validation_reference.py
T027 test_store_load_modes.py
T028 test_unknown_references.py
T029 test_uploads.py (contract)
T030 test_upload_route.py (gateway)
T031 UploadPage.test.tsx
```

## Parallel Example: User Story 2

```bash
T041 test_versions.py
T042 test_metrics.py
T043 test_campaign_labels.py
T044 test_sample_data_metrics.py
T045 test_metrics_summary.py
T046 test_metrics_route.py
T047 DashboardPage.test.tsx
```

## Parallel Example: User Story 4

```bash
T062 test_history.py
T063 test_call_history.py
T064 test_history_route.py
T065 CallHistoryPage.test.tsx
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational
3. Complete Phase 3: User Story 1
4. **STOP and VALIDATE**: upload the sample data and check the summary (quickstart #2, #5, #7, #8)

### Incremental Delivery

1. Setup + Foundational → services start with `./run.sh`
2. US1 → upload works (MVP)
3. US2 → core dashboard
4. US3 → latest/all toggle
5. US4 → call history
6. Polish → READMEs, OpenAPI, docs audit, quickstart run

---

## Notes

- [P] tasks = different files, no dependencies
- [Story] label maps task to specific user story for traceability
- Commit after each task or logical group
- Stop at any checkpoint to validate the story independently
- Never commit secrets; `.env` is gitignored

## Phase 8: Convergence

- [X] T081 Show the version caption "All versions counts every update of a call, so one call can be counted more than once." as visible text next to the version toggle in frontend/src/components/VersionToggle.tsx (today it is only a hover tooltip on the "i" mark plus screen-reader text), or record the owner's compact-switch decision in FR-018 and US3/AC3; then update quickstart.md result #4, which still cites the removed "Showing: all versions" line, per FR-018, US3/AC3 (contradicts)
- [X] T082 Drop validation warnings for call rows that load_upload ignores as exact repeats in services/ingestion/src/ingestion/store.py, so a re-merged file does not list "booked call has no revenue" for a row that was not loaded; add a unit test, per FR-005, FR-007a (partial)
- [X] T083 Either remove raw column names ("Duration (column duration_seconds)") and repeated raw IDs from row-level upload messages in services/ingestion/src/ingestion/validation.py, or record the owner's "plain label + column" and repeated-ID exceptions in FR-020, per FR-020 (contradicts)
- [X] T084 Show the agent's display name (with a plain fallback) in the Call history "Agent" field instead of the raw agent ID (services/analytics/src/analytics/history.py), or record agent IDs as an allowed exception in FR-020, per FR-020 (contradicts)
- [X] T085 Add a TSDoc comment to the load callback in frontend/src/pages/DashboardPage.tsx, per Constitution IV, plan: TSDoc on all TS functions (partial)

## Phase 9: Owner request (2026-12-30)

- [X] T086 [US3] Add booking_rate (booked ÷ answered calls, with confidence) to MetricsSummary in services/analytics/src/analytics/models.py and compute_summary in services/analytics/src/analytics/metrics.py, with unit, sample-reference and contract tests, per FR-012a and data-model.md MetricsSummary.booking_rate
- [X] T087 [US3] Show a "Booking rate" tile right after "Answer rate" in frontend/src/pages/DashboardPage.tsx with the "N of M answered calls" caption, the badge and the empty note; regenerate the OpenAPI files and frontend/src/api/types.ts; add Dashboard page tests, per FR-012a
- [X] T088 Add the Dashboard booking rate to the AI takeaway figures ("Booking rate (of answered calls)") in services/ai/src/ai/takeaways.py so takeaways can cite it and the figure check accepts it, per spec 4 FR-314 and FR-316, and FR-012a
- [X] T089 Rename the unclear tabs and their page titles (Spend → Campaign spend, Paths → Call steps, Scoring → Call quality, Call history → Find a call) in frontend/src/App.tsx and the four page files, with the tab-order tests updated, per FR-019, spec 2 FR-101 and spec 3 FR-231
- [X] T090 Remove the "Count calls by" switch from every page (frontend/src/components/VersionToggle.tsx deleted; useVersionedView replaced by frontend/src/components/useLatestView.ts; Dashboard, Ask, Campaign spend, Agents, Call steps and Call quality always ask for latest; Ask re-runs an "every version" reading for latest with a note), with the toggle tests replaced, per FR-018, spec 2 FR-119, spec 3 FR-230 and spec 4 FR-302/FR-305
- [X] T091 [US1] Count each call on its location's local date: new services/analytics/src/analytics/local_time.py used by the calls-per-day chart (metrics.py), the spend period (spend.py) and Ask date filters and day/week groups (query.py); dashboard fetches locations; chart and column labelled "location time" in frontend/src/pages/DashboardPage.tsx; tests in services/analytics/tests/unit/test_local_time.py and the sample-data references, per FR-016
- [X] T092 [US2] Open the app on the Dashboard instead of Upload data in frontend/src/App.tsx, with frontend/tests/App.test.tsx, per FR-019a
