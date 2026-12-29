# Contract: AI service changes (port 8003)

Shapes are in [data-model.md](../data-model.md). JSON responses; errors use `Problem`. Every model
call is logged in `cost_log` and guarded by the $250 cap (logged spend + `AI_SPEND_OFFSET_USD`
+ open reservations). Spec 4 features have no other limit (FR-323).

| Method | Path | Returns / behaviour |
|--------|------|---------------------|
| POST | `/ai/questions` | Body `QuestionRequest` (question plus the page's version mode); returns `QuestionResult`. Saved reading on the same question text, version mode and data state → no model call, `cached: true`, `cost_usd: 0`. 422 for empty text or text over 500 characters ("Questions can be up to 500 characters.") |
| POST | `/ai/takeaways` | Body `TakeawaysRequest` (`page`: dashboard, spend, agents, paths or scoring; `version_mode`; `agent_type` for Paths); returns `TakeawaysResult`. Fetches the page's figures from Analytics itself, with a 30 s timeout for these page reads (other reads keep 10 s); `ok` results saved per page (Paths per agent filter), version mode and data state; `unchecked` not saved, so a repeat retries |
| POST | `/ai/call-summaries` | Body `CallSummaryRequest`; returns `CallSummary`. Saved per call version and conversation fingerprint (FR-320). 404 "No conversation data for this call." when the call has no conversation; 404 "No call with this ID." when unknown |
| GET | `/ai/spend` | `SpendReport`. No model call; works with no key. Each `recent` entry carries `purpose_label` |
| GET | `/ai/spend/report.md` | The same report as `text/markdown`, with `Content-Disposition: attachment; filename="ai-spend.md"` |
| GET | `/ai/status` | Spec 3 `AiStatus` plus `cap_reached` (logged + offset ≥ $250). Spec 4 screens use `cap_reached`, not `limit_reached` |
| GET | `/ai/judge-summary`, `/ai/cost-log`; POST `/ai/judge-runs`, `/ai/rewrites` | Unchanged from spec 3 (`cost-log` entries may carry the new purposes) |

Error mapping for the three POST routes. A saved result is checked first and returned without
any of these:

| Case | Status | `title` / message |
|------|--------|-------------------|
| No key | 409 | "AI questions are off. Add a Claude key to turn them on." (or "AI takeaways …" or "AI summaries …") |
| Cap would be passed | 409 | "AI spend has reached the $250 cap. Nothing else will be sent." |
| Claude unreachable | 502 | names "Claude"; the reservation is released |
| Analytics or Ingestion unreachable | 502 | names that service |
| Model answer in the wrong shape, cut off or refused | 200 | questions: `status: "unreadable"`; takeaways: `status: "unchecked"`; summaries: 502 "The AI couldn't summarise this call. Try again." The cost is logged in every case |

Privacy (FR-319, FR-326):

- **Takeaways**: the prompt holds the page's figures only.
- **Summaries**: the prompt holds the transcript, steps, objection flag, outcome, duration and
  agent type only.
- **Questions**: the prompt holds the question, the allowed list, the known names and the date
  range.
- **Never sent or returned**: the caller hash, the tracking number and the key never appear in
  a prompt, a response, a log line or the report. Tests check all of these.

Configuration: unchanged (`ANTHROPIC_API_KEY`, `AI_MODEL` default `claude-sonnet-5-6`,
`AI_SPEND_OFFSET_USD`, `ANALYTICS_URL`, `INGESTION_URL`, `AI_DB_PATH`).
