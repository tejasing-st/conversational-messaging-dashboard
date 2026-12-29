# AI service (port 8003)

Runs the optional AI judge for the Scoring page, ran the one-off rewrite of the sample
transcripts, and keeps a log of every AI call and what it cost. It is the only part of the app
that holds the Claude key. The rest of the app works without it: with no key, the Scoring page
still shows the rule-based bands and says "AI scoring is off. Add a Claude key to turn it on."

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
| `AI_MODEL` | `claude-sonnet-5-6` | Model for the judge and the rewrite |
| `AI_SPEND_OFFSET_USD` | `0` | AI spend made outside this app, counted toward the $250 cap |
| `ANALYTICS_URL` | `http://localhost:8002` | Where the judge sample comes from |
| `INGESTION_URL` | `http://localhost:8001` | Where calls and conversations come from |
| `AI_DB_PATH` | `services/ai/data/ai.db` | SQLite file for judge results and the cost log (gitignored) |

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
| GET | `/ai/status` | Whether AI is on, the model, judge spend and limit, total spend and cap |
| POST | `/ai/judge-runs` | Judges the sample. Calls already scored for the same version are skipped, so a repeat run costs nothing. Answers `409` with no key |
| GET | `/ai/judge-summary` | Stored verdicts for the current sample. Analytics reads it. Never calls the model |
| POST | `/ai/rewrites` | Rewrites up to 120 transcripts. Used only by `scripts/rewrite_transcripts.py`. Answers `409` with no key |
| GET | `/ai/cost-log` | Every AI call, newest first: time, model, purpose (`judge` or `rewrite`), tokens in and out, cost |

When Analytics, Ingestion or Claude cannot be reached, a route answers `502` with a message
that names the service. The gateway exposes `/ai/status` and `POST /ai/judge-runs` to the UI. It
does not expose `/ai/rewrites` or `/ai/cost-log`.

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
  open reservations would pass $250.
- **After each call.** The real token usage is logged and priced, and the log row replaces the
  reservation. A server-side fallback model gets its own row at its own price. A model that is
  not in the price table is priced at the highest listed rate.

## Transcript rewrite (done once)

`scripts/rewrite_transcripts.py` took every 30th answered sample call by call ID, 132 calls in
all. It sent them to `POST /ai/rewrites` and saved the new transcripts into
`sample-data/conversations.csv`. Steps, outcome and the objection flag go in as instructions.
They are never returned, so they cannot change.

The run on 2026-12-29 used `claude-sonnet-5-6`. It rewrote all 132 transcripts and cost
**$0.8638** (98,766 input and 66,628 output tokens), as logged in `/ai/cost-log`. The result is
committed, so normal runs never repeat this step.
