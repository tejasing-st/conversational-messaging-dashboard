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
| 3 | View dashboard (opens in "Latest version") | Total calls 5,000; all metrics shown, each rate/average with a denominator caption; outcome breakdown includes "Unknown / not yet classified"; "No campaign" group present | SC-003, FR-012–FR-017 |
| 4 | Switch to "All versions" | Total calls 5,411; active mode visible | SC-003, FR-018 |
| 5 | Upload calls.csv again with "Merge" | 0 rows loaded, 5,411 ignored as repeats; dashboard numbers unchanged | SC-007 |
| 6 | Open call `c_000113` | Versions in update-time order; outcome highlighted as changed | FR-019 |
| 7 | Upload a calls file with a bad outcome value and a negative duration | Valid rows load; each bad row listed with row number and reason | FR-007, SC-004 |
| 8 | Upload a calls file missing the `outcome` column | Rejected with message naming the missing column | FR-006 |
| 9 | Replace all data with calls only, then upload campaigns | Calls first show "Unknown campaign" with warnings; after campaigns upload, real names appear without re-uploading calls | FR-010a, FR-010b |
| 10 | Compare dashboard numbers to an independent calculation (test fixture) | All numbers match in both modes | SC-002 |
| 11 | Time a first-time user from opening the UI to seeing the dashboard | Under 5 minutes | SC-005 |
