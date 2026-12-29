# Gateway service

## Purpose

The single API the UI talks to. It forwards each request to the service that owns it
(Ingestion or Analytics) and passes the response back unchanged. It holds no business logic.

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

Timeouts: 10 seconds for reads, 60 seconds for uploads. If a service is unreachable or too slow,
the gateway answers with a `502` and `{"message": "...", "details": {"service": "<name>"}}`.

The UI runs on a different local port, so the gateway allows cross-origin requests (CORS) from
any origin. This is meant for local use only.

`/api/health` answers `{"status": "ok", "services": {"ingestion": "ok" | "unavailable",
"analytics": "ok" | "unavailable"}}`, checking each service with a 2-second timeout.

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

The full contract is in [`openapi.json`](openapi.json). It is built by `make openapi`, which
copies the forwarded operations and schemas from the services' own specs.
