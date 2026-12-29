# Frontend (dashboard UI)

## Purpose

A thin React + TypeScript UI for marketers: upload data, view the dashboard and the Spend,
Agents, Paths and Scoring pages, and look up a call's history. It shows what the gateway returns and holds no business logic. Every API type
comes from the gateway's OpenAPI spec.

## Run

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173
```

Tests: `npm test` (Vitest + Testing Library; API calls are mocked, so no backend is needed).
Type check: `npx tsc --noEmit`.

Usually you start everything at once with `./run.sh` (or `make dev`) from the repository root.

## Configuration

| Variable           | Default                 | Meaning                  |
|--------------------|-------------------------|--------------------------|
| `VITE_GATEWAY_URL` | `http://localhost:8000` | Base URL of the gateway  |
| `UI_PORT`          | `5173`                  | Port for the dev server  |

## Layout

| Path | What it is |
|------|------------|
| `src/App.tsx` | App shell and navigation |
| `src/pages/UploadPage.tsx` | Upload calls, campaigns, locations, conversations and agents files (Merge or Replace) |
| `src/pages/DashboardPage.tsx` | Headline numbers, charts and denominator captions, plus AI takeaways |
| `src/pages/AskPage.tsx` | Ask a question: question box, reading panel dropdowns (answered through `/api/query`, no AI), answer table and bar chart |
| `src/pages/SpendPage.tsx` | Spend, cost per result and non-lead numbers by campaign, channel and location, with a chart, plus AI takeaways |
| `src/pages/AgentsPage.tsx` | Human vs AI agents, then each agent's rates |
| `src/pages/PathsPage.tsx` | Conversation paths and step rates, with an all / human / AI filter |
| `src/pages/ScoringPage.tsx` | Good / OK / Poor bands, the rules, and the optional AI judge panel |
| `src/components/ConfidenceBadge.tsx` | High / Medium / Low badge with its reason, and the one-line explanation |
| `src/components/RateCell.tsx`, `PageStates.tsx`, `useVersionedView.ts` | Shared rate cell, loading / empty / error states, and the version-mode fetch hook |
| `src/components/VersionToggle.tsx` | Latest version / all versions switch |
| `src/pages/CallHistoryPage.tsx` | Every version of one call, with changed fields highlighted, and "Summarise this call" when it has a conversation |
| `src/pages/AiSpendPage.tsx` | AI spend: totals against the $250 cap, by purpose and by model, the 20 newest AI calls, and "Download report" |
| `src/components/AiTakeaways.tsx`, `CallSummaryPanel.tsx` | AI takeaways panel and call summary panel |
| `src/components/AiLabel.tsx` | "AI-written" label shown on every block of AI-written text |
| `src/api/client.ts` | Plain `fetch` client for the gateway and its error type |
| `src/format.ts` | Display formats: $1,234.56, 80.0%, 5m 14s, dates in UTC, "$3.41 per $1", the spend period, "+35.0 pts", and `formatByKind` for question answers |
| `tests/` | One Vitest file per page or component |

## API types

`src/api/types.ts` is generated. Do not edit it by hand. After an API change, run from the
repository root:

```bash
make openapi   # refresh services/*/openapi.json
make typegen   # regenerate frontend/src/api/types.ts
```

## Data owned

None.
