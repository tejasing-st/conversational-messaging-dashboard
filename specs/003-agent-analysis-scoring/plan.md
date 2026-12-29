# Implementation Plan: Agent Analysis and Scoring

**Branch**: `003-agent-analysis-scoring` | **Date**: 2026-12-29 | **Spec**: [spec.md](./spec.md)

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

Three new pages (Agents, Paths, Scoring) and High/Medium/Low confidence badges on every rate.
Two new upload types extend the mock data: `conversations` (ordered steps, objection flag,
short transcript) and `agents` (human/ai). Ingestion stores them; Analytics computes agent
summaries, paths, step lift, rule bands, the judge sample and all confidence levels behind one
endpoint per page. A new fourth service, **AI** (port 8003, own SQLite), is the only holder of
the Claude key (read from `.env`): it runs the optional AI judge on 100 sampled calls, the
one-off transcript rewrite, keeps the judge cache and the AI cost log, and enforces the $15
judge limit and $250 project cap. The gateway forwards everything; the thin UI formats and
draws. The judge agreement rate is computed in Analytics from the AI service's verdicts, so
one confidence rule covers every rate. Decisions: [research.md](./research.md).

## Technical Context

**Language/Version**: Python 3.11 (services, scripts); TypeScript 5.9 (UI)

**Primary Dependencies**: FastAPI, uv, httpx, Pydantic (services); new: `anthropic` Python SDK
(AI service only); React 19, Vite, Recharts, openapi-typescript (UI)

**Storage**: SQLite: Ingestion gains `conversations` and `agents` tables; new AI service DB
(`cost_log`, `judge_results`). Analytics stays stateless

**Testing**: pytest (services), Vitest (UI); test-first; independent reference calculation
for SC-201; AI service tested with a fake model client (no real model calls in tests)

**Target Platform**: Local machine (macOS/Linux), modern browser

**Project Type**: Web application: microservices backend + thin SPA (existing), plus one new
service

**Performance Goals**: New pages within 2 s on sample data (SC-206); judge run of 100 calls
within 3 min, repeat within 2 s (SC-205)

**Constraints**: One run command; no Docker; core views work without AI (FR-223); key only from
`.env`/environment, never logged (FR-224); every AI call logged and guarded (FR-222);
full-precision math, rounding in UI; existing Dashboard/Spend numbers unchanged (FR-228)

**Scale/Scope**: ~5,400 call rows, ~4,300 conversations, 32 agents; 3 pages, 4 Analytics
endpoints, 5 AI endpoints, 5 gateway routes, 2 upload types, 2 scripts

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | How this plan complies | Status |
|-----------|------------------------|--------|
| I. Microservice Architecture | New AI service owns its SQLite and the key; Ingestion owns uploaded data; Analytics reads over REST; AI service reads Analytics and Ingestion over REST; no shared DB or cross-service imports | Pass |
| II. Thin Frontend | UI calls only the gateway; bands, paths, rates, confidence and agreement computed in services; UI formats and draws; types generated from OpenAPI; UI never calls the model | Pass |
| III. Test-First | Tests written and failing first for every module; reference check; fake model client | Pass |
| IV. Fully Documented Code | Docstrings/TSDoc everywhere; new AI service README and OpenAPI; updated READMEs and OpenAPI for the others | Pass |
| V. AI Governance | Core views need no AI (FR-223); every call logged with model, purpose, tokens, cost; hard guard blocks calls that would pass $250 (and $15 for the judge); costlier model (Sonnet) justified in writing (owner decision, research R7) | Pass |
| VI. Data Integrity | Non-leads and unanswered calls kept in every count (FR-232); every rate states its denominator; messy rows (unknown step, bad flag, orphan call, untyped agent, no conversation) handled and tested | Pass |
| VII. Marketer-Friendly Output | Plain labels, rule explanation, badge reasons, display names | Pass |
| VIII. Secrets Hygiene | Key only in gitignored `.env` / environment; never logged, returned or committed; `.env.example` with empty value | Pass |
| Tech constraints | Python/FastAPI, React+TS (Vite), SQLite, REST, plain scripts | Pass |

Post-design re-check (after Phase 1): Pass, no changes. Complexity Tracking: one new service,
justified below.

## Project Structure

### Documentation (this feature)

```text
specs/003-agent-analysis-scoring/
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
│   ├── src/ingestion/models.py       ~ FileType conversations/agents; Conversation, Agent
│   ├── src/ingestion/validation.py   ~ rules for the two files
│   ├── src/ingestion/store.py        ~ tables, merge/replace, reads
│   ├── src/ingestion/api.py          ~ GET /conversations, GET /agents
│   ├── tests/                        ~ upload and validation tests
│   └── README.md, openapi.json       ~
├── analytics/
│   ├── src/analytics/confidence.py   + level + reason (FR-225-227)
│   ├── src/analytics/scoring.py      + required key steps, rule bands, judge sample
│   ├── src/analytics/paths.py        + paths, grouping, step lift
│   ├── src/analytics/agents.py       + agent groups and rows
│   ├── src/analytics/metrics.py      ~ add confidence to summary rates
│   ├── src/analytics/spend.py        ~ add confidence to spend figures
│   ├── src/analytics/models.py       ~ Confidence + new view models
│   ├── src/analytics/ingestion_client.py ~ conversations, agents
│   ├── src/analytics/ai_client.py    + reads AI /ai/judge-summary
│   ├── src/analytics/api.py          ~ 4 new routes
│   ├── tests/agents_reference.py     + independent reference (no analytics imports)
│   ├── tests/unit/…, tests/contract/… +
│   └── README.md, openapi.json       ~
├── ai/                               + new service
│   ├── pyproject.toml                + fastapi, httpx, anthropic
│   ├── src/ai/main.py, api.py        + routes
│   ├── src/ai/config.py              + settings; loads .env when ANTHROPIC_API_KEY unset
│   ├── src/ai/store.py               + SQLite cost_log, judge_results
│   ├── src/ai/budget.py              + reservations, $15 and $250 guards
│   ├── src/ai/model_client.py        + thin wrapper over the SDK (fake in tests)
│   ├── src/ai/judge.py, rewrite.py   + prompts, structured output, run logic
│   ├── src/ai/clients.py             + Analytics and Ingestion REST clients
│   ├── tests/                        +
│   └── README.md, openapi.json       +
└── gateway/
    ├── src/gateway/routes.py         ~ 5 routes; AI backend URL
    ├── tests/                        ~
    └── README.md, openapi.json       ~

frontend/
├── src/App.tsx                       ~ Agents, Paths, Scoring nav after Spend
├── src/components/ConfidenceBadge.tsx + badge with reason
├── src/pages/AgentsPage.tsx, PathsPage.tsx, ScoringPage.tsx  +
├── src/pages/DashboardPage.tsx, SpendPage.tsx  ~ badges
├── src/pages/UploadPage.tsx          ~ two new file types
├── src/api/client.ts, types.ts       ~
└── tests/                            + page and badge tests

scripts/
├── generate_conversations.py         + seeded sample conversations
├── rewrite_transcripts.py            + one-off AI rewrite via AI service
└── export_openapi.py                 ~ ROUTE_MAP for new routes; ai service
sample-data/agents.csv, conversations.csv  +
run.sh, stop.sh                       ~ load .env; start/stop AI service on 8003
Makefile                              ~ test/openapi include ai
.env.example                          ~ ANTHROPIC_API_KEY= (empty)
README.md                             ~ new pages, AI service, key setup
```

**Structure Decision**: Keep the `services/<name>/` + `frontend/` layout; add `services/ai/`
as a peer of the other three, started by `run.sh` like them.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|--------------------------------------|
| A fourth service (AI) | Holds the key, AI spend log, judge cache and budget guards in one place (owner decision) | Putting it in Analytics breaks its statelessness and puts a secret next to metric code; in Ingestion it mixes uploads with AI spend |
