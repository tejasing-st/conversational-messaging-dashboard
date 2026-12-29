# Analytics service

## Purpose

Calculates dashboard metrics and call histories. It stores nothing: on every request it fetches
the data it needs from the Ingestion service over REST and computes the answer.

## Run

```bash
cd services/analytics
uv sync
uv run uvicorn analytics.main:app --port 8002
```

Tests: `uv run pytest`

Usually you start everything at once with `./run.sh` (or `make dev`) from the repository root.

## Configuration

| Variable        | Default                 | Meaning                       |
|-----------------|-------------------------|-------------------------------|
| `INGESTION_URL` | `http://localhost:8001` | Base URL of the Ingestion API |

Calls to Ingestion time out after 10 seconds. If Ingestion is unreachable, Analytics answers
with a plain-language `502` error.

## Data owned

None. Analytics is stateless.

## Endpoints

| Method | Path      | Purpose        |
|--------|-----------|----------------|
| GET    | `/health` | Liveness check |

The full contract is in [`openapi.json`](openapi.json) (generated with `make openapi`).
