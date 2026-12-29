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

The sample `conversations.csv` (with 132 AI-rewritten transcripts, every 30th answered call) is
committed. To rebuild it: `python3 scripts/generate_conversations.py` (no AI, same output every
run), then, with the AI service running and a key set, `python3 scripts/rewrite_transcripts.py`
(one-off; cost goes to the AI cost log). The committed rewrite cost $0.8638 (132 calls,
claude-sonnet-5-6, 2026-12-29).

## Validation scenarios

Sample figures below come from the app on the committed sample data (latest version of each
call). They match the independent reference check (SC-201), which is the source of truth.
Results are recorded in the section after the table.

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

## Results (2026-12-29)

Run against the committed sample data through the gateway (`./run.sh`, all five files uploaded
with Replace: 8 locations, 12 campaigns, 5,411 call rows, 32 agents, 3,945 conversations, no
issues).

| # | Result | Sample figures and notes |
|---|--------|--------------------------|
| 1 | Pass | Human agents: 3,287 answered calls, booking rate 30.5% (1,003), lead rate 57.3%. AI agents (agt_25–agt_28): 658 answered, booking rate 30.5% (201), lead rate 60.9%. Both groups High. 32 agent rows: 22 High, 10 Medium (e.g. "Medium: based on 99 calls") |
| 2 | Pass (automated) | Covered by `test_agents.py` (all agents "Type unknown" plus the agents-file note); not repeated by hand |
| 3 | Pass | Overall booking rate 30.5% (1,204 of 3,945). 17 paths with ≥ 30 calls, then "Other paths". Rows add up to 3,945. Top path: Greeting → Identify need → Qualify → Quote price → Confirm details → Offer booking → Wrap-up, 430 calls, 100% booked, +69.5 pts. No "No conversation data" row, because every answered sample call has a conversation |
| 4 | Pass | Human: 16 paths, overall 30.5% (1,003 of 3,287). AI: 9 paths, overall 30.5% (201 of 658). Rows add up to the group's answered calls |
| 5 | Pass | 8 steps. Booking rate with / without each step: Identify need 28.4% / 87.7%, Qualify 38.6% / 10.5%, Quote price 46.9% / 20.0%, Handle objection 31.5% / 30.1%, Confirm details 100% / 0%, Offer booking 69.2% / 0%. Greeting and Wrap-up are in every call, so "without" is "—" |
| 6 | Pass | All agents: Good 1,425 (36.1%), OK 1,785 (45.2%), Poor 735 (18.6%), no conversation 0, Not answered 1,055. Human: 1,182 / 1,497 / 608. AI: 243 / 288 / 127. Rules text shown |
| 7 | Pass | With no key, the bands are unchanged and the AI section says "AI scoring is off. Add a Claude key to turn it on." `POST /api/ai/judge-runs` answers 409 with the same message |
| 8 | Pass | 100 calls scored in 25 s, none failed. Run cost $0.3343 (claude-sonnet-5-6), "AI judge spend: $0.33 of $15". Agreement 65% (65 of 100 calls the judge scored, High). 35 disagreements: rule OK / judge Poor 16, rule Good / judge OK 16, rule OK / judge Good 3. The judge mostly marks calls down when booking or contact details were not really confirmed |
| 9 | Pass | Second run: 0 scored, 100 skipped as cached, run cost $0.00, answered in 0.25 s; Scoring reload 0.35 s with the same results |
| 10 | Pass | Row 2 skipped ("…steps that are not allowed: dance…"), row 3 skipped ("Objection raised … must be true or false (found 'maybe')"), row 4 loaded with a warning ("Call ID 'c_999999' is not in the loaded calls…") |
| 11 | Pass | Every Dashboard rate and share has a badge (answer rate "High: based on 5000 calls"; average booking value "High: based on 1204 calls"). All 137 non-dash Spend figures have badges (all High on the sample). Values unchanged: `test_summary_confidence.py` compares summary and spend responses with and without conversations and agents files |
| 12 | Pass | High on the sample (≥ 100 calls, 478 of 5,000 = 9.6% empty). Medium "based on N calls" for agents with 96–99 calls. Low levels are covered by `test_confidence.py` |
| 13 | Pass | With the AI service stopped, Scoring still answers 200 with the same bands; the AI section says "The AI judge can't be reached right now. The rule bands above still work. Please try again in a minute." `/api/ai/status` answers 502 naming AI. The "Try again" button is covered by `ScoringPage.test.tsx` |
| 14 | Pass | `GET /ai/cost-log` lists 132 rewrite entries and, after scenario 8, 100 judge entries (model, purpose, tokens, cost, call_id). The key appears nowhere in the run log, the responses, the repository or the diff |
| 15 | Pass | Gateway response times: agents 0.30 s, paths 0.25–0.30 s, scoring 0.42 s. Calculation alone ≤ 0.02 s (`test_agent_views_performance.py`). The UI drawing time was not measured in a browser |
| 16 | Open | Needs a person (SC-207) |

## Automated checks

- `make test` passes: Ingestion upload/validation tests for both new files; Analytics unit
  tests for bands, paths, agents, confidence and the judge sample, plus the independent
  reference check; AI service tests with a fake model client (guards, cache, cost, failures,
  no-key mode); gateway route tests; Vitest page and badge tests.
- No test calls the real model.
- `make openapi && make typegen` produce no diff after implementation.
