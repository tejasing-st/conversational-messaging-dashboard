# Contract: AI service (new, port 8003)

Shapes: [data-model.md](../data-model.md). JSON; errors as `Problem` like the other services.

| Method | Path | Returns / behaviour |
|--------|------|---------------------|
| GET | `/ai/status` | `AiStatus`. Never includes the key |
| POST | `/ai/judge-runs` | Runs the judge on the sample (skips cached calls), returns `JudgeRunResult`. 409 `Problem` "AI scoring is off. Add a Claude key to turn it on." with no key; returns the result with `limit_reached` and `message` set when the $15 limit stops it part-way; 502 `Problem` naming `Analytics`, `Ingestion` or `Claude` when one cannot be reached |
| GET | `/ai/judge-summary` | `JudgeSummary`: stored verdicts for the current sample; never calls the model. Read by Analytics, which computes the agreement rate and its confidence |
| POST | `/ai/rewrites` | Body `RewriteRequest` (max 120 items); returns `RewriteResult`. Used by `scripts/rewrite_transcripts.py` only. 409 with no key |
| GET | `/ai/cost-log` | `[CostLogEntry]`, newest first (for the decision summary and spec 4) |

Every model call is logged (`CostLogEntry`) and guarded: judge calls stop at $15 of judge
spend, all calls stop at the $250 cap counted as app-logged spend plus `AI_SPEND_OFFSET_USD`.
Configuration: `ANTHROPIC_API_KEY` (from `.env` or the environment), `AI_MODEL` (default
`claude-sonnet-5-6`), `ANALYTICS_URL`, `INGESTION_URL`, `AI_DB_PATH`.
