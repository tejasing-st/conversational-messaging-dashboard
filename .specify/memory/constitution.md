<!--
Sync impact report (1.1.0 -> 1.2.0, 2026-12-30)
- Principle V: the in-app $250 budget guard is removed (owner decision). Every LLM call is still
  logged with model, purpose and cost; the API key's own limit applies.
- Specs updated: spec 3 FR-221, FR-222; spec 4 FR-310, FR-322, FR-323, FR-328.

Sync impact report (1.0.0 -> 1.1.0, 2026-12-30)
- Principle V expanded: models are chosen per purpose; bulk work defaults to the cheapest model;
  a written justification must use measured eval results and real call volumes.
- Principle IX added: AI quality and evaluation (versioned prompts, golden eval set, quality
  logging).
- Development Workflow: paid AI runs need a stated budget, a written purpose and owner approval.
- Templates: no change needed. Specs updated: spec 1 FR-016, spec 2 FR-102, spec 3 research R7,
  spec 4 FR-321, FR-327, FR-328 and research R7.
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
- Spend MUST stay visible: total AI spend (logged plus spend outside the app) is reported in
  the product. The app sets no spending cap of its own; the API key's limit applies.
- The model MUST be chosen per purpose (for example call summaries, question readings, the
  judge). Bulk or simple work MUST default to the cheapest suitable model; using a costlier model
  for a purpose MUST be justified in writing, with measured eval results (Principle IX) and the
  purpose's real call volume.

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

### IX. AI Quality and Evaluation

- Every prompt MUST carry a version in code, and every logged AI call MUST record that prompt
  version, how long the call took and how it ended (stop reason), so quality is tracked per
  purpose alongside cost.
- A golden eval set MUST cover every AI purpose, graded by plain code. It MUST be run on the
  candidate model(s) before a prompt or a purpose's model is changed, and the result recorded.
- Eval runs are paid AI calls: they go through the same budget guard and cost log as features.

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
- Automated tests MUST NOT call a real model. A paid AI run (an eval, a bulk rewrite, an
  end-to-end check) MUST have a stated budget, a written purpose and the owner's approval before
  it starts, and its cost MUST be explained in the decision summary.

## Governance

This constitution supersedes other practices. The project owner amends it directly. Every
amendment MUST bump the version using semantic versioning (MAJOR: principle removal or
redefinition; MINOR: new or materially expanded principle; PATCH: clarification). Compliance
MUST be checked at `/speckit-analyze` and during review.

**Version**: 1.2.0 | **Ratified**: 2026-12-28 | **Last Amended**: 2026-12-30
