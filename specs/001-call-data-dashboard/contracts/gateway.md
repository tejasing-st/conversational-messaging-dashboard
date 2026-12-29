# Gateway Contract

The gateway (port 8000) is the only API the UI calls (Constitution Principle II). It forwards
requests unchanged to the owning service and returns the response unchanged. Its own OpenAPI spec
is the union of the routes below with the schemas from the service contracts; UI types are
generated from it with `openapi-typescript`.

| Gateway route | Method | Forwards to | Contract |
|---------------|--------|-------------|----------|
| `/api/health` | GET | gateway itself; reports each service's `/health` | — |
| `/api/uploads/{file_type}?mode=` | POST | Ingestion `/uploads/{file_type}` | [ingestion.openapi.yaml](./ingestion.openapi.yaml) |
| `/api/metrics/summary?version_mode=` | GET | Analytics `/metrics/summary` | [analytics.openapi.yaml](./analytics.openapi.yaml) |
| `/api/calls/{call_id}/history` | GET | Analytics `/calls/{call_id}/history` | [analytics.openapi.yaml](./analytics.openapi.yaml) |

Ingestion's `/call-versions`, `/campaigns` and `/locations` are internal (Analytics only) and are
not exposed through the gateway.

Errors: if a backend service is unreachable, the gateway returns 502 with
`{"message": "<plain-language text naming the unavailable part>"}`.
