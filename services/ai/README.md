# AI service (port 8003)

Runs every AI feature in the app and keeps a log of every AI call and what it cost:

- the AI judge on the Scoring page (spec 3);
- reading marketers' questions on the Ask a question page (spec 4);
- plain-English takeaways on the Dashboard and Spend pages (spec 4);
- one-click call summaries in Call history (spec 4);
- the AI spend report and its markdown download (spec 4; works with no key);
- the one-off rewrite of the sample transcripts (spec 3, already done).

It is the only part of the app that holds the Claude key. The rest of the app works without it.
With no key, each AI feature says it is off (for example "AI questions are off. Add a Claude key
to turn them on.") and every non-AI view keeps working.

## Run

`./run.sh` from the repository root starts it with the other services. To run it alone:

```bash
cd services/ai
uv run uvicorn ai.main:app --port 8003
```

Tests (`uv run pytest`) use a fake model client. No test calls the real model.

## Configuration

| Variable | Default | Meaning |
|----------|---------|---------|
| `ANTHROPIC_API_KEY` | none | Claude key. With no key, AI is off |
| `AI_MODEL` | none | When set, one model for every purpose (overrides the defaults below) |
| `AI_MODEL_<PURPOSE>` | see below | Model for one purpose, e.g. `AI_MODEL_CALL_SUMMARY`; wins over `AI_MODEL` |
| `AI_SPEND_OFFSET_USD` | `0` | AI spend made outside this app, counted toward the $250 cap |
| `ANALYTICS_URL` | `http://localhost:8002` | Judge sample, question options and answers, page figures |
| `INGESTION_URL` | `http://localhost:8001` | Where calls and conversations come from |
| `AI_DB_PATH` | `services/ai/data/ai.db` | SQLite file for judge results, saved readings, takeaways, summaries and the cost log (gitignored) |

Default model per purpose (constitution V: bulk work on the cheapest suitable model):

| Purpose | Default model | Why |
|---------|---------------|-----|
| `call_summary` | `claude-haiku-5-5` | Bulk; passed 5/5 on the golden set, same as Sonnet |
| `question` | `claude-haiku-5-5` | Bulk; passed 12/12, same as Sonnet, at ~1/20 of the cost |
| `rewrite` | `claude-haiku-5-5` | One-off bulk job |
| `judge` | `claude-sonnet-5-6` | Owner decision (more careful reading) |
| `insights` | `claude-sonnet-5-6` | Owner decision (advice the marketer reads) |

Haiku has no server-side refusal fallback, so requests to it leave out the fallback settings.

Each value is read from the environment first. If a value is not set there, the service reads
it from the repository's `.env` file. `.env` is gitignored. To turn AI on, add one line to it:

```bash
ANTHROPIC_API_KEY=your-key-here
```

The key is never logged, printed or returned by any route. It is also left out of the
settings' `repr`.

## Endpoints

| Method | Path | What it does |
|--------|------|--------------|
| GET | `/health` | `{"status": "ok"}` |
| GET | `/ai/status` | Whether AI is on, the main model and the model per purpose (`models`), judge spend and limit, total spend and cap, `cap_reached` (spec 4 screens use this, not `limit_reached`) |
| POST | `/ai/judge-runs` | Judges the sample. Calls already scored for the same version are skipped, so a repeat run costs nothing. Answers `409` with no key |
| GET | `/ai/judge-summary` | Stored verdicts for the current sample. Analytics reads it. Never calls the model |
| POST | `/ai/rewrites` | Rewrites up to 120 transcripts. Used only by `scripts/rewrite_transcripts.py`. Answers `409` with no key |
| GET | `/ai/cost-log` | Every AI call, newest first: time, model, purpose (`judge`, `rewrite`, `question`, `insights` or `call_summary`), tokens in and out, cost |
| POST | `/ai/questions` | Body `{question, version_mode}`. Reads the question into a structured question and gets the answer from Analytics `POST /query`. Status `answered`, `unsupported`, `unknown_names` or `unreadable`. `422` over 500 characters |
| POST | `/ai/takeaways` | Body `{page: dashboard\|spend, version_mode}`. Fetches that page's figures from Analytics and returns 3 to 5 checked takeaways, or `unchecked` |
| POST | `/ai/call-summaries` | Body `{call_id}`. Summary, what went well and what could be better for the call's latest version. `404` for an unknown call or a call with no conversation |
| GET | `/ai/spend` | The AI spend report: logged, outside, total, cap, left; by purpose (always all five) and by model; the 20 newest calls. Works with no key |
| GET | `/ai/spend/report.md` | The same report as a markdown download (`Content-Disposition: attachment; filename="ai-spend.md"`), including "Answer quality by purpose" |
| POST | `/ai/evals` | Body `{models: [...]}` (1 to 3 IDs from the price table). Runs the golden eval set on each model, logs every call as purpose `eval`, returns pass counts, cost and time. Paid; `409` with no key, `422` for an unknown model |

When Analytics, Ingestion or Claude cannot be reached, a route answers `502` with a message
that names the service. With no key the AI feature routes answer `409` with the feature's "off"
message; at the $250 cap they answer `409` with "AI spend has reached the $250 cap. Nothing else
will be sent." The gateway exposes every route above except `/ai/rewrites`, `/ai/cost-log`,
`/ai/judge-summary` and `/ai/evals`.

## Spec 4 features

- **Questions.** The model sees only the question (capped at 500 characters), the allowed list
  from Analytics `GET /query/options` (19 metrics, 9 groupings, filters), the known names and
  the data's date range. It only picks; it never writes numbers. The service checks the pick,
  matches names to keys ignoring case and spaces (with up to 3 close suggestions for unknown
  names, from `difflib`), and asks Analytics for the answer. A write-style question ("delete
  the Social Ads campaign") is answered as unsupported. `max_tokens` 1,000.
  One message can hold up to 3 questions (FR-302a): the same call returns one reading per
  question, the first result carries the others in `parts`, each with the `question` it answers,
  and a note covers any past the 3rd. Prompt version `question-v2`.
- **Takeaways.** The service flattens the page's view into named figures and sends only those.
  Every cited value, and every number in each statement, must equal one of the cited figures'
  display forms (percent at 1 decimal or whole, money to the cent or whole dollar, counts
  exactly, durations as m:ss, "5m 14s" or whole seconds, ratios at 2 or 1 decimals). Takeaways
  that fail are dropped; fewer than 3 left gives `unchecked`. `max_tokens` 1,500.
- **Call summaries.** The model sees only the transcript, steps, objection flag, outcome,
  duration and agent type. The caller hash and tracking number are never sent. `max_tokens` 800.
- **Saved answers** (so repeats cost $0.00 and say `cached: true`):

  | Feature | Saved per | Not saved |
  |---------|-----------|-----------|
  | Questions | question text (case and spacing ignored) + version mode + data state + prompt version | messages where every reading is `unreadable` |
  | Takeaways | page + version mode + data state | `unchecked` results |
  | Summaries | call ID + latest `updated_at` | unusable answers |

  The data state is the latest upload's ID from Ingestion `GET /data-state`, so any new upload
  makes fresh answers.
- **AI spend export.** `make ai-spend` (with the app running) writes `docs/ai-spend.md` using
  `scripts/export_ai_spend.py`. The page, its "Download report" button and the file all use
  one renderer, so their figures match to the cent.

## How the judge works

- **Sample.** Analytics picks 100 calls. The sample is balanced across the Good, OK and Poor
  bands, has at least 20 AI-agent calls, and is the same on every run. It always uses the
  latest version of each call.
- **Model call.** The model sees the transcript, the steps and the call details. It answers
  Good, OK or Poor plus a one-sentence reason, in a fixed structured format.
- **Parallel calls.** Up to 8 calls are judged at a time.
- **Unusable answers.** A refusal, a cut-off answer or a wrong format is saved as failed, with a
  plain reason. Failed calls are retried on the next run.
- **Agreement.** Results are cached by call ID and version. Analytics works out the agreement
  rate between the judge and the rules.

## Guards and cost

- **Before each call.** The service reserves a worst-case cost under a lock. It estimates input
  tokens from the text length × 1.3 and adds the full `max_tokens` of output.
- **Judge limit: $15.** Judge calls stop when judge spend plus open reservations would pass
  $15. Results so far are kept.
- **Project cap: $250.** All AI calls stop when logged spend plus `AI_SPEND_OFFSET_USD` plus
  open reservations would pass $250. Spec 4 features have no limit of their own; only this cap
  applies.
- **After each call.** The real token usage is logged and priced, and the log row replaces the
  reservation. A server-side fallback model gets its own row at its own price. A model that is
  not in the price table is priced at the highest listed rate.
- **Quality on every row.** Each cost-log row also records the prompt version
  (`PROMPT_VERSION` in each feature module, e.g. `summary-v1`), how long the call took and its
  stop reason. The spend report's "Answer quality by purpose" table shows unusable answers,
  average seconds and the prompt versions seen. Rows logged before this change have none.

## Golden eval set

`evals/golden.json` holds 12 questions (two out of scope), 5 calls to summarise, 6 judge labels
(two per band) and 2 takeaway pages. Run it before changing a prompt or a purpose's model:

```bash
python3 scripts/run_evals.py --yes-spend --models claude-haiku-5-5,claude-sonnet-5-6
```

It refuses to run without `--yes-spend`, writes `docs/evals.md`, and every call goes through the
$250 cap. The run on 2026-12-30 cost $0.23: Haiku passed 25/25 cases, Sonnet 23/25 (two judge
cases read as OK where the rule label is Good). Bump the module's `PROMPT_VERSION` when its
prompt changes.

## Transcript rewrite (done once)

`scripts/rewrite_transcripts.py` took every 30th answered sample call by call ID, 132 calls in
all. It sent them to `POST /ai/rewrites` and saved the new transcripts into
`sample-data/conversations.csv`. Steps, outcome and the objection flag go in as instructions.
They are never returned, so they cannot change.

The run on 2026-12-29 used `claude-sonnet-5-6`. It rewrote all 132 transcripts and cost
**$0.8638** (98,766 input and 66,628 output tokens), as logged in `/ai/cost-log`. The result is
committed, so normal runs never repeat this step.
