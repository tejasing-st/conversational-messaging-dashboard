---
name: test-api
description: Run the API tests of one backend service (ai, analytics, gateway or ingestion), or of all of them. By default these are the offline pytest API and contract tests. With "live", it also checks the running app's endpoints against the sample-data figures from the spec quickstarts. Use when the user types /test-api [service] [live] or asks to test a service's API or endpoints.
argument-hint: "[ai | analytics | gateway | ingestion] [live]"
---

# /test-api

## Arguments

`$ARGUMENTS` holds an optional service name and an optional `live`, in any order.

- No service: all four, in the order ingestion, analytics, gateway, ai.
- An unknown word: say which words are allowed and stop.

## 1. Offline API and contract tests (always)

The neighbouring services are mocked (respx), and the AI tests use the fake model client.
Run each command from the repository root.

| Service | Command |
|---|---|
| ingestion | `cd services/ingestion && uv run pytest -q tests/contract tests/test_conversations_agents_api.py tests/test_data_state_api.py` |
| analytics | `cd services/analytics && uv run pytest -q tests/contract` |
| gateway | `cd services/gateway && uv run pytest -q --ignore=tests/test_forwarding.py --ignore=tests/test_forward_headers.py tests` |
| ai | `cd services/ai && uv run pytest -q tests/test_health.py tests/test_api*.py` |

## 2. Live endpoint checks (only with `live`)

These need the app running (`./run.sh`) with the five sample files loaded using "Replace"
(`sample-data/locations.csv`, `campaigns.csv`, `calls.csv`, `agents.csv`,
`conversations.csv`). If a service's health check fails, tell the user to run `./run.sh`, and
skip that service.

Run: `python3 .claude/skills/test-api/live_check.py [service]`

The script uses only the standard library. It makes **no paid AI call**. It reads only GET
endpoints, plus `POST /query`, which runs no AI. Each check compares a live figure with the
figure in the spec quickstarts:

- ingestion (8001): row counts for locations (8), campaigns (12), call versions (5,411),
  agents (32) and conversations (3,945); the data state has an upload id.
- analytics (8002): summary totals of 5,000 calls (latest) and 5,411 (all versions); the
  Dashboard booking rate of 30.5% (1,204 of 3,945 answered calls); spend total of $85,800.00
  and spend on non-leads of $29,938.22; agent groups; query options (19 metrics, plus the 6
  quick questions and 7 topics with 42 questions the Ask page shows) and a booking rate by
  channel query.
- gateway (8000): every service reports ok in `/api/health`; the summary is 5,000 through the
  gateway; call `c_000113` has 2 versions in update-time order, and its Agent field shows the
  name "Rowan Price", not the ID `agt_12`.
- ai (8003): the status shape and model; the spend total equals the cost-log sum to the cent;
  the cost log has model, purpose, tokens and cost on every row, and a plain `purpose_label`
  (AI judge, Transcript rewrite, Questions, AI takeaways, Call summaries); no response holds
  an `sk-ant` key.

There are 24 checks. A healthy app with the sample loaded passes 24 of 24.

If the loaded data isn't the sample, the figure checks fail. Say so instead of reporting a bug.

## Report

For each service, give one line for the offline tests (passed, failed, skipped) and, with
`live`, one line per live check (PASS or FAIL with the observed value). For a failure, quote
the test id or the check and stop. Don't fix code unless the user asks.
