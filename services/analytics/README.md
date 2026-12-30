# Analytics service

## Purpose

Calculates dashboard metrics, the Spend page, call histories and (spec 3) the Agents, Paths and
Scoring pages. It stores nothing: on every request it fetches the data it needs from the
Ingestion service over REST (`/call-versions`, `/campaigns`, `/locations`, `/conversations`,
`/agents`) and computes the answer. For the Scoring page it also reads stored AI verdicts from
the AI service (`/ai/judge-summary`).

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
| `AI_URL`        | `http://localhost:8003` | Base URL of the AI service (optional) |

Calls to Ingestion time out after 10 seconds. If Ingestion is unreachable, Analytics answers
with a plain-language `502` error. If the AI service is unreachable, the Scoring page still
answers `200` with the rule-based bands and a note that the AI judge cannot be reached.

## Data owned

None. Analytics is stateless.

## Endpoints

| Method | Path      | Purpose        |
|--------|-----------|----------------|
| GET    | `/health` | Liveness check |
| GET    | `/metrics/summary?version_mode=latest\|all` | Core dashboard metrics (`MetricsSummary`) |
| GET    | `/metrics/spend?version_mode=latest\|all` | Spend and non-lead view (`SpendView`) |
| GET    | `/calls/{call_id}/history` | Every version of one call (`CallHistory`); `404` if the ID is unknown |
| GET    | `/metrics/agents?version_mode=` | Human vs AI agents and each agent's rates (`AgentsView`) |
| GET    | `/metrics/paths?version_mode=&agent_type=all\|human\|ai` | Conversation paths and step rates (`PathsView`) |
| GET    | `/metrics/scoring?version_mode=` | Good / OK / Poor bands, rules and the AI judge section (`ScoringView`) |
| GET    | `/scoring/judge-sample` | The 100-call judge sample; used only by the AI service |
| GET    | `/query/options` | The allowed question list: 19 metrics, 9 groupings, known names, data range, 3 examples (`QueryOptions`) |
| POST   | `/query` | Answer a structured question (`StructuredQuestion` → `QueryAnswer`); `422` names an unknown filter field |

### Metric definitions

The canonical definitions are in
[data-model.md, "Derived metrics"](../../specs/001-call-data-dashboard/data-model.md#derived-metrics-computed-by-analytics);
the summary below matches them.

`version_mode` is required:

- `latest` counts only the latest version of each call (the version with the greatest
  `updated_at`). The dashboard opens in this mode.
- `all` counts every stored version, so a call updated twice counts twice.

Any other value (or a missing one) gives a `422` Problem naming `version_mode`. With the sample
data, `latest` gives 5,000 calls and `all` gives 5,411.

| Metric | Definition |
|--------|------------|
| `total_calls` | Number of calls counted |
| `answer_rate` | Calls with `answered = true` ÷ total calls |
| `booking_rate` | Booked calls that were answered ÷ answered calls (same rule as Agents, Paths and Ask) |
| `outcome_breakdown` | Count and share for all six outcomes, always in this order: Booked, Qualified lead, Not qualified, Missed, Voicemail, Unknown / not yet classified. Share = count ÷ all calls, so shares add up to 100% |
| `total_revenue` | Sum of `revenue_usd`, rounded to cents |
| `revenue_per_call` | Total revenue ÷ all calls |
| `average_booking_value` | Total revenue ÷ booked calls |
| `calls_by_day` | Calls per UTC date of `started_at`, every day from the first to the last call date (days with no calls show 0) |
| `average_duration_seconds` | Total `duration_seconds` ÷ all calls (includes ring time) |
| `calls_by_campaign` | Count and share per campaign, grouped by campaign ID and labelled with the campaign's current name. Sorted by count (ties by name), then "No campaign" (empty ID), then "Unknown campaign" (every ID not in the loaded campaigns) |

Every rate, share and average carries its numerator, denominator and a plain denominator label
so the UI can caption it (e.g. "4,000 of 5,000 calls"). When the denominator is zero the value is
`null` with a plain `note` ("No calls yet", "No booked calls yet"). With no calls loaded,
`has_data` is `false` and the lists are empty.

Campaign names are looked up on every request, so uploading campaigns later replaces
"Unknown campaign" without re-uploading calls.

### Spend view

`GET /metrics/spend` returns everything the Spend page shows. Full definitions:
[specs/002-spend-nonlead-view/data-model.md](../../specs/002-spend-nonlead-view/data-model.md).

- **Period:** first to last call start date (UTC), both days counted.
- **Spend:** each campaign's daily budget × days in the period. It is an estimate; no actual ad
  spend is loaded.
- **Tables:** campaigns, channels (calls by their own channel, spend from campaigns with that
  channel) and locations (each paid campaign's spend split by its share of calls there).
- **Columns:** each row has spend, calls, leads (booked + qualified lead), bookings, booked
  revenue, cost per call / lead / booking, return on spend (booked revenue ÷ spend), non-lead
  share (not qualified ÷ all calls) and spend on non-leads.
- **Row kinds and notes:** every row has a `kind` that decides when a value is `null` and which
  note goes with it ("No budget", "No campaign", "Campaign not in the campaigns file",
  "No paid campaigns", "No calls yet", "Upload a campaigns file to see spend.").
- **Tag:** `above_average_non_leads` marks rows whose non-lead share is above the all-calls share.
- **Totals:** cover paid campaigns only.
- **Chart:** `chart` holds one bar per campaign with spend.
- **Precision:** values are full precision; the UI rounds when it shows them.

### Spec 3 views (Agents, Paths, Scoring)

- **Confidence.** Every shown rate carries a `confidence` badge built from the calls behind it
  and how many of them have an empty outcome. Low means under 30 calls or over 25% with no
  outcome. High means at least 100 calls and under 10% with no outcome. Medium is everything
  else. With no calls, there is no badge. Summary and spend values are unchanged; the badge is
  added beside them.
- **Agents.** Calls are grouped as Human agents, AI agents, and "Type unknown" when an agent ID
  is not in the agents file. Each row shows answered calls, booking rate, lead rate, non-lead
  share and the Good / OK / Poor and "no conversation" shares, all divided by answered calls.
  Rows are sorted by answered calls.
- **Paths.** A path is the exact ordered list of steps. It gets its own row only when it has at
  least 30 calls; smaller paths go into "Other paths". Answered calls with no conversation are
  shown last as "No conversation data".
- **Scoring rules.** The key steps are identify_need, qualify and offer_booking, plus
  handle_objection when an objection was raised. A call is Good when it was booked or became a
  qualified lead and has every key step. It is OK when it has at least 2 key steps or became a
  qualified lead. Everything else is Poor. Calls that were not answered are counted apart.
- **Judge sample.** 100 calls, balanced across the bands, with at least 20 AI-agent calls. The
  sample is the same on every run and always uses the latest version of each call.

### Call history

`GET /calls/{call_id}/history` matches the call ID exactly (the UI trims spaces first) and lists
every stored version in update-time order. Each version has:

- `updated_at`: the version's update time (ISO 8601, UTC).
- `fields`: display-ready text keyed by plain labels, always in this order: Start time, End time,
  Duration, Caller (anonymised), Tracking number, Campaign, Marketing channel, Location,
  Answered, Outcome, Revenue, Agent. Values use display names and formats ("Qualified lead",
  "Paid search", "$199.00", "5m 14s", "Oct 12, 2026 22:01:06 UTC"). Campaign and location show
  the current name, or "No campaign" / "Unknown campaign" / "Unknown location". An empty outcome
  shows "Unknown / not yet classified"; other empty values show "—".
- `changed_fields`: labels of fields whose stored value differs from the previous version
  (empty for the first version; the update time itself is not counted).

`has_conversation` is true when Ingestion has conversation data for the call (spec 4). Call
history uses it to show "Summarise this call".

### Custom questions (spec 4)

`POST /query` answers a question picked from a fixed list. The AI service turns a marketer's
words into this form; the Ask page's dropdowns send it directly. Answers reuse the Dashboard,
Spend and Agents calculations, so a figure always equals the same figure on those pages.

- **Metrics (19).** Calls, answered calls, answer rate, booking rate, lead rate, not qualified
  share, revenue, revenue per call, average booking value, average call length, spend, cost per
  call, cost per lead, cost per booking, return on spend, and Good / OK / Poor / no-conversation
  shares.
- **Groupings (9).** None, campaign, channel, location, agent, agent type, outcome, day, week
  (Monday start).
- **Filters.** Dates, campaigns (`none` = no campaign), channels, locations, agent types,
  outcomes (`unknown` = no outcome), answered. Lists match any value; fields combine with AND.
- **Denominators.** Booking, lead and band shares are out of answered calls. Not qualified share
  is out of answered calls when grouped by agent or agent type, and out of all calls otherwise.
- **Spend.** Spend is tracked by campaign, so grouping spend metrics by agent, agent type or
  outcome shows a dash with "Spend isn't tracked by agent" (or agent type, outcome). Outcome,
  agent-type, answered and location filters narrow calls but not spend, and the answer says so.
- **Every row** carries its numerator, denominator and confidence badge, like the other pages.
- **The reading** says the question back in plain words, for example "Booking rate · grouped by
  channel · all dates · latest version of each call · out of answered calls".
- **Empty answers** say "No calls match this question. The data covers Oct 10, 2026 – Oct 12,
  2026." (with the real range).

The full contract is in [`openapi.json`](openapi.json) (generated with `make openapi`).
