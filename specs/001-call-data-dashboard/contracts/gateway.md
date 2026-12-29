# Gateway Contract

The gateway (port 8000) is the only API the UI calls (Constitution Principle II). It forwards
requests unchanged to the owning service and returns the response unchanged. Its own OpenAPI spec
is built by `scripts/export_openapi.py` by merging the routes below with the schemas from the
exported service specs (`services/ingestion/openapi.json`, `services/analytics/openapi.json`), so
the services stay the single source of truth for schemas. UI types are generated from it with
`openapi-typescript`.

| Gateway route | Method | Forwards to | Contract |
|---------------|--------|-------------|----------|
| `/api/health` | GET | gateway itself; reports each service's `/health` | — |
| `/api/uploads/{file_type}?mode=` | POST | Ingestion `/uploads/{file_type}` | [ingestion.openapi.yaml](./ingestion.openapi.yaml) |
| `/api/metrics/summary?version_mode=` | GET | Analytics `/metrics/summary` | [analytics.openapi.yaml](./analytics.openapi.yaml) |
| `/api/calls/{call_id}/history` | GET | Analytics `/calls/{call_id}/history` | [analytics.openapi.yaml](./analytics.openapi.yaml) |

Ingestion's `/call-versions`, `/campaigns` and `/locations` are internal (Analytics only) and are
not exposed through the gateway.

Errors: all services use one error shape, `{"message": "...", "details": {...} | null}`.
Invalid inputs return 422. If a backend service is unreachable or does not answer in time, the
gateway returns 502 with a plain-language message.

Timeouts: 10 seconds for reads, 60 seconds for uploads (gateway → services and
analytics → ingestion).
