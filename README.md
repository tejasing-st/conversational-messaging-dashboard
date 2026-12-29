# Inbound Call Performance Dashboard

A local web app for marketers. Upload call, campaign and location CSV files, see how inbound
calls perform (answer rate, outcomes, revenue, calls per day, calls per campaign), see what the
marketing spend bought (cost per lead, return on spend, and how much spend drew callers who were
not real prospects), and open any call to see how it changed over time.

No AI and no API keys are needed.

## Quick start

Prerequisites: **Python 3.11** with [`uv`](https://docs.astral.sh/uv/), and **Node.js** with npm.

```bash
./run.sh        # or: make dev
```

This installs every dependency, starts all services and the UI, and prints the address. Open
**http://localhost:5173**, then:

1. **Upload data:** upload `sample-data/locations.csv`, `campaigns.csv` and `calls.csv`.
   Choose *Merge* or *Replace* for each.
2. **Dashboard:** the numbers for the latest version of each call (5,000 calls for the sample
   data). Switch to *All versions* to count every update (5,411).
3. **Spend:** estimated spend (daily budget × days in the data: $85,800.00 over 60 days for the
   sample) by campaign, channel and location, with cost per call, lead and booking, return on
   spend, and the share and dollars that went to "Not qualified" callers. Rows above the average
   non-lead share are tagged.
4. **Call history:** type a call ID such as `c_000113` to see each version and what changed.

Press `Ctrl+C` in the terminal to stop everything, or run `./stop.sh` (or `make stop`) from any
terminal. It stops this app's processes and frees ports 8000, 8001, 8002 and 5173. If another
program is using one of those ports, it is named and left alone; `./stop.sh --force` stops it too.

## Tests

```bash
make test       # pytest in each service, then Vitest in the frontend
```

## Architecture

```text
 Browser (React UI, :5173)
          │  REST (JSON)
          ▼
 Gateway (:8000) ── the only API the UI calls; forwards requests unchanged
     │                         │
     │ uploads (60 s)          │ metrics, call history (10 s)
     ▼                         ▼
 Ingestion (:8001) ◄──REST── Analytics (:8002)
 checks and stores CSVs      computes metrics and histories;
 owns the SQLite database    stores nothing
```

- **Microservices with separate data.** Only Ingestion stores data. Services talk over REST and
  never import each other's code.
- **Thin UI.** The UI holds no business logic. It shows what the gateway returns, and its API
  types are generated from the gateway's OpenAPI spec.
- **One error shape** everywhere: `{"message": "...", "details": {...}}`. Invalid input gives
  `422`; a service that is down or too slow gives `502`, and the UI shows a "Try again" button.

Each part has its own README:
[ingestion](services/ingestion/README.md) ·
[analytics](services/analytics/README.md) ·
[gateway](services/gateway/README.md) ·
[frontend](frontend/README.md).

## Project layout

| Path | What it is |
|------|------------|
| `services/ingestion/` | Upload checks and SQLite storage (FastAPI) |
| `services/analytics/` | Metric and history calculations (FastAPI) |
| `services/gateway/` | Single API for the UI (FastAPI) |
| `frontend/` | React + TypeScript UI (Vite, Recharts) |
| `sample-data/` | Sample calls (5,411 rows, 5,000 calls), campaigns (12) and locations (8) |
| `scripts/export_openapi.py` | Exports each service's OpenAPI spec and builds the gateway's |
| `specs/001-call-data-dashboard/` | Spec 1: upload, cleaning, dashboard, call history |
| `specs/002-spend-nonlead-view/` | Spec 2: Spend page (spend, cost per result, non-leads) |
| `run.sh`, `Makefile` | Run and developer commands |

## Developer commands

| Command | What it does |
|---------|--------------|
| `make dev` | Same as `./run.sh` |
| `make stop` | Same as `./stop.sh`: stop the app and free its ports (`./stop.sh --force` also stops other programs on those ports) |
| `make test` | All backend and UI tests |
| `make openapi` | Refresh `services/*/openapi.json` (the gateway spec copies the services' operations and schemas) |
| `make typegen` | Regenerate `frontend/src/api/types.ts` from the gateway spec |

After changing an API, run `make openapi` then `make typegen`.

## Configuration

Defaults work out of the box. Override these with environment variables if needed:

| Variable | Default | Used by |
|----------|---------|---------|
| `INGESTION_PORT`, `ANALYTICS_PORT`, `GATEWAY_PORT`, `UI_PORT` | 8001, 8002, 8000, 5173 | `run.sh` |
| `INGESTION_DB_PATH` | `services/ingestion/data/ingestion.db` | Ingestion |
| `INGESTION_URL` | `http://localhost:8001` | Analytics, gateway |
| `ANALYTICS_URL` | `http://localhost:8002` | Gateway |
| `VITE_GATEWAY_URL` | `http://localhost:8000` | UI |

To start again with no data, stop the app and delete `services/ingestion/data/ingestion.db`.

## Data rules in brief

- **Call versions.** Every version of a call is kept, identified by call ID plus update time.
  Re-uploading the same file with *Merge* changes nothing.
- **Bad rows.** They are skipped, each with its spreadsheet line number and a plain reason.
  Rows that look odd but are usable are loaded with a warning: a booked call without revenue, or
  a campaign or location that isn't loaded yet.
- **Uploads are all-or-nothing per file.** A file that is empty, not a CSV, or missing columns
  is rejected whole.
- **Denominators.** Every rate, share and average on the dashboard shows what it was divided by.
- **Spend is an estimate.** Daily budget × days from the first to the last call. Totals cover paid
  campaigns only; location spend splits each campaign's budget by its share of calls.
- **Non-leads are never dropped.** "Not qualified" calls stay in every count; their share is
  divided by all calls.

Full details: [spec](specs/001-call-data-dashboard/spec.md) ·
[data model](specs/001-call-data-dashboard/data-model.md) ·
[quickstart](specs/001-call-data-dashboard/quickstart.md). Spend page:
[spec](specs/002-spend-nonlead-view/spec.md) ·
[data model](specs/002-spend-nonlead-view/data-model.md) ·
[quickstart](specs/002-spend-nonlead-view/quickstart.md).
