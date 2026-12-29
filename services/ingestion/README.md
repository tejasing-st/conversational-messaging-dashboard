# Ingestion service

## Purpose

Accepts CSV uploads (calls, campaigns, locations, conversations, agents), checks every row, stores the valid data in
SQLite and serves it to other services over REST. It is the **only** service that owns data.

## Run

```bash
cd services/ingestion
uv sync
uv run uvicorn ingestion.main:app --port 8001
```

Tests: `uv run pytest`

Usually you start everything at once with `./run.sh` (or `make dev`) from the repository root.

## Configuration

| Variable            | Default            | Meaning                         |
|---------------------|--------------------|---------------------------------|
| `INGESTION_DB_PATH` | `data/ingestion.db` (inside `services/ingestion/`) | Path to the SQLite database file; created on first start |

## Data owned

SQLite tables: `call_versions` (every version of every call, keyed by `call_id` + `updated_at`),
`campaigns`, `locations`, `conversations` (one per call: steps, objection flag, transcript),
`agents` (name and human/AI type), `uploads` and `upload_issues`. No other service reads this database
directly; they use the REST endpoints below. The read endpoints are internal (used by
Analytics); the UI reaches only the upload endpoint, through the gateway.

## Endpoints

| Method | Path             | Purpose                                   |
|--------|------------------|-------------------------------------------|
| GET    | `/health`        | Liveness check                            |
| POST   | `/uploads/{file_type}?mode=merge\|replace` | Upload one CSV (`calls`, `campaigns`, `locations`, `conversations` or `agents`) as multipart field `file` |
| GET    | `/call-versions` | All stored call versions                  |
| GET    | `/campaigns`     | All stored campaigns                      |
| GET    | `/locations`     | All stored locations                      |
| GET    | `/conversations` | All stored conversations (steps as a list) |
| GET    | `/agents`        | All stored agents                         |
| GET    | `/call-versions?call_id=` | One call's versions, oldest first (spec 4) |
| GET    | `/conversations/{call_id}` | One call's conversation; `404` "No conversation data for this call." (spec 4) |
| GET    | `/data-state`    | The latest finished upload's ID and time; the AI service keys its saved answers on it (spec 4) |

### Uploads

- **File checks** (the whole file is rejected with `422`, nothing changes): not a text CSV,
  no data rows (a header-only file counts as empty), or missing required columns
  (`details.missing_columns` lists them). Extra columns are ignored with one warning.
- **Row checks**: invalid rows are skipped with a reason and their spreadsheet line number
  (header = line 1). Booked calls without revenue, non-booked calls with revenue, and calls whose
  campaign or location ID is not loaded yet are loaded with a warning. Allowed values match
  regardless of letter case; timestamps without a time zone are read as UTC.
- **Modes**: `replace` clears all stored rows of that file type first; `merge` adds calls
  (ignoring exact repeats of `call_id` + `updated_at`, also inside one file) and overwrites
  campaigns/locations with the same ID. A repeated campaign/location ID in one file: last row
  wins, with a warning.
- **Conversations** (spec 3): columns `call_id`, `steps` (step codes joined by `|`, in order),
  `objection_raised` (`true`/`false`) and `transcript`. Steps must be one of greeting,
  identify_need, qualify, quote_price, handle_objection, confirm_details, offer_booking, wrap_up.
  A conversation whose call is not loaded, or whose latest call version was not answered, is
  loaded with a warning. One conversation per call: a later row replaces an earlier one.
- **Agents** (spec 3): columns `agent_id`, `name` (may be empty) and `type` (`human` or `ai`).
  Uploading conversations or agents never changes the dashboard or Spend numbers.
- Each upload runs as one transaction: if anything fails, nothing from the file is kept.
- The response (`UploadSummary`) gives the totals and the first 100 issues; `issues_total`
  counts all of them.

The full contract is in [`openapi.json`](openapi.json) (generated with `make openapi`).
Errors always use the shape `{"message": "...", "details": {...}}`.
