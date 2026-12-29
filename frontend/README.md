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

Tests: `npm test`

Usually you start everything at once with `./run.sh` (or `make dev`) from the repository root.

## Configuration

| Variable           | Default                 | Meaning                  |
|--------------------|-------------------------|--------------------------|
| `VITE_GATEWAY_URL` | `http://localhost:8000` | Base URL of the gateway  |
| `UI_PORT`          | `5173`                  | Port for the dev server  |

## API types

`src/api/types.ts` is generated. Do not edit it by hand. After an API change, run from the
repository root:

```bash
make openapi   # refresh services/*/openapi.json
make typegen   # regenerate frontend/src/api/types.ts
```

## Data owned

None.
