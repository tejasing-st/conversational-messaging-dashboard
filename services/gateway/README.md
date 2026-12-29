# Gateway service

## Purpose

The single API the UI talks to. It forwards each request to the service that owns it
(Ingestion, Analytics or AI) and passes the response back unchanged. It holds no business logic.

## Run

```bash
cd services/gateway
uv sync
uv run uvicorn gateway.main:app --port 8000
```

Tests: `uv run pytest`

Usually you start everything at once with `./run.sh` (or `make dev`) from the repository root.

## Configuration

| Variable        | Default                 | Meaning                       |
|-----------------|-------------------------|-------------------------------|
| `INGESTION_URL` | `http://localhost:8001` | Base URL of the Ingestion API |
| `ANALYTICS_URL` | `http://localhost:8002` | Base URL of the Analytics API |
| `AI_URL`        | `http://localhost:8003` | Base URL of the AI service    |

Timeouts: 10 seconds for reads, 60 seconds for uploads, 240 seconds for an AI judge run. If a service is unreachable or too slow,
the gateway answers with a `502` and `{"message": "...", "details": {"service": "<name>"}}`.

The UI runs on a different local port, so the gateway allows cross-origin requests (CORS) from
any origin. This is meant for local use only.

`/api/health` answers `{"status": "ok", "services": {"ingestion": "ok" | "unavailable",
"analytics": "ok" | "unavailable", "ai": "ok" | "unavailable"}}`, checking each service with a 2-second timeout.

## Data owned

None.

## Endpoints

| Method | Path          | Forwards to | Purpose                                  |
|--------|---------------|-------------|------------------------------------------|
| GET    | `/api/health` | —           | Gateway status plus each service's status |
| POST   | `/api/uploads/{file_type}?mode=` | Ingestion `/uploads/{file_type}` (60 s timeout) | Upload one CSV file |
| GET    | `/api/metrics/summary?version_mode=` | Analytics `/metrics/summary` (10 s timeout) | Dashboard metrics |
| GET    | `/api/metrics/spend?version_mode=` | Analytics `/metrics/spend` (10 s timeout) | Spend page |
| GET    | `/api/calls/{call_id}/history` | Analytics `/calls/{call_id}/history` (10 s timeout) | One call's version history |
| GET    | `/api/metrics/agents?version_mode=` | Analytics `/metrics/agents` | Agents page |
| GET    | `/api/metrics/paths?version_mode=&agent_type=` | Analytics `/metrics/paths` | Paths page |
| GET    | `/api/metrics/scoring?version_mode=` | Analytics `/metrics/scoring` | Scoring page |
| GET    | `/api/ai/status` | AI `/ai/status` | Whether AI is on, and AI spend |
| POST   | `/api/ai/judge-runs` | AI `/ai/judge-runs` (240 s timeout) | Score the sample with the AI judge |
| GET    | `/api/query/options` | Analytics `/query/options` (10 s) | Allowed question list for the Ask page |
| POST   | `/api/query` | Analytics `/query` (10 s) | Answer a structured question (Ask page dropdowns; no AI) |
| POST   | `/api/ai/questions` | AI `/ai/questions` (60 s) | Read a typed question with AI and answer it |
| POST   | `/api/ai/takeaways` | AI `/ai/takeaways` (60 s) | AI takeaways for the Dashboard or Spend page |
| POST   | `/api/ai/call-summaries` | AI `/ai/call-summaries` (60 s) | AI summary of one call |
| GET    | `/api/ai/spend` | AI `/ai/spend` (10 s) | AI spend page |
| GET    | `/api/ai/spend/report.md` | AI `/ai/spend/report.md` (10 s) | AI spend markdown download; `Content-Disposition` is passed through |

The AI service's `/ai/rewrites`, `/ai/cost-log` and `/ai/judge-summary` are not exposed to the
UI. Spec 4 AI features get a 60-second timeout (`AI_FEATURE_TIMEOUT_SECONDS`) because each makes
one model call.

The full contract is in [`openapi.json`](openapi.json). It is built by `make openapi`, which
copies the forwarded operations and schemas from the services' own specs.
