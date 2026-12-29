# Contract: Gateway changes

The UI calls only the gateway. Each route forwards status and body unchanged. Each is copied into
the gateway OpenAPI by `make openapi` (ROUTE_MAP).

| Gateway route | Forwards to | Timeout |
|---------------|-------------|---------|
| GET `/api/query/options` | Analytics `/query/options` | 10 s |
| POST `/api/query` | Analytics `/query` | 10 s |
| POST `/api/ai/questions` | AI `/ai/questions` | 60 s |
| POST `/api/ai/takeaways` | AI `/ai/takeaways` | 60 s |
| POST `/api/ai/call-summaries` | AI `/ai/call-summaries` | 60 s |
| GET `/api/ai/spend` | AI `/ai/spend` | 10 s |
| GET `/api/ai/spend/report.md` | AI `/ai/spend/report.md` (keeps `Content-Type` and `Content-Disposition`) | 10 s |

- **AI service down**: `/api/ai/*` return the usual 502 "can't reach" `Problem` with
  `details.service = "AI"`. `/api/query` and every other page keep working, so the Ask page's
  dropdowns still answer.
- **Not exposed to the UI**: `/ai/cost-log` and `/ai/rewrites`. The AI spend page reads
  `/api/ai/spend`.
