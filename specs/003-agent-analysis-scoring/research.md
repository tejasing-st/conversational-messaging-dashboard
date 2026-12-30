# Research: Agent Analysis and Scoring

Decisions for spec 3. Owner decisions are marked **(owner)**; the rest follow from the spec,
the constitution and the existing code.

## R1. Which service owns the AI work **(owner)**

- **Decision**: A new fourth service, `ai` (port 8003), with its own SQLite file. It alone reads
  the Claude key, runs the AI judge and the transcript rewrite, keeps the judge result cache and
  the AI cost log, and enforces the $15 judge limit and the $250 project cap.
- **Rationale**: Principle I (each service owns its data); keeps Analytics stateless and free of
  secrets; one place for every AI call means one cost log and one budget guard (Principle V).
- **Alternatives**: AI inside Analytics (Analytics would need storage and the key); inside
  Ingestion (mixes uploads with AI spend).

## R2. How the one-off transcript rewrite runs **(owner)**

- **Decision**: `scripts/rewrite_transcripts.py` picks about 100 answered sample calls (fixed
  pick: every 30th answered call by call_id order, about 100) and sends them to the AI service's
  `POST /ai/rewrites`; the service applies the guards, calls the model, logs cost and returns the
  text; the script writes it into `sample-data/conversations.csv`. Run once; the result is
  committed, so normal runs never call the model for this.
- **Rationale**: Same cost log and guard as the judge; the script stays a thin client.
- **Alternatives**: A standalone script calling the model directly (duplicates the guard).

## R3. Endpoint shape **(owner)**

- **Decision**: One Analytics endpoint per page: `GET /metrics/agents`, `GET /metrics/paths`,
  `GET /metrics/scoring`, each with `version_mode`; paths also takes `agent_type`
  (all/human/ai). Plus `GET /scoring/judge-sample` used only by the AI service. Confidence is an
  added optional field on every rate in new and existing responses (additive, so spec 1 and 2
  numbers and tests are unaffected; FR-228).
- **Alternatives**: One combined endpoint (bigger payloads, one page's failure breaks all).

## R4. Where new data is stored

- **Decision**: Ingestion stores the two new files in new tables, `conversations` (key call_id)
  and `agents` (key agent_id), uploaded through the existing `POST /uploads/{file_type}` with
  new file types `conversations` and `agents`. Merge: a row with an existing key replaces it
  (same as campaigns/locations); Replace clears that table only. Read by `GET /conversations`
  and `GET /agents`.
- **Rationale**: Ingestion already owns uploads, validation and the upload summary (FR-201,
  FR-203); reuses the Upload page.

## R5. Where the view logic lives

- **Decision**: Analytics computes paths, agent summaries, rule bands, the judge sample and all
  confidence levels and reasons, in new modules `agents.py`, `paths.py`, `scoring.py` and
  `confidence.py`; it fetches conversations and agents from Ingestion like it fetches calls.
  The UI only formats and draws (Principle II). The judge agreement rate is also computed in
  Analytics (analyze fix C1): the AI service returns its stored verdicts for the current
  sample, and `GET /metrics/scoring` reads them from the AI service and returns a `judge`
  section whose agreement Figure carries confidence from the one shared rule. If the AI
  service cannot be reached, the scoring response still returns 200 with the bands and a
  `judge` section holding only a plain message. Call chain, no loop: Analytics → AI
  `/ai/judge-summary` → Analytics `/scoring/judge-sample` (which never calls the AI service).
- **Rationale**: Same split as specs 1 and 2: Analytics sends numbers, labels, notes and
  flags; the UI formats.

## R6. Confidence rule

- **Decision**: One function `confidence(calls_behind, calls_missing_outcome)` → level and
  reason, per FR-225 to FR-227: zero calls → none (UI shows "—"); Low if calls < 30 or missing
  share > 25%; High if calls ≥ 100 and missing share < 10%; Medium otherwise. Reason names the
  first thing that lowered it: size first, then gaps ("Low: based on 22 calls", "Medium: 14% of
  calls have no outcome yet", "High: based on 183 calls"). "Calls behind" is the denominator's
  calls for call-based rates and the row's calls for spend-based ones (return on spend, cost
  per X). Missing = empty outcome only (clarify answer).

## R7. AI model, request shape and cost **(owner model choice)**

- **Decision**: Model `claude-sonnet-5-6` (owner chose Sonnet; current-generation Sonnet),
  configurable by `AI_MODEL`. Python `anthropic` SDK, async client. Judge and rewrite use
  structured output (`client.messages.parse` with a Pydantic model: band Good/OK/Poor + one
  sentence reason; rewrite: transcript text), `output_config.effort` set explicitly to
  `medium` (this model's default, stated so it is visible), modest `max_tokens` (judge 1,000;
  rewrite 2,000). Server-side refusal fallbacks are enabled (`fallbacks: "default"` with the
  `server-side-fallback-2026-07-01` beta), so a declined request is retried on a fallback model
  in the same call; cost is logged at the rates of the model that served each part.
  `stop_reason` other than `end_turn` (refusal, schema_enforcement_failed, max_tokens) →
  "AI could not score" with the reason.
- **Cost**: from `response.usage` × a price table in the AI service (Sonnet 5.6: $2 input,
  $10 output per million tokens; cache reads not used). Estimated judge run: ~100 × (~1.5k in +
  ~150 out) ≈ $0.45, well under $15.
- **Justification for the costlier tier** (Principle V): owner decision, for more realistic
  rewritten transcripts and a more reliable judge; volumes were expected to be small (≈200
  calls total).
- **Alternatives**: Haiku 5.5 (cheapest; rejected by owner at the time).
- **Update 2026-12-30 (constitution v1.1.0)**: the expected volume did not hold: the cost log shows
  4,869 rewrite calls ($31.50) and 200 judge calls ($0.79), all on Sonnet. Models are now set per
  purpose (`AI_MODEL_<PURPOSE>`, spec 4 FR-327). The rewrite, a bulk job, defaults to Haiku 5.5.
  The judge stays on Sonnet (owner decision); on the golden set (docs/evals.md) Sonnet matched
  4 of 6 judge labels and Haiku 6 of 6, at about a twentieth of the cost, so the judge is the
  first candidate to move once a bigger labelled set confirms it.

## R8. Budget guards

- **Decision**: Before each AI call the service reserves a worst-case cost (input tokens
  estimated from text length × 1.3 safety margin, plus `max_tokens` × output price) under a
  lock; if reserved + logged spend would pass the judge limit ($15, judge calls only) or the
  project cap ($250, all logged calls), the call is not made. After the call the reservation is
  replaced by the actual cost. Spend totals come from the cost log.
- **Rule (owner, analyze fix I2)**: the $250 cap counts what this app logged plus the offset; AI used outside the app
  (for building it) is tracked in the decision summary's spend log, and `AI_SPEND_OFFSET_USD`
  lets the owner add it so the guard counts it too.

## R9. Judge run mechanics

- **Decision**: `POST /ai/judge-runs` (synchronous) asks Analytics for the sample (latest
  version of each call; balanced by rule band, ≥20 AI-agent calls, deterministic order by a
  hash of call_id), skips calls already judged for the same call_id + updated_at, fetches each
  remaining call's conversation and details from Ingestion, and judges up to 8 at a time.
  Returns run counts and run cost when done. `GET /ai/judge-summary` returns the stored
  verdicts for the current sample without running anything; Analytics turns them into the
  agreement rate. The judge always uses the latest version of each call (owner, analyze fix
  I1); the Scoring page says so in the AI section.
- **Rationale**: 100 calls at ~8 parallel finish well inside 3 minutes (SC-205); cache by
  call + version (FR-220) makes repeats free and fast.

## R10. Secrets and run script

- **Decision** **(owner: "make the AI use the Claude key in the .env file")**: the Claude key
  comes from `ANTHROPIC_API_KEY` in the repository's `.env` file (gitignored). `run.sh` loads
  `.env` into the environment if present and starts the AI service on 8003; the AI service also
  reads `.env` itself at startup when the variable is not already set, so it works when started
  alone (a variable already in the environment wins). `stop.sh` frees 8003 too. Only the AI
  service reads the key; it passes it explicitly to the SDK client (so no other credential
  source such as a CLI login profile is used by accident), never logs or returns it, and
  `/ai/status` reports only whether a key is configured. With no key, the AI service still runs
  and answers "AI is off". `.env.example` documents the variable with an empty value.

## R11. Sample data generation

- **Decision**: `scripts/generate_conversations.py` builds `sample-data/conversations.csv` for
  every answered sample call with a fixed random seed derived from call_id, so output is
  identical each run. Steps fit the outcome (booked → includes offer_booking; qualified →
  identify_need and qualify; not_qualified → often stops after identify_need), about 40% of
  calls get objection_raised = true, and a few deliberately miss a key step so all three bands
  occur. Transcripts come from per-step sentence templates. `sample-data/agents.csv` is a
  hand-made static file (agt_25–28 ai, others human, display names).
