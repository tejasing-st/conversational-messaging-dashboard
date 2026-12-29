# Research: Call Data Upload, Cleaning and Core Dashboard

All decisions below were made by the project owner during the `/speckit-plan` interview on
2026-12-28, or are fixed by the constitution (v1.0.0). No open NEEDS CLARIFICATION items remain.

## Service split

- **Decision**: Three backend services: Gateway, Ingestion, Analytics.
- **Rationale**: Ingestion owns all uploaded data (call versions, campaigns, locations, uploads).
  Analytics computes metrics and call history by reading Ingestion's REST API, keeping the
  constitution rule that each service owns its data and services talk over REST only.
- **Alternatives considered**: Analytics keeping its own pushed copy of the data (two copies to
  keep in sync); a single Call Data service (weaker separation, conflicts with microservice goal).

## Gateway

- **Decision**: Separate FastAPI gateway service; the UI calls only the gateway.
- **Rationale**: Constitution Principle II requires a single gateway; a real service works the
  same in dev and demo.
- **Alternatives considered**: Vite dev-server proxy (dev-only, not a real service).

## How Analytics reads data

- **Decision**: Analytics fetches all call versions, campaigns and locations from Ingestion on
  each dashboard request.
- **Rationale**: Simplest; ~5,400 rows is small and scale is out of scope per the brief.
  Campaign and location names are joined at request time, which also satisfies FR-010b (names
  update automatically after a later upload).
- **Alternatives considered**: Cache with a data-version number (more moving parts for no
  benefit at this size).

## Language, tools and storage

- **Decision**: Python 3.11 with FastAPI, managed with uv (one project per service); SQLite for
  Ingestion storage; React + TypeScript with Vite for the UI; Recharts for charts.
- **Rationale**: Constitution technology constraints plus owner choices; uv and Python 3.11.7 are
  already installed.
- **Alternatives considered**: pip + venv (slower, no lockfile); Chart.js (owner chose Recharts).

## API contracts and UI types

- **Decision**: Each service publishes an OpenAPI spec (FastAPI-generated, checked in under
  `contracts/`). UI types are generated from the gateway spec with `openapi-typescript`
  (types only); the UI uses plain `fetch`.
- **Rationale**: Constitution Principles II and IV (types generated, OpenAPI per service).
- **Alternatives considered**: openapi-fetch client, Orval / openapi-generator (heavier).

## Testing

- **Decision**: pytest for services, Vitest for the UI, test-first (TDD) for all work.
- **Rationale**: Constitution Principle III; standard tools for FastAPI and Vite.
- **Alternatives considered**: Playwright end-to-end tests (more setup; not chosen).

## Run command

- **Decision**: `./run.sh` starts gateway, ingestion, analytics and the UI; `make dev` calls
  `./run.sh`.
- **Rationale**: One documented command (brief), no Docker (constitution), two entry points with
  one source of truth (owner choice).
- **Alternatives considered**: honcho/Procfile.

## Ports

- **Decision**: UI 5173, gateway 8000, ingestion 8001, analytics 8002; each overridable by an
  environment variable.

## Documentation style

- **Decision**: Google-style docstrings on every Python module, class and function; TSDoc on
  every exported and internal TypeScript function and component; README per service.
- **Rationale**: Constitution Principle IV; owner chose Google style and full TSDoc coverage.

## Linting

- **Decision**: No linters or formatters for now (owner choice).

## Merge rule for campaigns and locations

- **Decision**: On "Merge", a campaigns or locations row whose ID already exists overwrites the
  existing row.
- **Rationale**: Owner choice; lets a marketer correct a name or budget by re-uploading.

## Gateway spec source

- **Decision**: The gateway OpenAPI spec is built by merging the exported ingestion and analytics
  specs; the gateway does not redefine schemas.
- **Rationale**: One source of truth, so UI types cannot drift from the services.
- **Alternatives considered**: Typed gateway models plus a drift test (duplicated schemas).

## Errors and timeouts

- **Decision**: One error shape `{message, details}` across services; invalid inputs return 422;
  timeouts 10 s for reads and 60 s for uploads; timeouts and unreachable services return 502 and
  the UI shows the "try again" message (FR-020c).

## Display names and formats

- **Decision**: Services return display names (FR-020a) in labels; the UI formats money, percent
  and durations per FR-020b. Formatting is presentation, not metric calculation (Principle II).
