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
| 1 | Open Spend page (latest version) | Period "Aug 31, 2026 – Oct 29, 2026, 60 days" (local dates); total spend $85,800.00 (SC-101) |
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

## Results (2026-12-29)

Run against the live app (`./run.sh`) with the sample data uploaded with "Replace", through the
gateway API (`GET /api/metrics/spend`). The UI side of each scenario (formatting, tag, chart,
captions, toggle, error and empty states) is covered by the Vitest `SpendPage` tests with mocked
gateway responses; the screens were not clicked through by hand in a browser for this run.

| # | Result | Observed |
|---|--------|----------|
| 1 | Pass | Period 2026-09-01 – 2026-10-30, 60 days; total spend 85,800.00 |
| 2 | Pass | "Search - Brand Terms": spend 9,000.00; 634 calls; non-lead share 213 / 634 (33.6%); `above_average_non_leads: true` (all calls 0.324) |
| 3 | Pass | "Direct - Listed Number" and "Website - Organic": kind `no_budget`, spend 0.00, cost cells empty with note "No budget"; last rows of the table with "No campaign" between them (sorted by name) |
| 4 | Pass | "No campaign": 144 calls, spend empty with note "No campaign", non-lead share 41 / 144 |
| 5 | Pass | Totals: 3,701 calls; return on spend 292,529 / 85,800 = 3.41; all-calls share 1,620 / 5,000; caption "Totals include paid campaigns only." |
| 6 | Pass | Totals spend on non-leads 29,938.22 |
| 7 | Pass | 10 chart bars, in table order (first "Search - Core Services") |
| 8 | Pass | Channel calls sum to 5,000; "Paid search" spend 58,800.00; Direct and Organic 0.00 |
| 9 | Pass | Location spend sums to 85,800.00; estimate caption present |
| 10 | Pass | All versions: table calls sum to 5,411 (paid-only totals 4,004); spend 85,800.00; spend on non-leads 28,303.57; caption present |
| 11 | Pass | Ingestion stopped: 502 "The dashboard can't reach the data right now. Please try again in a minute." with `details.service = "Ingestion"`; "Try again" button covered by Vitest |
| 12 | Pass | One-row calls file: period 2026-09-01 – 2026-09-01, 1 day; total spend 1,430.00 (one day of every budget); sample re-uploaded afterwards (60 days, 85,800.00) |
| 13 | Partly run | API response 0.16–0.17 s in both modes (`make test` perf check: 0.04 s for the view); time to visible numbers and chart in a browser still needs a person |
| 14 | Not run | Needs a person answering unaided in a browser; cannot be done by an automated run |
