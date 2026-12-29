# Contract: Gateway changes

The UI calls only the gateway. Each route forwards unchanged (status and body) and is copied
into the gateway OpenAPI by `make openapi` (ROUTE_MAP).

| Gateway route | Forwards to | Timeout |
|---------------|-------------|---------|
| GET `/api/metrics/agents` | Analytics `/metrics/agents` | 10 s |
| GET `/api/metrics/paths` | Analytics `/metrics/paths` | 10 s |
| GET `/api/metrics/scoring` | Analytics `/metrics/scoring` | 10 s |
| GET `/api/ai/status` | AI `/ai/status` | 10 s |
| POST `/api/ai/judge-runs` | AI `/ai/judge-runs` | 240 s |

Uploads of the new file types go through the existing `POST /api/uploads/{file_type}`.
`/ai/rewrites` and `/ai/cost-log` are not exposed to the UI. When the AI service is down,
`/api/ai/*` return the usual 502 "can't reach" `Problem` with `details.service = "AI"`; the
Scoring page still shows the rule bands. The UI reads the judge agreement, disagreements and
failures from `/api/metrics/scoring` (`judge` section), and spend from `/api/ai/status`.
