# Quickstart: Spend and Non-Lead View

Validation guide proving spec 2 works end-to-end. Contracts: [contracts/](./contracts/).
Rules: [data-model.md](./data-model.md). Prerequisites, run and test commands are the same as
[spec 1's quickstart](../001-call-data-dashboard/quickstart.md): `./run.sh` (or `make dev`),
`make test`, `./stop.sh`. No API key needed (FR-122).

## Setup

Start the app and upload `sample-data/locations.csv`, `campaigns.csv` and `calls.csv` with
"Replace". Then open the **Spend** page from the navigation.

## Validation scenarios

Reference figures were computed from `sample-data/` on 2026-12-29.

| # | Scenario | Expected |
|---|----------|----------|
| 1 | Open Spend page (latest version) | Period "Sep 1, 2026 – Oct 30, 2026, 60 days"; total spend $85,800.00 (SC-101) |
| 2 | Campaign "Search - Brand Terms" row | Spend $9,000.00; 634 calls; non-lead share 33.6% — 213 of 634 calls; tagged "Above average non-leads" (all calls 32.4%) |
| 3 | "Website - Organic" and "Direct - Listed Number" rows | Spend $0.00; cost numbers "—" with "No budget"; at bottom of table |
| 4 | "No campaign" row | Calls 144; spend "—" with "No campaign"; non-lead share shown |
| 5 | Totals line | Calls 3,701 (paid only); return on spend "$3.41 per $1"; non-lead share "All calls 32.4% — 1,620 of 5,000 calls"; caption "Totals include paid campaigns only." |
| 6 | Totals spend on non-leads | $29,938.22 (latest) |
| 7 | Chart above campaign table | One bar per campaign with spend > 0 (10 bars), each split into "Spend on non-leads" and "Other spend", in table order |
| 8 | Channel table | Calls sum to 5,000; "Paid search" spend = $58,800.00 (cmp_01, 02, 03, 12) |
| 9 | Location table | Caption about estimated spend; location spend sums to $85,800.00 within $0.01 |
| 10 | Switch to "All versions" | Calls 5,411; spend unchanged $85,800.00; spend on non-leads $28,303.57; caption shown |
| 11 | Stop Ingestion (`kill` its process), reload page | "The dashboard can't reach the data right now. Please try again in a minute." + "Try again" |
| 12 | Replace calls with a file holding one valid row (re-upload the sample afterwards) | Period is that single day (1 day); spend = one day's budget per campaign. The no-calls empty state is covered by contract tests (a header-only upload is rejected, so it cannot be reached through the UI after data is loaded) |
| 13 | Timed load (browser dev tools) | Numbers and chart visible within 2 seconds after opening and after toggling (SC-107) |
| 14 | Answer "highest cost per lead?" and "spend on non-leads?" unaided | Within 1 minute of opening (SC-105; needs a person) |

## Automated checks

- `make test` passes, including Analytics `tests/unit/test_spend.py`, contract test for
  `/metrics/spend`, the independent reference check (SC-102), the gateway route test, and Vitest
  `SpendPage` tests.
- `make openapi && make typegen` produce no diff after implementation.
