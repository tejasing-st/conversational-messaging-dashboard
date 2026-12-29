<!--
Sync Impact Report (temporary; remove before commit)
- Version change: (blank template) -> 1.0.0
- Modified principles: none renamed (all principles newly defined)
- Added sections: Core Principles I-VIII, Technology & Runtime Constraints,
  Development Workflow & Quality Gates, Governance
- Removed sections: none
- Deferred TODOs: none
-->
# Conversational Messaging Dashboard Constitution

## Core Principles

### I. Microservice Architecture

The backend MUST be a set of small services. Each service MUST own its data and expose its
capabilities through REST/HTTP only. Services MUST NOT share database access or import code
from one another.
Rationale: Enforces clear boundaries and independently explainable components.

### II. Thin Frontend

The UI MUST only render data returned by backend APIs. The UI MUST NOT contain business logic
or compute metrics. The UI MUST call a single gateway/API only, and MUST NOT access a database
or an LLM directly. API types used by the UI MUST be generated from the OpenAPI specs, not
hand-written.
Rationale: Keeps logic testable and centralized in services.

### III. Test-First Development (NON-NEGOTIABLE)

TDD is mandatory. Tests MUST be written and observed failing before the implementation that
makes them pass (Red-Green-Refactor). Core data logic MUST have tests.

### IV. Fully Documented Code

- Every module, class, and function (public and private) MUST have a docstring.
- Every service MUST have its own README covering how to run, configure, and use it.
- Every service MUST have an OpenAPI spec kept in sync with its implementation.

### V. AI Governance and Cost Control

- Core dashboard views MUST work without any LLM.
- Every LLM call MUST be logged with model, purpose, and cost.
- A hard budget guard MUST block LLM calls that would exceed the $250 API cap.
- The cheapest suitable model MUST be the default; using a costlier model MUST be justified
  in writing.

### VI. Data Integrity and Messy-Data Handling

Messy-data cases (e.g., duplicate call_ids with differing updated_at, nullable fields, missing
campaign_id) MUST be handled explicitly and covered by tests. Non-lead calls MUST be kept in
analysis and MUST NOT be dropped, because they inform marketing-spend optimization; metrics MUST
state their denominator clearly.

### VII. Marketer-Friendly Output

The UI and its metrics MUST target marketers of roughly 3-4/10 technical skill: plain language,
no jargon, and actionable results.

### VIII. Secrets Hygiene

Secrets (including API keys) MUST NOT be committed. Configuration secrets MUST be supplied via
environment variables.

## Technology & Runtime Constraints

- Backend: Python with FastAPI.
- Frontend: React with TypeScript, built with Vite.
- Data store: SQLite.
- Service communication: REST/HTTP.
- Local run: services and UI MUST start via plain scripts (no Docker) using one documented
  command.
- Out of scope: production authentication, multi-tenancy, cloud deployment, scale to millions
  of rows.

## Development Workflow & Quality Gates

- Work follows the Spec Kit flow: specify, plan, tasks, analyze, implement.
- A change is complete only when its tests pass, docstrings, service README, and OpenAPI spec
  are updated, and no secret is present in the diff.
- `/speckit-analyze` MUST report no constitution conflicts before implementation begins.

## Governance

This constitution supersedes other practices. The project owner amends it directly. Every
amendment MUST bump the version using semantic versioning (MAJOR: principle removal or
redefinition; MINOR: new or materially expanded principle; PATCH: clarification). Compliance
MUST be checked at `/speckit-analyze` and during review.

**Version**: 1.0.0 | **Ratified**: 2026-12-28 | **Last Amended**: 2026-12-28
