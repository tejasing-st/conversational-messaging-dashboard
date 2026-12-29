---
name: test-unit
description: Run the unit tests of one backend service (ai, analytics, gateway or ingestion), or of all of them. Use when the user types /test-unit [service] or asks to run a service's unit tests. Offline; never calls the real model.
argument-hint: "[ai | analytics | gateway | ingestion]  (empty = all four)"
---

# /test-unit

Runs the offline unit tests of the Python services. No running app is needed, and no test
calls the real model. API and contract tests are in `/test-api`; frontend tests are in
`/test-ui`.

## Arguments

`$ARGUMENTS` is one service name or empty.

- Empty: run all four services in the order ingestion, analytics, gateway, ai.
- Anything other than the four names: say which names are allowed and stop.

## Which files are unit tests

Run each command from the repository root.

| Service | Command |
|---|---|
| ingestion | `cd services/ingestion && uv run pytest -q tests/unit` |
| analytics | `cd services/analytics && uv run pytest -q tests/unit` |
| gateway | `cd services/gateway && uv run pytest -q tests/test_forwarding.py tests/test_forward_headers.py` |
| ai | `cd services/ai && uv run pytest -q --ignore-glob='tests/test_api*.py' --ignore=tests/test_health.py tests` |

Notes:

- Gateway has no business logic of its own. Its unit tests are the forwarding helpers; every
  route test is an API test (`/test-api gateway`).
- AI: every file except `test_api*.py` and `test_health.py` is a unit test. That includes the
  query reading, name matching, takeaway figure check, spend report, budget and cap, and caches.
  They all use the fake model client in `tests/fakes.py`.
- Analytics unit tests include the independent sample-data reference checks
  (`test_sample_data_*.py`) and the performance checks (`test_*_performance.py`).

## Report

For each service, give one line: the service, passed, failed and skipped counts, and the
time taken. For a failure, quote the test id and the assertion line, then stop. Don't fix code
unless the user asks.
