---
name: test-ui
description: Run the frontend tests (Vitest page and component tests), the TypeScript check and the production build. Use when the user types /test-ui or asks to run the UI or frontend tests. Offline, with mocked gateway responses; for clicking through the real app in a browser use /test-e-e.
argument-hint: "[page or file name filter]  (empty = all)"
---

# /test-ui

Runs the frontend checks in `frontend/`. The tests mock the gateway, so no running app is
needed.

## Steps

Run these from the repository root, in this order. Stop at the first failure.

1. Tests:
   - With an empty `$ARGUMENTS`: `cd frontend && npm test`.
   - With a filter such as `AskPage` or `Spend`: `cd frontend && npx vitest run $ARGUMENTS`.
     Vitest matches file names, so `Spend` runs `SpendPage.test.tsx`.
2. Type check: `cd frontend && npx tsc --noEmit -p .`.
3. Build, only when `$ARGUMENTS` is empty: `cd frontend && npm run build`.

Test files are in `frontend/tests/`: one per page (Upload, Dashboard, Ask, Spend, Agents,
Paths, Scoring, Call history, AI spend), one per shared component (AiLabel, AiTakeaways,
ConfidenceBadge, useElementWidth), plus the API client and formatting. The call summary panel is
tested in `CallHistoryPage.test.tsx`.

Mocking note: the AI takeaways panel, Ask and the call summary panel fetch `/api/ai/status`
when they mount. A test whose fetch mock reuses one `Response` (`mockResolvedValue(json(...))`)
then fails with "Body is unusable: Body has already been read". Give every call a fresh
`Response` (`mockImplementation(() => Promise.resolve(json(...)))`), or route the status call
through the `withAiStatus` helper in `tests/SpendPage.test.tsx`. Report such a failure as a
test-mock problem, not an app bug.

## Report

Give one line each for tests (files passed, tests passed), type check and build. For a
failure, quote the test name and the first assertion message, then stop. Don't fix code
unless the user asks.
