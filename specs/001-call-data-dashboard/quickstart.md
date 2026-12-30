# Quickstart: Call Data Upload, Cleaning and Core Dashboard

Validation guide proving Spec 1 works end-to-end. Contracts: [contracts/](./contracts/).
Data rules: [data-model.md](./data-model.md).

## Prerequisites

- Python 3.11 and `uv`
- Node.js (with npm)
- Sample data in `sample-data/` (calls.csv, campaigns.csv, locations.csv)
- No API key needed: nothing in this spec uses AI (FR-021)

## Run

```bash
./run.sh        # or: make dev
```

Installs dependencies (`uv sync` per service, `npm install` in frontend), then starts ingestion
(8001), analytics (8002), gateway (8000) and the UI (5173).
Open http://localhost:5173.

## Automated tests

```bash
make test       # pytest in each service + Vitest in frontend
```

## Validation scenarios

| # | Steps | Expected result | Covers |
|---|-------|-----------------|--------|
| 1 | Open the UI with no data loaded | Plain-language "upload data" message | Story 2 sc. 5 |
| 2 | Upload locations, campaigns, then calls, each with "Replace" | Summary: 8 locations, 12 campaigns, 5,411 call rows loaded; 0 skipped | SC-001 |
| 3 | View dashboard (opens in "Latest version") | Total calls 5,000; booking rate 30.5% ("1,204 of 3,945 answered calls"); all metrics shown, each rate/average with a denominator caption; outcome breakdown includes "Unknown / not yet classified"; "No campaign" group present | SC-003, FR-012–FR-017, FR-012a |
| 4 | Switch to "All versions" | Total calls 5,411; active mode visible | SC-003, FR-018 |
| 5 | Upload calls.csv again with "Merge" | 0 rows loaded, 5,411 ignored as repeats; dashboard numbers unchanged | SC-007 |
| 6 | Open call `c_000113` | Versions in update-time order; outcome highlighted as changed | FR-019 |
| 7 | Upload a calls file with a bad outcome value and a negative duration | Valid rows load; each bad row listed with row number and reason | FR-007, SC-004 |
| 8 | Upload a calls file missing the `outcome` column | Rejected with message naming the missing column | FR-006 |
| 9 | Replace all data with calls only, then upload campaigns | Calls first show "Unknown campaign" with warnings; after campaigns upload, real names appear without re-uploading calls | FR-010a, FR-010b |
| 10 | Compare dashboard numbers to an independent calculation (test fixture) | All numbers match in both modes | SC-002 |
| 11 | Time a first-time user from opening the UI to seeing the dashboard | Under 5 minutes | SC-005 |

## Results (2026-12-28)

Run against the live services (ingestion, analytics and gateway on spare ports, with a fresh
database) using the sample data, through the gateway API. The UI side of each scenario is covered
by the Vitest page tests (mocked gateway responses); the screens were not clicked through by hand
in a browser for this run.

| # | Result | Observed |
|---|--------|----------|
| 1 | Pass | `has_data: false` with no data loaded; the Dashboard page shows "No call data yet. Upload your files on the Upload data page." (Vitest) |
| 2 | Pass | Replace uploads: 8 locations, 12 campaigns, 5,411 call rows loaded; 0 skipped, 0 warnings |
| 3 | Pass | Latest mode: 5,000 calls; every rate and average has a denominator; "Unknown / not yet classified" = 41; "No campaign" = 144 |
| 4 | Pass | All versions: 5,411 calls, `version_mode: all`; the active choice is the selected segment of the "Count calls by" switch (the "Showing: all versions" line was replaced by the compact switch; FR-018 updated 2026-12-29) (Vitest) |
| 5 | Pass | Merge of calls.csv again: 0 loaded, 5,411 ignored as repeats; dashboard summary byte-for-byte unchanged |
| 6 | Pass | `c_000113`: 2 versions in update-time order (2026-09-08, 2026-09-10); second lists `Outcome` as changed (Unknown / not yet classified → Qualified lead) |
| 7 | Pass | 3-row file: 1 loaded, 2 skipped — line 3 "Outcome (column outcome) 'converted' is not allowed …", line 4 "Duration (column duration_seconds) must be zero or more." |
| 8 | Pass | 422: "The calls file is missing required columns: outcome." with `details.missing_columns = ["outcome"]` |
| 9 | Pass | Locations + calls only: 5,250 unknown-campaign warnings; dashboard shows "Unknown campaign" 4,856 and "No campaign" 144. After uploading campaigns: 13 groups with real names, no "Unknown campaign" left, calls not re-uploaded |
| 10 | Pass | `make test`: independent sample-data checks pass in both modes (analytics `test_sample_data_metrics.py`, `test_metrics_all_versions.py`); all suites green (ingestion 99, analytics 68, gateway 16, frontend 33) |
| 11 | Not run | Needs a first-time user to be timed in a browser; cannot be done by an automated run |

Note: the spec's example dates for `c_000113` (Oct 14 / Oct 16) differ from the sample data
(Sep 8 / Sep 10); the times of day and the outcome change match.
