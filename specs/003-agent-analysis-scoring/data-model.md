# Data Model: Agent Analysis and Scoring

Rules come from [spec.md](./spec.md); design choices from [research.md](./research.md).
All money in USD at full precision; rounding only in the UI.

## Stored data

### Ingestion: Conversation (table `conversations`, key `call_id`)

| Field | Type | Rules |
|-------|------|-------|
| call_id | text, required | Joins to calls. Unknown call_id → loaded with warning (FR edge case) |
| steps | list of step names, required | From CSV `steps` split on "\|"; each must be an allowed step; empty → row skipped |
| objection_raised | bool, required | CSV `true`/`false` (case-insensitive); anything else → row skipped |
| transcript | text, optional | Empty allowed; kept as written |
| upload_id | int | Upload that last wrote the row |

Allowed steps, in display order (FR-202): `greeting` "Greeting", `identify_need` "Identify
need", `qualify` "Qualify", `quote_price` "Quote price", `handle_objection` "Handle objection",
`confirm_details` "Confirm details", `offer_booking` "Offer booking", `wrap_up` "Wrap-up".

Upload warnings: call_id not in calls; call not answered; repeated call_id in one file (last
row wins). Skips: unknown step, empty steps, bad objection_raised, missing call_id. Same
upload summary format as spec 1 (line numbers, first 100 issues).

### Ingestion: Agent (table `agents`, key `agent_id`)

| Field | Type | Rules |
|-------|------|-------|
| agent_id | text, required | |
| name | text, optional | Empty → agent_id is shown |
| type | `human` \| `ai`, required | Case-insensitive; anything else → row skipped |

### AI service: CostLogEntry (table `cost_log`)

| Field | Type | Rules |
|-------|------|-------|
| id | int | |
| at | timestamp UTC | |
| model | text | Model that served the request (fallback model if one ran) |
| purpose | `judge` \| `rewrite` | |
| input_tokens, output_tokens | int | From the response usage |
| cost_usd | number | tokens × price table |
| call_id | text, optional | Call the request was about |

### AI service: JudgeResult (table `judge_results`, key `call_id` + `updated_at`)

JudgeResult.call_id + JudgeResult.updated_at is unique: a new verdict for the same call version
replaces the stored one (a failed call retried later), never adds a second row.

| Field | Type | Rules |
|-------|------|-------|
| call_id, updated_at | text | Call version judged (latest version at run time) |
| status | `scored` \| `failed` | failed = "AI could not score" |
| band | `Good` \| `OK` \| `Poor`, optional | Set when scored |
| reason | text | One sentence from the judge, or the failure reason |
| model, cost_usd, at | | Copied from the request's log entry |

## Derived values (Analytics)

- **Answered call**: latest (or every, in all-versions mode) call row with answered = true.
- **Agent type** of a call: type of its agent_id in agents; "Type unknown" when not listed.
- **Required key steps** (FR-202): {identify_need, qualify, offer_booking} plus
  handle_objection when objection_raised is true.
- **Rule band** (FR-215), answered calls with a conversation only:
  Good if outcome ∈ {booked, qualified_lead} and every required key step is in steps;
  else OK if (required key steps present ≥ 2) or outcome = qualified_lead; else Poor.
  Answered without conversation → group "No conversation data". Not answered → "Not answered".
- **Path** (FR-210): steps joined in order; label uses display names joined by " → ".
- **Rates**, all over answered calls of the group: booking rate = booked ÷ answered; lead rate =
  (booked + qualified_lead) ÷ answered; non-lead share = not_qualified ÷ answered; band share =
  band count ÷ answered.
- **Difference from overall** (FR-211): path booking rate − overall booking rate of the same
  filter, in percentage points.
- **Step lift** (FR-213): for each step, booking rate of answered calls with a conversation that
  include the step, and of those that skip it.
- **Confidence** (FR-225 to FR-227, research R6): from calls behind the rate (its denominator,
  or the row's calls for spend-based figures) and how many of those have an empty outcome.
  Example: a campaign row's cost per lead ($9,000 over 412 leads) takes confidence from the
  row's 634 calls, not from the 412 leads. The judge agreement rate takes it from the calls the
  judge scored.

## Response shapes (Analytics)

Every rate is a `Figure` (spec 2 shape: value, numerator, denominator, denominator_label,
note) with one new optional field:

- **Confidence**: `level` (`High` | `Medium` | `Low`), `reason` (plain text), `calls`
  (calls behind), `missing_outcome` (count). Absent when the value is null ("—").

Spec 1's `NullableNumberWithNote` and `LabeledCount` and spec 2's `Figure` gain the same
optional `confidence` field; their other fields and values do not change (FR-228).

- **AgentGroupSummary**: label (Human agents / AI agents / Type unknown), agents (count),
  answered, booking_rate, lead_rate, non_lead_share, good_share, ok_share, poor_share,
  no_conversation_share (each a Figure).
- **AgentRow**: agent_id, label (name or id), type label, locations (names), answered, same
  rates. Sorted by answered desc, then label.
- **AgentsView**: version_mode, has_data, empty_message, agents_file_loaded (bool), note
  (e.g. "Upload an agents file to compare human and AI agents."), groups, rows, caption.
- **PathRow**: kind (`path` | `other_paths` | `no_conversation`), label, steps (list of
  display names, empty for the grouped rows), answered, bookings, booking_rate,
  difference_points (number, null for no_conversation). Paths sorted by booking rate desc, then
  calls desc, then label; grouped rows last.
- **StepRow**: step label, with_step (Figure), without_step (Figure).
- **PathsView**: version_mode, agent_type (all/human/ai), has_data, empty_message,
  conversations_loaded, overall_booking_rate, min_calls (30), paths, steps, caption.
- **BandSummary**: label (All agents / Human / AI / Type unknown), answered, good, ok, poor,
  no_conversation (each a Figure share with count), not_answered (int, only on All agents).
- **ScoringView**: version_mode, has_data, empty_message, conversations_loaded, rules_text
  (plain explanation, FR-217), summaries, caption, judge (JudgeSection).
- **JudgeSection** (built by Analytics from the AI service's verdicts): available (bool),
  message (plain text when AI is off or unreachable), has_run, sample_size, scored, failed,
  agreement (Figure with confidence: agreeing ÷ scored), disagreements (call_id, rule_band,
  judge_band, reason), failures (call_id, reason), note ("The AI judge uses the latest version
  of each call.").
- **JudgeSampleItem** (`GET /scoring/judge-sample`): call_id, updated_at, rule_band,
  agent_type. 100 items or fewer; balanced by band (≈34/33/33, refilled from other bands when
  one runs short), at least 20 AI-agent calls when available, deterministic order.

## Response shapes (AI service)

- **AiStatus**: ai_enabled (key configured), model, judge_spend_usd, judge_limit_usd (15),
  total_spend_usd, project_cap_usd (250), limit_reached (bool), message (plain text when off or
  limited).
- **JudgeSummary** (`GET /ai/judge-summary`): ai_enabled, has_run, sample_size, verdicts
  (call_id, updated_at, rule_band, status, judge_band, reason) for the current sample,
  judge_spend_usd, judge_limit_usd, message. No agreement math here.
- **JudgeRunResult** (`POST /ai/judge-runs`): scored_now, skipped_cached, failed_now,
  run_cost_usd (0 on a repeat), judge_spend_usd, judge_limit_usd, limit_reached, message.
- **RewriteRequest / RewriteResult**: list of {call_id, steps, outcome, objection_raised,
  transcript} → list of {call_id, transcript, status, reason}, plus cost_usd.

## States

- Judge result: (none) → scored | failed. A failed call is retried on the next run; a scored
  call is never re-judged for the same version.
- Judge limit: open → reached when judge spend + next reservation > $15; stays reached.
