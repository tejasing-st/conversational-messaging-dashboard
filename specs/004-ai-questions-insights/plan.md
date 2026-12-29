# Implementation Plan: Custom Questions, AI Spend Report and AI Insights

**Branch**: `004-ai-questions-insights` | **Date**: 2026-12-29 | **Spec**: [spec.md](./spec.md)

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

Two new pages (Ask a question, AI spend) and two AI buttons on existing pages (AI takeaways on
Dashboard, Spend, Agents, Paths and Scoring, opening a side panel; Summarise this call in Call
history). Analytics gains a stateless
**query engine**: `GET /query/options` (the allowed list, known names, data date range) and
`POST /query` (structured question in, rows with numerator, denominator and confidence out).
It reuses the existing metric code so answers match the other pages. The AI service turns
question text into a structured question with Claude, checks every name against the known
names, calls `POST /query` itself and returns the reading plus the answer in one response. The
reading panel's dropdowns call `POST /query` directly, with no AI. The AI service also writes
takeaways from figures it fetches from Analytics (never from the UI) and checks each cited
figure at the page's rounding. It writes call summaries from the transcript, steps, objection
flag, outcome, duration and agent type only. It serves the spend report as JSON and as
markdown. Saved readings, takeaways and summaries live in the AI service's SQLite, keyed by
Ingestion's new data state (latest upload ID) or by call version. Every call goes through the
existing cost log and $250 guard. Decisions: [research.md](./research.md).

## Technical Context

**Language/Version**: Python 3.11 (services, scripts); TypeScript 5.9 (UI)

**Primary Dependencies**: FastAPI, uv, httpx, Pydantic, `anthropic` SDK (AI service only, already
present); React 19, Vite, Recharts, openapi-typescript. No new dependencies

**Storage**: SQLite. AI service gains `saved_readings`, `takeaways`, `call_summaries` tables;
`cost_log.purpose` gains `question`, `insights`, `call_summary`. Ingestion: no schema change
(reads its `uploads` table for the data state). Analytics stays stateless

**Testing**: pytest (services), Vitest (UI); test-first; a fake model client for every AI test (no
real model calls); an independent reference check for query answers (SC-301); a 20-question
reading set run once by hand with a key (SC-301, paid, needs owner approval)

**Target Platform**: Local machine (macOS/Linux), modern browser

**Project Type**: Web application: four services and a thin SPA (existing). No new service

**Performance Goals**: Reading plus answer within 10 s (SC-302); dropdown answer within 2 s
(SC-302); AI spend page and export within 2 s (SC-303); call summary within 15 s (SC-305)

**Constraints**: Core views and dropdown questions work with no key (FR-305, FR-324); the model
never produces numbers (FR-303); key only from `.env` or the environment, never logged,
returned or exported (FR-326); every AI call logged and guarded by the $250 cap only (FR-321 to
FR-323); repeats on unchanged data cost $0.00 (SC-306); total spec 4 AI spend under $10 (SC-307)

**Scale/Scope**: About 5,400 call rows, 4,300 conversations, 32 agents. Adds 2 pages, 2 UI
buttons, 2 Analytics endpoints (plus 1 changed), 3 Ingestion endpoints, 5 AI endpoints, 7
gateway routes and 1 script

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | How this plan complies | Status |
|-----------|------------------------|--------|
| I. Microservice Architecture | Analytics computes answers from Ingestion data over REST; the AI service owns saved readings, takeaways, summaries and the cost log in its own SQLite; it reads Analytics and Ingestion over REST only; no shared DB, no cross-service imports | Pass |
| II. Thin Frontend | UI calls only the gateway. Readings, answers, takeaway checks and spend totals are computed in services. UI formats and draws. Types are generated from OpenAPI. UI never calls the model and never sends figures to the AI (the AI service fetches them) | Pass |
| III. Test-First | Failing tests first for the query engine, name matching, figure check, caches, report, routes and pages; reference check; fake model client | Pass |
| IV. Fully Documented Code | Docstrings and TSDoc everywhere; READMEs and OpenAPI updated for Analytics, Ingestion, AI and gateway | Pass |
| V. AI Governance | Core views and dropdowns need no AI. Every call is logged with model, purpose, tokens and cost. The $250 guard runs before every call. The costlier model (Sonnet 5.6) is justified in writing by owner decision (research R7) | Pass |
| VI. Data Integrity | Non-leads stay in every denominator. Every rate states its denominator. Unknown names are reported, not dropped. Empty matches, missing outcomes and unattributable spend are handled and tested | Pass |
| VII. Marketer-Friendly Output | Plain reading sentence, plain refusals, closest-name suggestions, AI-written labels, report in plain words | Pass |
| VIII. Secrets Hygiene | Key only in gitignored `.env` or the environment. It is never in logs, responses, the export or the repository. Report and responses are tested for its absence | Pass |
| Tech constraints | Python/FastAPI, React+TS (Vite), SQLite, REST, plain scripts | Pass |

Post-design re-check (after Phase 1): Pass, no changes. Complexity Tracking: none (no new
service, no new dependency).

## Project Structure

### Documentation (this feature)

```text
specs/004-ai-questions-insights/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── ingestion.md
│   ├── analytics.md
│   ├── ai.md
│   └── gateway.md
├── checklists/requirements.md
└── tasks.md             # created by /speckit-tasks
```

### Source Code (repository root)

New (+) and changed (~) files only.

```text
services/
├── ingestion/
│   ├── src/ingestion/store.py        ~ data_state(), call versions by ID, one conversation
│   ├── src/ingestion/models.py       ~ DataState
│   ├── src/ingestion/api.py          ~ GET /data-state, GET /call-versions?call_id=, GET /conversations/{call_id}
│   ├── tests/                        ~
│   └── README.md, openapi.json       ~
├── analytics/
│   ├── src/analytics/query.py        + allowed list, filters, grouping, metric engine, sort/top N
│   ├── src/analytics/query_models.py + StructuredQuestion, QueryAnswer, QueryOptions, QuestionGroup
│   ├── src/analytics/question_presets.py + Ask page ready-made questions (one-click and Browse list, FR-306a)
│   ├── src/analytics/history.py      ~ has_conversation on CallHistory
│   ├── src/analytics/api.py          ~ GET /query/options, POST /query
│   ├── tests/query_reference.py      + independent reference (no analytics imports)
│   ├── tests/unit/…, tests/contract/… +
│   └── README.md, openapi.json       ~
├── ai/
│   ├── src/ai/store.py               ~ saved_readings, takeaways, call_summaries tables (summaries keyed with a conversation fingerprint; an older call_summaries table is dropped once at start-up)
│   ├── src/ai/clients.py             ~ query options, query, data state, metrics, call input; page figures for takeaways use a 30 s timeout (other reads 10 s), since a large dataset can take longer than 10 s and the gateway gives AI features 60 s
│   ├── src/ai/feature_call.py        + shared cache → key → cap → reserve → call → log → save
│   ├── src/ai/questions.py           + prompt, structured reading, name check, cache
│   ├── src/ai/names.py               + closest-name matching
│   ├── src/ai/takeaways.py           + figure flattening, prompt, citation check, cache
│   ├── src/ai/summaries.py           + call input, prompt, cache
│   ├── src/ai/spend_report.py        + totals by purpose/model, markdown render
│   ├── src/ai/models.py              ~ new request/response models; purposes; AiStatus.cap_reached
│   ├── src/ai/api.py                 ~ 5 routes
│   ├── tests/                        + incl. question_set.json (20-question reading set)
│   └── README.md, openapi.json       ~
└── gateway/
    ├── src/gateway/routes.py         ~ 7 routes; keep Content-Disposition
    ├── tests/                        ~
    └── README.md, openapi.json       ~

frontend/
├── src/App.tsx                       ~ nav: Dashboard, Ask a question, Spend, Agents, Paths, Scoring, Call history, AI spend; "Upload data" on the right
├── src/pages/AskPage.tsx             + question box, reading panel, table, bar chart
├── src/pages/AiSpendPage.tsx         + totals, breakdowns, recent calls, Download report
├── src/components/AiTakeaways.tsx    + header "AI takeaways" button opening a right-hand side panel that writes takeaways on open (no inner button); cards with next step and cited figures; off text replaces the button with no key; at the cap saved takeaways load under the cap message
├── src/components/CallSummaryPanel.tsx + Summarise this call; at the cap the saved summary loads by itself; can't reach with Try again
├── src/components/AiLabel.tsx        + "AI-written" label
├── src/pages/DashboardPage.tsx, SpendPage.tsx, AgentsPage.tsx, PathsPage.tsx, ScoringPage.tsx  ~ AiTakeaways (Paths passes its agent filter)
├── src/pages/CallHistoryPage.tsx     ~ Summarise this call
├── src/format.ts                     ~ metric-kind formatting
├── src/api/client.ts, types.ts       ~ apiPost, regenerated types
└── tests/                            + page and component tests

scripts/
├── export_ai_spend.py                + writes docs/ai-spend.md from the AI service
├── check_question_set.py             + paid one-off SC-301 reading check via the AI service
├── ai_e2e.py                         + paid end-to-end harness for every spec 4 AI feature (upload, questions, takeaways, summaries, judge); runs only with owner approval; every call is logged and capped like the app's own
├── generate_synthetic.py             + synthetic dataset for ai_e2e.py (no real caller data)
└── export_openapi.py                 ~ ROUTE_MAP for new routes
docs/ai-spend.md                      + written by the script
Makefile                              ~ ai-spend target
README.md, CHANGELOG.md               ~ new pages, buttons, command
```

**Structure Decision**: Keep the four services and the `frontend/` layout. The query engine goes
in Analytics because it owns every metric definition. The AI work and its caches go in the AI
service because it holds the key and the cost log.

## Complexity Tracking

No violations. No new service or dependency.
