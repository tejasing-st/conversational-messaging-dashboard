# Inbound Call Performance Dashboard

A local web app for marketers. Upload call, campaign and location CSV files, see how inbound
calls perform (answer rate, outcomes, revenue, calls per day, calls per campaign), see what the
marketing spend bought (cost per lead, return on spend, and how much spend drew callers who were
not real prospects), compare human and AI agents, see which conversation paths lead to
bookings, score calls Good / OK / Poor, and open any call to see how it changed over time.

AI is optional. Everything works without a key. With a Claude key in `.env`, the Scoring page
can also ask an AI judge to score a sample of calls and compare its verdicts with the rules.

## Quick start

Prerequisites: **Python 3.11** with [`uv`](https://docs.astral.sh/uv/), and **Node.js** with npm.

```bash
./run.sh        # or: make dev
```

This installs every dependency, starts all services and the UI, and prints the address. Open
**http://localhost:5173**, then:

1. **Upload data:** upload `sample-data/locations.csv`, `campaigns.csv` and `calls.csv`, then
   `conversations.csv` and `agents.csv` for the Agents, Paths and Scoring pages. Choose *Merge*
   or *Replace* for each.
2. **Dashboard:** the numbers for the latest version of each call (5,000 calls for the sample
   data). Switch to *All versions* to count every update (5,411).
3. **Spend:** estimated spend (daily budget × days in the data: $85,800.00 over 60 days for the
   sample) by campaign, channel and location, with cost per call, lead and booking, return on
   spend, and the share and dollars that went to "Not qualified" callers. Rows above the average
   non-lead share are tagged.
4. **Agents:** human agents compared with AI agents, then each agent's booking and lead rates.
5. **Paths:** the most common step sequences and how often each one ends in a booking, plus
   how each step changes the booking rate. Filter by all, human or AI agents.
6. **Scoring:** every answered call banded Good, OK or Poor by plain rules. With a key, *Score
   a sample with AI* runs the AI judge on 100 calls (judge spend is capped at $15).
7. **Call history:** type a call ID such as `c_000113` to see each version and what changed.

Every rate carries a High / Medium / Low confidence badge based on how many calls are behind it
and how many have no outcome yet.

### Turning on AI (optional)

Add your Claude key to `.env` in the repository root (it is gitignored, never commit it):

```bash
ANTHROPIC_API_KEY=your-key-here
```

Then restart with `./run.sh`. Only the AI service reads the key. It never appears in logs or
responses. Every AI call is logged with its tokens and cost. All AI calls stop at a $250 project
cap. If you spent money outside the app, set `AI_SPEND_OFFSET_USD` to count it toward the cap.
Details: [AI service README](services/ai/README.md).

Press `Ctrl+C` in the terminal to stop everything, or run `./stop.sh` (or `make stop`) from any
terminal. It stops this app's processes and frees ports 8000, 8001, 8002, 8003 and 5173. If another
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
     │ uploads (60 s)          │ metrics, call history (10 s)    │ AI status, judge runs (240 s)
     ▼                         ▼                                 ▼
 Ingestion (:8001) ◄──REST── Analytics (:8002) ──REST──► AI (:8003, optional)
 checks and stores CSVs      computes metrics, pages     holds the Claude key; AI judge,
 owns the SQLite database    and histories; stores       verdict cache and cost log
        ▲                    nothing                     (its own SQLite file)
        └───────────────────────── REST (calls, conversations) ──┘
```

- **Microservices with separate data.** Ingestion stores the uploaded data; the AI service
  stores only its verdicts and cost log. Services talk over REST and
  never import each other's code.
- **Thin UI.** The UI holds no business logic. It shows what the gateway returns, and its API
  types are generated from the gateway's OpenAPI spec.
- **One error shape** everywhere: `{"message": "...", "details": {...}}`. Invalid input gives
  `422`; a service that is down or too slow gives `502`, and the UI shows a "Try again" button.

Each part has its own README:
[ingestion](services/ingestion/README.md) ·
[analytics](services/analytics/README.md) ·
[gateway](services/gateway/README.md) ·
[ai](services/ai/README.md) ·
[frontend](frontend/README.md).

## Project layout

| Path | What it is |
|------|------------|
| `services/ingestion/` | Upload checks and SQLite storage (FastAPI) |
| `services/analytics/` | Metric and history calculations (FastAPI) |
| `services/gateway/` | Single API for the UI (FastAPI) |
| `services/ai/` | Optional AI judge, transcript rewrite and AI cost log (FastAPI, Anthropic SDK) |
| `frontend/` | React + TypeScript UI (Vite, Recharts) |
| `sample-data/` | Sample calls (5,411 rows, 5,000 calls), campaigns (12), locations (8), conversations (3,945, one per answered call) and agents (32) |
| `scripts/export_openapi.py` | Exports each service's OpenAPI spec and builds the gateway's |
| `scripts/generate_conversations.py` | Rebuilds `sample-data/conversations.csv` from the calls (same output every run) |
| `scripts/rewrite_transcripts.py` | One-off: had the AI rewrite 132 sample transcripts (already done and committed) |
| `specs/001-call-data-dashboard/` | Spec 1: upload, cleaning, dashboard, call history |
| `specs/002-spend-nonlead-view/` | Spec 2: Spend page (spend, cost per result, non-leads) |
| `specs/003-agent-analysis-scoring/` | Spec 3: Agents, Paths and Scoring pages, AI judge, confidence badges |
| `run.sh`, `Makefile` | Run and developer commands |
| `CHANGELOG.md` | What changed in each spec, grouped by Spec Kit step |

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
| `INGESTION_PORT`, `ANALYTICS_PORT`, `GATEWAY_PORT`, `AI_PORT`, `UI_PORT` | 8001, 8002, 8000, 8003, 5173 | `run.sh` |
| `INGESTION_DB_PATH` | `services/ingestion/data/ingestion.db` | Ingestion |
| `INGESTION_URL` | `http://localhost:8001` | Analytics, gateway |
| `ANALYTICS_URL` | `http://localhost:8002` | Gateway, AI |
| `AI_URL` | `http://localhost:8003` | Analytics, gateway |
| `ANTHROPIC_API_KEY` | none (AI off) | AI service only; put it in `.env` |
| `AI_MODEL` | `claude-sonnet-5-6` | AI service |
| `AI_SPEND_OFFSET_USD` | `0` | AI service: spend outside the app, counted toward the $250 cap |
| `AI_DB_PATH` | `services/ai/data/ai.db` | AI service |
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
- **Conversations and agents add, never change.** Uploading them adds the Agents, Paths and
  Scoring pages; Dashboard and Spend numbers stay exactly the same.
- **Scoring rules.** Key steps are identify need, qualify and offer booking, plus handle
  objection when the caller objected. Good = booked or qualified lead with every key step;
  OK = at least two key steps, or a qualified lead; Poor = everything else.

Full details: [spec](specs/001-call-data-dashboard/spec.md) ·
[data model](specs/001-call-data-dashboard/data-model.md) ·
[quickstart](specs/001-call-data-dashboard/quickstart.md). Spend page:
[spec](specs/002-spend-nonlead-view/spec.md) ·
[data model](specs/002-spend-nonlead-view/data-model.md) ·
[quickstart](specs/002-spend-nonlead-view/quickstart.md). Agents, Paths and Scoring:
[spec](specs/003-agent-analysis-scoring/spec.md) ·
[data model](specs/003-agent-analysis-scoring/data-model.md) ·
[quickstart](specs/003-agent-analysis-scoring/quickstart.md).
