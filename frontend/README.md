# Frontend (dashboard UI)

## Purpose

A thin React + TypeScript UI for marketers: upload data, view the dashboard and look up a
call's history. It shows what the gateway returns and holds no business logic. Every API type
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
| `src/pages/UploadPage.tsx` | Upload calls, campaigns and locations files (Merge or Replace) |
| `src/pages/DashboardPage.tsx` | Headline numbers, charts and denominator captions |
| `src/pages/SpendPage.tsx` | Spend, cost per result and non-lead numbers by campaign, channel and location, with a chart |
| `src/components/VersionToggle.tsx` | Latest version / all versions switch |
| `src/pages/CallHistoryPage.tsx` | Every version of one call, with changed fields highlighted |
| `src/api/client.ts` | Plain `fetch` client for the gateway and its error type |
| `src/format.ts` | Display formats: $1,234.56, 80.0%, 5m 14s, dates in UTC, "$3.41 per $1", the spend period |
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
