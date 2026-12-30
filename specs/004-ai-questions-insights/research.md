# Research: Custom Questions, AI Spend Report and AI Insights

Decisions for spec 4. Owner decisions are marked **(owner)**. The rest follow from the spec, the
constitution and the existing code. No item in the Technical Context was left as NEEDS
CLARIFICATION.

## R1. How a question flows between services **(owner)**

- **Decision**: The UI posts the question text and the page's version mode to the AI service
  (`POST /ai/questions`) through the gateway. The version mode is the default reading unless the
  question names one (owner, analysis U1). The AI service:
  1. fetches `GET /query/options` from Analytics;
  2. asks Claude for a structured question;
  3. checks every name against the known names;
  4. calls Analytics `POST /query` itself;
  5. returns the reading plus the answer in one response.

  When the marketer changes the reading with the dropdowns, the UI calls Analytics
  `POST /query` through the gateway directly, so no AI call is made.
- **Rationale**: One round trip for the ask flow. The UI stays a renderer. The same
  `POST /query` serves both the AI path and the no-key dropdown path, so their numbers cannot
  differ.
- **Alternatives**: The UI chains two calls, AI then Analytics. That puts orchestration in the UI
  and leaves the response incomplete if the second call fails.

## R2. Where answers are computed

- **Decision**: The query engine is a new stateless Analytics module, `query.py`. It reuses
  `latest_versions`, `campaign_label`, the spend estimate (`campaign_spend`, `compute_period`),
  `rule_band` and `confidence`, so every figure uses the same definition as the Dashboard, Spend
  and Agents pages (FR-303). `GET /query/options` returns the allowed list (from one table in
  `query.py`), the known names and the data date range. `POST /query` validates a
  `StructuredQuestion` against the allowed list and returns a `QueryAnswer`.
- **Rationale**: Analytics owns every metric definition (Principle I). Adding a metric means
  adding one row to the table (spec assumption "Allowed list").
- **Alternatives**: Computing in the AI service. That would duplicate metric code across
  services.

## R3. Metric definitions in questions **(owner for non-lead share)**

Each metric names its numerator and denominator in the answer. Rates out of calls count every
call in the filter, unanswered and not qualified included (Principle VI).

| Metric | Value | Denominator | Matches |
|--------|-------|-------------|---------|
| calls | count | — | Dashboard total calls |
| answered calls | count | — | Agents "answered" |
| answer rate | answered ÷ calls | calls | Dashboard |
| booking rate | booked ÷ answered | answered calls | Agents |
| lead rate | (booked + qualified lead) ÷ answered | answered calls | Agents |
| non-lead share | not qualified ÷ denominator | answered calls when grouped by agent or agent type, otherwise calls | Agents / Spend (owner) |
| revenue | sum of revenue | — | Dashboard |
| revenue per call | revenue ÷ calls | calls | Dashboard |
| average booking value | revenue ÷ booked | booked calls | Dashboard |
| average call length | seconds ÷ calls | calls | Dashboard |
| spend | daily budget × days | — | Spend |
| cost per call / lead / booking | spend ÷ calls / leads / bookings | calls / leads / bookings | Spend |
| return on spend | booked revenue ÷ spend | spend | Spend |
| Good / OK / Poor / no-conversation share | band count ÷ answered | answered calls | Agents / Scoring |

- **Confidence**: every rate gets the shared spec 3 badge from its denominator and the
  missing-outcome count of its calls. Counts and sums get no badge, as on the other pages.
- **Rationale**: The owner chose "follow the grouping" for non-lead share, so a by-agent answer
  matches the Agents page and every other grouping matches Dashboard and Spend. The reading
  sentence names the denominator used.

## R4. Spend in questions **(owner for unattributable groupings)**

- **Decision**: Spend is the spec 2 estimate: daily budget × days in the period. The period is
  the selected date range clipped to the data, or the data's full period when no dates are set.
  - **Campaign, channel, location**: spend is computed per row, as on the Spend page.
  - **Day and week**: each row gets the sum of paid daily budgets × the row's days inside the
    period.
  - **Agent, agent type, outcome**: spend-based rows show a dash with the note "Spend isn't
    tracked by agent" (or "by agent type" or "by outcome") (owner).
  - **Filters**: campaign, channel and location filters narrow the campaigns counted. Filters
    on agent type, outcome or answered narrow only the calls. Spend then stays the campaigns'
    spend, and the reading says so.
- **Rationale**: Only campaigns carry budgets. A dash with a reason matches the existing
  `Figure.note` pattern.
- **Alternatives**: Refusing the reading, or splitting spend by call share. Splitting gives
  estimates no other page shows.

## R5. Data state for saved readings and takeaways **(owner)**

- **Decision**: Ingestion adds `GET /data-state`. It returns the ID and time of the latest
  upload that finished, whether by Merge or Replace. Every upload changes it, even one whose
  rows were all repeats. Saved readings and takeaways are keyed by it.
- **Rationale**: Exact and cheap, with no full data read. The spec's assumption says the data
  state changes whenever a file is uploaded.
- **Alternatives**: A hash of the data (costs a full read on every request).

## R6. Reading a question with Claude

- **Decision**: The AI service uses `ModelClient.parse` with structured output. The output model
  is `ModelReading`, which is either:
  - a structured question: metric key, grouping, filters as names, date range, version mode,
    sort, limit and `notes` (how vague words were read); or
  - `unsupported` with a plain reason.

  The system prompt gives the allowed list, the known names, the data date range and today's
  rule for "last month" (the last full calendar month in the data). It states that the model
  picks only from the list and never writes numbers. The question text is passed as data in
  the user turn, capped at 500 characters before sending. `max_tokens` is 1,000.
- **Validation after the model**:
  1. The metric, grouping and sort must be from the list, or the result is `unreadable`.
  2. Every filter name must match a known name, ignoring case and spaces. Names that don't
     match are reported with up to 3 closest names (R8), and no answer is computed.
  3. Dates are clipped to the data. If nothing matches, the answer says "No calls match this
     question" and names the data's date range.
- **Unreadable answers**: a wrong shape, a cut-off answer or a refusal is shown as "The AI
  couldn't read that question. Try rephrasing it." The call is still logged with its cost.
- **Rationale**: The model only picks. The app checks and computes (FR-302, FR-303, FR-307). The
  question text is data, and there are no tools, so it cannot cause any action.

## R7. Model and cost **(owner model choice)**

- **Decision (updated 2026-12-30, constitution v1.1.0)**: a model per purpose (FR-327).
  Question readings and call summaries default to `claude-haiku-5-5`; takeaways stay on
  `claude-sonnet-5-6`. `AI_MODEL` sets every purpose, `AI_MODEL_<PURPOSE>` one.
- **Why**: before the change every purpose ran on Sonnet, and the bulk purposes cost the most:
  call summaries 18,049 calls ($83.73), question readings 3,571 ($33.62). On the golden set
  (docs/evals.md, run 2026-12-30 for $0.23) Haiku passed 12/12 questions and 5/5 summaries, the
  same as Sonnet, at about a twentieth of the cost (questions $0.005 vs $0.090).
- **Written justification for the costlier tier (takeaways)**: owner decision; takeaways are few
  (100 calls, $4.39 so far) and are read by the marketer as advice. Haiku passed 2/2 takeaway
  pages too, so takeaways can move once a bigger set confirms it.
- **Previous decision**: one model, Sonnet, for every purpose (owner decision of 2026-12-29).
- **Rough cost per uncached request** ($2 / $10 per million input / output tokens):

  | Request | Input tokens | Output tokens | Cost |
  |---------|--------------|---------------|------|
  | Question reading | ~3,000 | ~300 | ~$0.01 |
  | Takeaways | ~3,000 | ~800 | ~$0.015 |
  | Call summary | ~1,500 | ~400 | ~$0.007 |

- **Bound**: the existing guard reserves worst-case cost from `max_tokens` before each call, and
  only the $250 cap applies (FR-323).
- **Total**: demonstrating everything (20-question set, a few takeaways and 10 summaries) costs
  well under $1, against SC-307's $10.

## R8. Closest-name suggestions

- **Decision**: `names.py` uses the standard library's `difflib.get_close_matches` (cutoff 0.6,
  up to 3) over the known names for the filter's field, after ignoring case and spaces.
  Channels match on display name or key, campaigns on name or ID, agents on name or ID.
- **Rationale**: Deterministic, no dependency, easy to test (FR-307).

## R9. Takeaways: figures, prompt and check **(owner for figure source)**

- **Figure source**: the UI posts only `{page, version_mode}`. The AI service fetches
  `/metrics/summary` (Dashboard) or `/metrics/spend` (Spend) from Analytics. It flattens the
  view into named figures `{id, label, kind, value}`, where kind is percent, money, count,
  seconds or ratio. It sends Claude these figures only, never call rows (FR-314).
- **Output**: 3 to 5 takeaways, each with `statement`, `next_step` and `cited`
  (`[{figure_id, shown_value}]`). `max_tokens` is 1,500.
- **Check (FR-316)**: each cited `figure_id` must exist, and `shown_value` must equal one of that
  figure's allowed display forms:

  | Kind | Allowed display forms |
  |------|-----------------------|
  | percent | 1 decimal or whole number (41.2% or 41%) |
  | money | to the cent or the whole dollar, with or without commas ($1,234.56 or $1,235) |
  | count | exact |
  | seconds | the UI's m:ss form or whole seconds |
  | ratio (return on spend) | 2 decimals or 1 decimal |

  Every number written in `statement` must also be one of its cited figures' display forms
  (now in FR-316, owner, analysis I3). A takeaway with any failure is dropped. If fewer than 3 remain, the result is `unchecked`, shows
  no takeaways and says the answer could not be checked.
- **Cache (FR-317)**: keyed by page, version mode and data state. Only `ok` results are saved.
  A repeat returns the saved set with `cached: true` and `cost_usd: 0`. An `unchecked` result is
  not saved, so the next press retries (owner, analysis A1).
- **Rationale**: Fetching in the service means the UI cannot change what the AI sees. Checking
  the statement's numbers too means 100% of figures shown come from the page (SC-304).
- **Alternatives**: The UI sends the figures it shows. Then the check would rely on figures the
  UI supplied.

## R10. Call summaries

- **Input (FR-319)**: the AI service gets the call's versions from Ingestion
  (`GET /call-versions?call_id=`) and picks the latest by `updated_at`. It gets the
  conversation (`GET /conversations/{call_id}`) and the agent's type (`GET /agents`). It sends
  only the transcript, the steps, the objection flag, the outcome, the duration and the agent
  type. The caller hash and the tracking number are never placed in the prompt, and a test
  checks for their absence.
- **Output**: `summary` (1 to 2 sentences), `went_well` and `could_be_better` (each 1 to 3 short
  items). `max_tokens` is 800.
- **Cache (FR-320)**: keyed by `call_id` and the latest `updated_at`. A newer version makes a
  fresh summary.
- **No conversation**: Analytics' `CallHistory` gains `has_conversation` so the UI can hide the
  button. The AI service also returns 404 with "No conversation data for this call."

## R11. AI spend report and export **(owner)**

- **Page data**: `GET /ai/spend` returns the following, computed from `cost_log` plus
  `AI_SPEND_OFFSET_USD`:
  - all five purposes, always listed, with zeros where unused (FR-311, analysis I2);
  - the total, the app-logged amount, the outside-spend line, the cap and the amount left;
  - a breakdown by purpose and by model (calls, input tokens, output tokens, cost);
  - the 20 most recent entries.
- **Rounding**: the stored costs are summed at full precision, then rounded to the cent once
  per figure.
- **Markdown**: `GET /ai/spend/report.md` renders the same object as dated markdown, with a
  `Content-Disposition: attachment; filename="ai-spend.md"` header for the "Download report"
  button.
- **Command**: `scripts/export_ai_spend.py` (stdlib only) fetches that markdown and writes
  `docs/ai-spend.md`. `make ai-spend` runs it.
- **Rationale**: One renderer means the page, the button and the file cannot differ (FR-312,
  SC-303). The page needs no key (FR-313).
- **Alternatives**: The script reads `ai.db` directly (a second renderer, and a second reader of
  the AI service's data).

## R12. Purposes and the cost log

- **Decision**: The purpose values are `judge`, `rewrite`, `question`, `insights` and
  `call_summary`. Plain labels ("Questions", "AI takeaways", "Call summaries", "AI judge",
  "Transcript rewrite") come with the spend report. Every new call goes through the existing
  `Budget.reserve` and `record_usage`, so fallback models get their own rows (FR-321, FR-322).
  Logged rows are never deleted.

## R13. Key-off and cap behaviour

- **Key off**: every new AI route returns 409 with the matching message: "AI questions are off.
  Add a Claude key to turn them on." / "AI takeaways are off. …" / "AI summaries are off. …".
  The UI reads `/ai/status` (`ai_enabled`) to show the message in place of the button before
  any press. The spend route works with no key.
- **Cap flag**: `AiStatus` gains `cap_reached` (true when logged spend + offset ≥ $250). Spec 4
  buttons use it. They never use `limit_reached`, which is also true when spec 3's $15 judge
  limit is hit (analysis I1).
- **Cap reached**: 409 with "AI spend has reached the $250 cap. Nothing else will be sent."
  Saved results are still returned with no call.
- **AI service down**: the gateway returns 502 naming "AI". The UI shows "can't reach" with "Try
  again". The dropdowns still work through Analytics (FR-324).

## R14. UI

- **Navigation (owner)**: Upload data · Dashboard · Ask a question · Spend · Agents · Paths ·
  Scoring · Call history · AI spend.
- **Ask page**: a question box (1 to 500 characters, with a counter) and the reading sentence.
  The reading panel has dropdowns for metric, grouping, each filter, dates, version mode, sort
  and top N, filled from `GET /query/options`. Below are the answer table (label, value,
  "N of M" and a badge) and a Recharts bar chart when there is a grouping. Unsupported and
  unknown-name results show their message, examples or suggestions, and no numbers.
- **Takeaways component**: shared by Dashboard and Spend.
- **Summary**: shown inline in Call history.
- **Labels**: every AI block carries an "AI-written" label (FR-325).
- **Formatting**: by metric kind, in `format.ts` (percent at 1 decimal, money to the cent,
  seconds as m:ss).
