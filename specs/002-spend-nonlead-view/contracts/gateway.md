# Gateway Contract — spec 2 additions

All rules from [../../001-call-data-dashboard/contracts/gateway.md](../../001-call-data-dashboard/contracts/gateway.md)
apply unchanged: the gateway forwards requests unchanged, one error shape, 422 for invalid input,
502 when a service is unreachable or too slow, 10-second read timeout.

New route:

| Gateway route | Method | Forwards to | Contract |
|---------------|--------|-------------|----------|
| `/api/metrics/spend?version_mode=` | GET | Analytics `/metrics/spend` | [analytics-spend.openapi.yaml](./analytics-spend.openapi.yaml) |

`scripts/export_openapi.py` gains this route in its ROUTE_MAP so the merged gateway spec and the
generated UI types (`frontend/src/api/types.ts`) include `SpendView`.
