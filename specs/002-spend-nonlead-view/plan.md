# Implementation Plan: Spend and Non-Lead View

**Branch**: `002-spend-nonlead-view` | **Date**: 2026-12-29 | **Spec**: [spec.md](./spec.md)

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

A new Spend page shows estimated spend (daily budget × days in the data) per campaign, channel
and location, with cost per call, lead and booking, return on spend, non-lead share and spend on
non-leads. It also has a stacked bar chart, an "Above average non-leads" tag and the existing
latest/all-versions toggle. The existing Analytics service computes everything in a new
`spend.py` module behind one endpoint, `GET /metrics/spend`. The gateway forwards it as
`/api/metrics/spend`, and the thin UI only formats and draws it. There is no new stored data and
no new service. Decisions: [research.md](./research.md).

## Technical Context

**Language/Version**: Python 3.11 (services); TypeScript 5.9 (UI)

**Primary Dependencies**: FastAPI, uv, httpx (services); React 19, Vite, Recharts, openapi-typescript (UI); no new dependencies

**Storage**: SQLite owned by Ingestion; unchanged. Analytics stays stateless

**Testing**: pytest (services), Vitest (UI); test-first (TDD); independent reference calculation for SC-102

**Target Platform**: Local machine (macOS/Linux), modern browser

**Project Type**: Web application: microservices backend + thin SPA frontend (existing)

**Performance Goals**: Spend page numbers and chart within 2 seconds for sample data, on load and toggle (SC-107)

**Constraints**: One run command (`./run.sh`), no Docker, no paid services, no AI (FR-122); 10 s read timeout; full-precision math, rounding only in UI (FR-120a)

**Scale/Scope**: ~5,400 call rows, 12 campaigns, 8 locations, 6 channels; 1 new page, 1 new endpoint

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | How this plan complies | Status |
|-----------|------------------------|--------|
| I. Microservice Architecture | Spend logic lives in Analytics, which reads Ingestion over REST; no shared DB, no cross-service imports; no new service | Pass |
| II. Thin Frontend | UI calls only the gateway; all spend, cost, share, tag and "—" rules computed in Analytics; UI formats $/% and draws the chart; types regenerated from OpenAPI | Pass |
| III. Test-First | Unit, contract, gateway and Vitest tests written and failing first; independent reference check (SC-102) | Pass |
| IV. Fully Documented Code | Docstrings/TSDoc on all new code; Analytics, gateway and frontend READMEs and OpenAPI updated | Pass |
| V. AI Governance | No AI in this spec (FR-122) | Pass (N/A) |
| VI. Data Integrity | Non-leads kept in every count (FR-113, SC-104); every share and cost states its denominator (FR-120); messy cases (no/unknown campaign, $0 budget, no-call campaign) have explicit row kinds and tests | Pass |
| VII. Marketer-Friendly Output | Plain labels, notes, captions and tag; display names only (FR-121) | Pass |
| VIII. Secrets Hygiene | No secrets needed | Pass |
| Tech constraints | Python/FastAPI, React+TS (Vite), SQLite, REST, plain scripts | Pass |

Post-design re-check (after Phase 1): Pass, no changes. Complexity Tracking not needed.

## Project Structure

### Documentation (this feature)

```text
specs/002-spend-nonlead-view/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── analytics-spend.openapi.yaml
│   └── gateway.md
├── checklists/requirements.md
└── tasks.md             # created by /speckit-tasks
```

### Source Code (repository root)

New (+) and changed (~) files only; the rest is unchanged from spec 1.

```text
services/
├── analytics/
│   ├── README.md                 ~ document /metrics/spend
│   ├── openapi.json              ~ regenerated
│   ├── src/analytics/
│   │   ├── spend.py              + period, row kinds, tables, totals, chart, ordering
│   │   ├── models.py             ~ Figure, RowKind, SpendRow, SpendTotals, ChartBar, Period, SpendView
│   │   └── api.py                ~ GET /metrics/spend
│   └── tests/
│       ├── spend_reference.py    + independent reference calculation (no analytics imports)
│       ├── unit/test_spend.py    +
│       └── contract/test_spend_endpoint.py  +
└── gateway/
    ├── README.md                 ~
    ├── openapi.json              ~ regenerated
    ├── src/gateway/routes.py     ~ GET /api/metrics/spend (10 s)
    └── tests/                    ~ route test

frontend/
├── README.md                     ~
├── src/
│   ├── App.tsx                   ~ "Spend" nav link next to Dashboard
│   ├── api/types.ts              ~ regenerated
│   ├── api/client.ts             ~ getSpend(versionMode)
│   ├── format.ts                 ~ formatReturnOnSpend ("$3.41 per $1"), period text if needed
│   └── pages/SpendPage.tsx       + toggle, period, chart, three tables, totals
└── tests/SpendPage.test.tsx      +

scripts/export_openapi.py         ~ ROUTE_MAP gains /api/metrics/spend
README.md                         ~ mention Spend page
```

**Structure Decision**: Keep spec 1's layout (`services/<name>/` + `frontend/`). Spend is a new
module inside Analytics and a new page in the frontend; no new project or process.

## Complexity Tracking

Not needed: no constitution violations.
