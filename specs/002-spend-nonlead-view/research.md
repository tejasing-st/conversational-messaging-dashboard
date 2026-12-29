# Research: Spend and Non-Lead View

Decisions made by the project owner in the `/speckit-plan` interview on 2026-12-29, or carried
over unchanged from spec 1 ([../001-call-data-dashboard/research.md](../001-call-data-dashboard/research.md))
and the constitution (v1.0.0). No open NEEDS CLARIFICATION items remain.

## Which service computes spend

- **Decision**: The existing Analytics service, in a new module `spend.py`.
- **Rationale**: Analytics already reads call versions, campaigns and locations from Ingestion
  and owns metric logic (latest-version selection, campaign labels). Spend needs exactly that
  data and those rules. No new process to run or stop.
- **Alternatives considered**: A fourth "Spend" service on port 8003 (cleaner split by feature,
  but must re-implement latest-version and label logic because services may not import each
  other, and adds a process to `run.sh` / `stop.sh`).

## API shape

- **Decision**: One endpoint, `GET /metrics/spend?version_mode=latest|all`, returning the period,
  totals, campaign/channel/location rows and chart bars in one response. Exposed by the gateway
  as `GET /api/metrics/spend`.
- **Rationale**: One request per page load or toggle switch; one fetch from Ingestion; easiest way
  to meet the 2-second target (SC-107).
- **Alternatives considered**: One endpoint per table (three requests, each recomputing latest
  versions and the period).

## Display text split between service and UI

- **Decision**: Same split as spec 1's summary. Analytics sends raw numbers, row labels (campaign,
  channel display and location names), plain-language notes for "—" values, the "Above average
  non-leads" flag, and captions. The UI only formats money and percentages with the existing
  `format.ts` helpers and draws the chart from the raw numbers.
- **Rationale**: Keeps business rules (what counts as a lead, when a value is "—", which rows are
  tagged) in the service, per Principle II, and stays consistent with the dashboard.
- **Alternatives considered**: Fully formatted strings from Analytics (the chart needs raw numbers
  anyway, so both would be sent).

## Spend and the period

- **Decision**: Period = earliest to latest `started_at` UTC date across the call versions of the
  selected mode, both days counted. Campaign spend = `daily_budget_usd × period_days`, for every
  loaded campaign, including campaigns with no calls (FR-104a).
- **Rationale**: Owner decisions in spec 2 Clarifications.
- **Alternatives considered**: Days with calls per campaign; a date-range picker (both rejected
  in the spec interview).

## Precision

- **Decision**: All arithmetic in Python floats at full precision; nothing rounded in Analytics.
  The UI rounds only when showing (FR-120a). Tests compare with a tolerance under $0.01.
- **Rationale**: Owner decision (clarify). Money values are at most ~$100k with cents, well within
  float precision for this purpose; `Decimal` would add conversion work for no visible gain.
- **Alternatives considered**: `Decimal` throughout; round splits and push leftover cents to the
  largest location.

## Chart

- **Decision**: Recharts stacked bar chart (already used on the dashboard), fixed size like the
  dashboard charts, bars in campaign-table order.
- **Rationale**: Reuses existing dependency and test approach.
- **Alternatives considered**: None needed.

## Performance

- **Decision**: No cache. Each request fetches all data from Ingestion and computes in one pass
  per table.
- **Rationale**: Dashboard requests over the same ~5,400 rows already answer well under 2 seconds
  locally; spend adds only grouping work. Scale is out of scope per the brief.
- **Alternatives considered**: Caching keyed on upload time (more moving parts for no benefit at
  this size).

## Testing

- **Decision**: Test-first, as in spec 1: unit tests for `spend.py` rules, contract tests for the
  endpoint, gateway route test, Vitest for the page. An independent reference calculation in
  `services/analytics/tests/spend_reference.py` (no imports from `analytics`) checks every
  sample-data number in both modes (SC-102).
- **Rationale**: Constitution Principle III and SC-102.
