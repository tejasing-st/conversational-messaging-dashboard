# Quickstart: Agent Analysis and Scoring

Validation guide proving spec 3 works end-to-end. Contracts: [contracts/](./contracts/).
Rules: [data-model.md](./data-model.md). Run and test commands as in
[spec 1's quickstart](../001-call-data-dashboard/quickstart.md): `./run.sh`, `make test`,
`./stop.sh`. `run.sh` now also starts the AI service (port 8003).

## Setup

1. For the AI scenarios, put `ANTHROPIC_API_KEY=...` in the repository's `.env` (gitignored).
   Without it every page except the AI section still works.
2. Start the app and upload, with "Replace": `sample-data/locations.csv`, `campaigns.csv`,
   `calls.csv`, `agents.csv`, `conversations.csv`.

The sample `conversations.csv` (with ~100 AI-rewritten transcripts) is committed. To rebuild it:
`uv run scripts/generate_conversations.py` (no AI, same output every run), then, with the app
running and a key set, `uv run scripts/rewrite_transcripts.py` (one-off; cost goes to the AI
cost log).

## Validation scenarios

Expected figures are filled in from the sample data once the generator exists (task in
tasks.md); the independent reference check (SC-201) is the source of truth.

| # | Scenario | Expected |
|---|----------|----------|
| 1 | Open Agents (latest) | Human, AI summaries; AI group = agt_25–28; rates show "N of M calls" and a confidence badge |
| 2 | Upload calls but no agents file, open Agents | All agents "Type unknown"; note "Upload an agents file to compare human and AI agents." |
| 3 | Open Paths | Paths with ≥ 30 answered calls listed by booking rate with ± points vs overall; "Other paths" and "No conversation data" last; row calls sum to all answered calls |
| 4 | Paths filter Human / AI | Paths and overall rate recalculated for that group |
| 5 | Paths step table | Each of the 8 steps shows booking rate with and without it |
| 6 | Open Scoring | Good / OK / Poor / No conversation data counts for All, Human, AI; Not answered count; rule explanation shown |
| 7 | Scoring with no key | Bands shown; AI section "AI scoring is off. Add a Claude key to turn it on." |
| 8 | Press "Score a sample with AI" (key set) | 100 calls scored within 3 minutes; agreement rate with "N of M calls"; disagreements table; run cost; "AI judge spend: $X of $15" |
| 9 | Press it again / reload | Same results; run cost $0.00; within 2 seconds |
| 10 | Upload a conversations file with an unknown step, a bad objection_raised and an unknown call_id | First two rows skipped with line numbers and reasons; third loaded with a warning |
| 11 | Confidence badges on Dashboard and Spend | Every rate has a badge; numbers identical to before the feature (SC-208) |
| 12 | Badge levels | A rate on ≥ 100 calls with < 10% empty outcome → High; 30–99 → Medium "based on N calls"; < 30 → Low |
| 13 | Stop the AI service, open Scoring | Rule bands shown; AI section shows the "can't reach" message and "Try again" |
| 14 | Cost log | `GET /ai/cost-log` (AI service directly) lists every judge and rewrite call with model, tokens, cost; the key appears nowhere in logs or responses |
| 15 | Timed load | Agents, Paths, Scoring show numbers within 2 seconds (SC-206) |
| 16 | Marketer questions | "Do AI agents book more than human agents?", "Which path books best?", "How many calls scored Good?" each answered within 1 minute (SC-207; needs a person) |

## Automated checks

- `make test` passes: Ingestion upload/validation tests for both new files; Analytics unit
  tests for bands, paths, agents, confidence and the judge sample, plus the independent
  reference check; AI service tests with a fake model client (guards, cache, cost, failures,
  no-key mode); gateway route tests; Vitest page and badge tests.
- No test calls the real model.
- `make openapi && make typegen` produce no diff after implementation.
