# Inbound Call Performance Dashboard

A local web app for marketers. Upload call, campaign and location CSV files, see how inbound
calls perform (answer rate, booking rate, outcomes, revenue, calls per day, calls per campaign), see what the
marketing spend bought (cost per lead, return on spend, and how much spend drew callers who were
not real prospects), compare human and AI agents, see which conversation paths lead to
bookings, score calls Good / OK / Poor, ask your own questions about the calls, and open any
call to see how it changed over time.

AI is optional. Everything works without a key. With a Claude key in `.env`, the app can also:

- read questions typed in plain English on the **Ask a question** page;
- write 3 to 5 plain-English takeaways on the Dashboard, Campaign spend, Agents, Call steps and Call quality
  pages, in a panel that opens on the right, each checked against the page's figures;
- summarise a call in Find a call (what happened, what went well, what could be better);
- score a sample of calls with an AI judge on the Call quality page.

The **AI spend** page shows what all of this has cost against a $250 cap, and works with no
key.

## Quick start

Prerequisites: **Python 3.11** with [`uv`](https://docs.astral.sh/uv/), and **Node.js** with npm.

```bash
./run.sh        # or: make dev
```

This installs every dependency, starts all services and the UI, and prints the address. Open
**http://localhost:5173**, then:

1. **Upload data:** upload `sample-data/locations.csv`, `campaigns.csv` and `calls.csv`, then
   `conversations.csv` and `agents.csv` for the Agents, Call steps and Call quality pages. Choose *Merge*
   or *Replace* for each. Each upload reports rows loaded, repeats ignored, rows skipped and
   rows loaded with a warning.

   ![Upload data: one card per file, each with Merge or Replace](docs/screenshots/upload.jpg)
2. **Dashboard:** the numbers for the latest version of each call (5,000 calls for the sample
   data; every page counts each call once, using its latest update).

   ![Dashboard: total calls, answer rate, booking rate, revenue and calls by outcome for 5,000 calls](docs/screenshots/dashboard.jpg)

   With a key, the *AI takeaways* button opens a panel on the right and writes 3 to 5 next
   steps from the page's figures, each tagged with the figures it uses. The same button is on
   the Campaign spend, Agents, Call steps and Call quality pages.

   ![AI takeaways panel on the Dashboard with checked next steps](docs/screenshots/ai-takeaways.jpg)
3. **Ask a question:** type a question such as "What was the cost per lead for each
   campaign?", click one of the sample questions, or pick from *Browse questions* (42 ready-made
   questions in 7 topics). The AI reads it, the app computes the answer, and the page shows how
   it read the question as dropdowns. Change any dropdown to re-ask without AI (the dropdowns
   work with no key).

   ![Ask a question: cost per lead by campaign, answered in the side panel with the AI reading and the computed table](docs/screenshots/ask-a-question.jpg)
4. **Campaign spend:** estimated spend (daily budget × days in the data: $85,800.00 over 60 days for the
   sample) by campaign, channel and location, with cost per call, lead and booking, return on
   spend, and the share and dollars that went to "Not qualified" callers. Rows above the average
   non-lead share are tagged.

   ![Campaign spend: spend on non-leads by campaign over 60 days](docs/screenshots/spend.jpg)
5. **Agents:** human agents compared with AI agents, then each agent's booking and lead rates.

   ![Agents: human and AI agents compared on booking and lead rates](docs/screenshots/agents.jpg)
6. **Call steps:** the most common step sequences and how often each one ends in a booking, plus
   how each step changes the booking rate. Filter by all, human or AI agents.

   ![Call steps: most common conversation step sequences and their booking rates](docs/screenshots/paths.jpg)
7. **Call quality:** every answered call banded Good, OK or Poor by plain rules. With a key, *Score
   a sample with AI* runs the AI judge on 100 calls (judge spend is capped at $15).

   ![Call quality: Good, OK and Poor bands with AI judge agreement](docs/screenshots/scoring.jpg)
8. **Find a call:** type a call ID such as `c_000113` to see each version and what changed.
   With a key, *Summarise this call* gives a short AI summary for calls with a conversation.

   ![Find a call for c_000113: versions, what changed, and the AI summary](docs/screenshots/call-history-summary.jpg)
9. **AI spend:** total AI spend against the $250 cap (including any spend outside the app),
   broken down by purpose and model, the 20 newest AI calls, and *Download report*.

   ![AI spend: total against the $250 cap and spend by purpose](docs/screenshots/ai-spend.jpg)

Every rate carries a High / Medium / Low confidence badge based on how many calls are behind it
and how many have no outcome yet.

### Turning on AI (optional)

Add your Claude key to `.env` in the repository root (it is gitignored, never commit it):

```bash
ANTHROPIC_API_KEY=your-key-here
```

Then restart with `./run.sh`. Only the AI service reads the key. It never appears in logs or
responses. Every AI call is logged with its tokens and cost. All AI calls stop at a $250 project
cap. If you spent money outside the app, set `AI_SPEND_OFFSET_USD` to count it toward the cap.
Repeated questions, takeaways and summaries on unchanged data are saved and cost nothing.
Details: [AI service README](services/ai/README.md).

To write the AI spend breakdown to `docs/ai-spend.md`, run `make ai-spend` while the app is
running. It gives the same figures as the page's *Download report* button.

Each AI purpose has its own model: bulk work (call summaries, question readings) runs on Haiku
5.5, and the judge and takeaways on Sonnet 5.6. A golden eval set checks the choice before a
prompt or model changes; the latest results are in [docs/evals.md](docs/evals.md).

Press `Ctrl+C` in the terminal to stop everything, or run `./stop.sh` (or `make stop`) from any
terminal. It stops this app's processes and frees ports 8000, 8001, 8002, 8003 and 5173. If another
program is using one of those ports, it is named and left alone; `./stop.sh --force` stops it too.

## Deploying

One server with Docker Compose: `cp .env.example .env`, set `SITE_ADDRESS` (your domain, for
automatic HTTPS) and `BASIC_AUTH_USER` / `BASIC_AUTH_PASSWORD`, then `docker compose up -d
--build`. Caddy serves the UI, proxies `/api` to the gateway and asks for the login; the Python
services are not published. Full steps, backups and limits: [docs/deploy.md](docs/deploy.md).

## Tests

```bash
make test       # pytest in each service, then Vitest in the frontend
```

## Architecture

![Architecture: the React UI calls only the gateway, which forwards to Ingestion, Analytics and the optional AI service](docs/architecture.svg)

The browser calls only the gateway, which forwards each request with a per-route timeout
(uploads 60 s, metrics and history 10 s, AI status and spend 10 s, AI features 60 s, AI judge
240 s). Ingestion owns the SQLite data. Analytics computes every figure and stores nothing. The
optional AI service holds the Claude key, its saved answers and the cost log.

**Technical overview:** [docs/technical-overview.html](docs/technical-overview.html) covers the
architecture and rejected alternatives, data model and freshness, messy data, failure modes,
testing, scaling and AI cost. Open it in a browser after cloning, or view the hosted copy:
[Call dashboard technical design](https://claude.ai/artifact/R3GpDR5iDDA7Df7FbjHhKw).

- **Microservices with separate data.** Ingestion stores the uploaded data; the AI service
  stores only its verdicts, saved AI answers and cost log. Services talk over REST and
  never import each other's code.
- **Thin UI.** The UI holds no business logic. It shows what the gateway returns, and its API
  types are generated from the gateway's OpenAPI spec.
- **One error shape** everywhere: `{"message": "...", "details": {...}}`. Invalid input gives
  `422`; a service that is down or too slow gives `502`, and the UI shows a "Try again" button.

Each part has its own README:
[ingestion](services/ingestion/README.md) ·
[analytics](services/analytics/README.md) ·
[gateway](services/gateway/README.md) ·
[ai](services/ai/README.md) ·
[frontend](frontend/README.md).

## Project layout

| Path | What it is |
|------|------------|
| `services/ingestion/` | Upload checks and SQLite storage (FastAPI) |
| `services/analytics/` | Metric and history calculations (FastAPI) |
| `services/gateway/` | Single API for the UI (FastAPI) |
| `services/ai/` | Optional AI features (judge, questions, takeaways, summaries), AI spend report and cost log (FastAPI, Anthropic SDK) |
| `frontend/` | React + TypeScript UI (Vite, Recharts) |
| `sample-data/` | Sample calls (5,411 rows, 5,000 calls), campaigns (12), locations (8), conversations (3,945, one per answered call) and agents (32) |
| `scripts/export_openapi.py` | Exports each service's OpenAPI spec and builds the gateway's |
| `scripts/generate_conversations.py` | Rebuilds `sample-data/conversations.csv` from the calls (same output every run) |
| `scripts/rewrite_transcripts.py` | One-off: had the AI rewrite 132 sample transcripts (already done and committed) |
| `scripts/export_ai_spend.py` | Writes the AI spend report to `docs/ai-spend.md` (`make ai-spend`) |
| `scripts/run_evals.py` | Paid: runs the golden eval set on chosen models and writes `docs/evals.md` (needs `--yes-spend`) |
| `specs/001-call-data-dashboard/` | Spec 1: upload, cleaning, dashboard, call history |
| `specs/002-spend-nonlead-view/` | Spec 2: Campaign spend page (spend, cost per result, non-leads) |
| `specs/003-agent-analysis-scoring/` | Spec 3: Agents, Call steps and Call quality pages, AI judge, confidence badges |
| `specs/004-ai-questions-insights/` | Spec 4: Ask a question, AI spend page and export, AI takeaways, call summaries |
| `run.sh`, `Makefile` | Run and developer commands |
| `CHANGELOG.md` | What changed in each spec, grouped by Spec Kit step |

## Developer commands

| Command | What it does |
|---------|--------------|
| `make dev` | Same as `./run.sh` |
| `make stop` | Same as `./stop.sh`: stop the app and free its ports (`./stop.sh --force` also stops other programs on those ports) |
| `make test` | All backend and UI tests |
| `make openapi` | Refresh `services/*/openapi.json` (the gateway spec copies the services' operations and schemas) |
| `make typegen` | Regenerate `frontend/src/api/types.ts` from the gateway spec |
| `make ai-spend` | Write the AI spend report to `docs/ai-spend.md` (the app must be running) |

After changing an API, run `make openapi` then `make typegen`.

## Configuration

Defaults work out of the box. Override these with environment variables if needed:

| Variable | Default | Used by |
|----------|---------|---------|
| `INGESTION_PORT`, `ANALYTICS_PORT`, `GATEWAY_PORT`, `AI_PORT`, `UI_PORT` | 8001, 8002, 8000, 8003, 5173 | `run.sh` |
| `INGESTION_DB_PATH` | `services/ingestion/data/ingestion.db` | Ingestion |
| `INGESTION_URL` | `http://localhost:8001` | Analytics, gateway |
| `ANALYTICS_URL` | `http://localhost:8002` | Gateway, AI |
| `AI_URL` | `http://localhost:8003` | Analytics, gateway, `scripts/export_ai_spend.py`, `scripts/run_evals.py` |
| `ANTHROPIC_API_KEY` | none (AI off) | AI service only; put it in `.env` |
| `AI_MODEL`, `AI_MODEL_<PURPOSE>` | per purpose: Haiku 5.5 for summaries, questions and rewrites; Sonnet 5.6 for judge and takeaways | AI service ([details](services/ai/README.md#configuration)) |
| `AI_SPEND_OFFSET_USD` | `0` | AI service: spend outside the app, counted toward the $250 cap |
| `AI_DB_PATH` | `services/ai/data/ai.db` | AI service |
| `VITE_GATEWAY_URL` | `http://localhost:8000` | UI |

To start again with no data, stop the app and delete `services/ingestion/data/ingestion.db`.

## Data rules in brief

- **Call versions.** Every version of a call is kept, identified by call ID plus update time.
  Re-uploading the same file with *Merge* changes nothing.
- **Bad rows.** They are skipped, each with its spreadsheet line number and a plain reason.
  Rows that look odd but are usable are loaded with a warning: a booked call without revenue, or
  a campaign or location that isn't loaded yet.
- **Uploads are all-or-nothing per file.** A file that is empty, not a CSV, or missing columns
  is rejected whole.
- **Denominators.** Every rate, share and average on the dashboard shows what it was divided by.
- **Spend is an estimate.** Daily budget × days from the first to the last call. Totals cover paid
  campaigns only; location spend splits each campaign's budget by its share of calls.
- **Non-leads are never dropped.** "Not qualified" calls stay in every count; their share is
  divided by all calls.
- **Conversations and agents add, never change.** Uploading them adds the Agents, Call steps and
  Call quality pages; Dashboard and Campaign spend numbers stay exactly the same.
- **Scoring rules.** Key steps are identify need, qualify and offer booking, plus handle
  objection when the caller objected. Good = booked or qualified lead with every key step;
  OK = at least two key steps, or a qualified lead; Poor = everything else.

Full details: [spec](specs/001-call-data-dashboard/spec.md) ·
[data model](specs/001-call-data-dashboard/data-model.md) ·
[quickstart](specs/001-call-data-dashboard/quickstart.md). Campaign spend page:
[spec](specs/002-spend-nonlead-view/spec.md) ·
[data model](specs/002-spend-nonlead-view/data-model.md) ·
[quickstart](specs/002-spend-nonlead-view/quickstart.md). Agents, Call steps and Call quality:
[spec](specs/003-agent-analysis-scoring/spec.md) ·
[data model](specs/003-agent-analysis-scoring/data-model.md) ·
[quickstart](specs/003-agent-analysis-scoring/quickstart.md).

## Claude Code skills in this repo

The repository ships Claude Code skills in [`.claude/skills/`](.claude/skills/). Open the repo
in Claude Code and type the slash command to run one.

**Testing skills** (written for this project):

| Command | What it does |
|---------|--------------|
| `/test-unit [ai \| analytics \| gateway \| ingestion]` | Runs the unit tests of one backend service, or all four. Offline; never calls the real model. |
| `/test-api [service] [live]` | Runs the offline API and contract tests. With `live`, also checks the running app's endpoints against the sample-data figures from the spec quickstarts (`live_check.py`; no paid AI call). |
| `/test-ui [filter]` | Runs the frontend Vitest page and component tests, the TypeScript check and the production build, with mocked gateway responses. |
| `/test-e-e <suite \| all \| list> [paid]` | Tests the running dashboard end to end in a real browser (Claude in Chrome), with suites such as `upload`, `dashboard`, `spend`, `agents` and `call-history`. Steps that cost money run only with `paid`. Suites that change data restore the sample data afterwards. |

**Spec Kit skills** (from [GitHub Spec Kit](https://github.com/github/spec-kit), used to build
each feature from spec to code; the specs are in [`specs/`](specs/)):

| Command | What it does |
|---------|--------------|
| `/speckit-constitution` | Creates or updates the project principles in `.specify/memory/constitution.md`. |
| `/speckit-specify` | Writes a feature spec from a plain-language description. |
| `/speckit-clarify` | Asks up to 5 targeted questions about gaps in the spec and records the answers in it. |
| `/speckit-plan` | Produces the implementation plan, research notes, data model, contracts and quickstart. |
| `/speckit-tasks` | Breaks the plan into an ordered, dependency-aware `tasks.md`. |
| `/speckit-checklist` | Generates a checklist that tests the quality of the requirements in a chosen area. |
| `/speckit-analyze` | Checks spec, plan and tasks for consistency and coverage gaps without changing files. |
| `/speckit-implement` | Works through `tasks.md` phase by phase and ticks off finished tasks. |
| `/speckit-converge` | Compares the code with the spec, plan and tasks and adds any unbuilt work as new tasks. |
