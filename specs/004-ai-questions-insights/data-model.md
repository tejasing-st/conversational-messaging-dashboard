# Data Model: Custom Questions, AI Spend Report and AI Insights

Field rules come from [spec.md](./spec.md) and decisions from [research.md](./research.md). Money is
US dollars at full precision until display. Rates are fractions from 0 to 1. Dates are UTC.

## Stored data

### Ingestion: DataState (derived from table `uploads`, no schema change)

| Field | Type | Rule |
|-------|------|------|
| upload_id | int \| null | ID of the latest finished upload; null when nothing has been uploaded |
| uploaded_at | datetime \| null | When that upload finished |

Every finished upload changes it, whether Merge or Replace and even with 0 new rows (R5).

### AI service: CostLogEntry (table `cost_log`, from spec 3)

Unchanged columns. `purpose` is one of `judge`, `rewrite`, `question`, `insights` or
`call_summary` (FR-311). Rows are never deleted. In API responses each entry also carries
`purpose_label`, the purpose's plain label from the service ("AI takeaways" for `insights`; the
purpose itself if unknown), so the AI spend page shows it as given (convergence T083).

### AI service: SavedReading (table `saved_readings`, key `question_key` + `version_mode` + `data_state`)

| Field | Type | Rule |
|-------|------|------|
| question_key | text | Question lower-cased, whitespace collapsed, trimmed |
| version_mode | text | `latest` or `all`: the page's version mode sent with the question |
| data_state | int | DataState.upload_id at reading time; 0 when null |
| result | JSON | The `QuestionResult` minus `answer`, `cached` and `cost_usd` (status, structured question, reading, notes, unknown names, message) |
| created_at | datetime | |

A repeat with the same key and data state reuses `result`, recomputes the answer through
`POST /query` and costs $0.00 (FR-309). Unreadable results are not saved, so rephrasing or
retrying can succeed.

### AI service: SavedTakeaways (table `takeaways`, key `page` + `version_mode` + `data_state`)

| Field | Type | Rule |
|-------|------|------|
| page | text | `dashboard`, `spend`, `agents`, `paths` or `scoring`; Paths with an agent filter is saved as `paths:human` or `paths:ai` (convergence T075) |
| version_mode | text | `latest` or `all` |
| data_state | int | As above |
| result | JSON | The `TakeawaysResult` minus `cached` and `cost_usd`; `status` is always `ok` |
| created_at | datetime | |

Only `ok` results are saved. An `unchecked` result is returned but not saved, so the next press
retries (R9).

### AI service: SavedSummary (table `call_summaries`, key `call_id` + `updated_at` + `conversation_hash`)

| Field | Type | Rule |
|-------|------|------|
| call_id | text | |
| updated_at | text | Latest version's `updated_at`, as stored by Ingestion |
| conversation_hash | text | First 16 hex digits of SHA-256 over the transcript, steps and objection flag, so a re-uploaded conversation is summarised again (FR-320) |
| summary | text | 1 to 2 sentences |
| went_well | JSON list of text | 1 to 3 items |
| could_be_better | JSON list of text | 1 to 3 items |
| created_at | datetime | |

The table is a cache: a `call_summaries` table from before `conversation_hash` was part of the
key is dropped once at start-up and rebuilt (convergence T079).

## Query shapes (Analytics)

### StructuredQuestion (request body of `POST /query`)

| Field | Type | Rule |
|-------|------|------|
| metric | MetricKey | One of the keys in the metric table below; required |
| group_by | GroupKey | `none` (default), `campaign`, `channel`, `location`, `agent`, `agent_type`, `outcome`, `day`, `week` |
| filters | Filters | All optional; see below |
| version_mode | `latest` \| `all` | Default `latest` |
| sort | `highest` \| `lowest` | Default `highest`; ignored for `day` and `week`, which sort by date |
| limit | int \| null | 1 to 50; null shows every row |
| notes | list of text | Up to 5 notes on how vague words were read (FR-308); echoed back, not computed |

### Filters

Each list field is an OR within itself. Filters combine with AND.

| Field | Type | Rule |
|-------|------|------|
| date_from, date_to | date \| null | Call start date, UTC, both included; clipped to the data |
| campaigns | list of text | Campaign IDs. "No campaign" is allowed as the key `none` |
| channels | list of text | Channel keys |
| locations | list of text | Location IDs |
| agent_types | list of text | `human`, `ai`, `unknown` |
| outcomes | list of text | `booked`, `qualified_lead`, `not_qualified`, `missed`, `voicemail`, `unknown` (no outcome) |
| answered | bool \| null | null means both |

Unknown keys or IDs are rejected with 422 naming the field. The AI service resolves names to
keys before calling.

### MetricKey table (one row per allowed metric, R3)

| key | label | kind | denominator |
|-----|-------|------|-------------|
| calls | Calls | count | — |
| answered | Answered calls | count | — |
| answer_rate | Answer rate | percent | calls |
| booking_rate | Booking rate | percent | answered calls |
| lead_rate | Lead rate | percent | answered calls |
| non_lead_share | Not qualified share | percent | answered calls (grouped by agent or agent type), else calls |
| revenue | Revenue | money | — |
| revenue_per_call | Revenue per call | money | calls |
| average_booking_value | Average booking value | money | booked calls |
| average_duration | Average call length | seconds | calls |
| spend | Spend | money | — |
| cost_per_call | Cost per call | money | calls |
| cost_per_lead | Cost per lead | money | leads |
| cost_per_booking | Cost per booking | money | bookings |
| return_on_spend | Return on spend | ratio | spend |
| good_share, ok_share, poor_share, no_conversation_share | Good / OK / Poor / No conversation share | percent | answered calls |

### QueryAnswer (response of `POST /query`)

| Field | Type | Rule |
|-------|------|------|
| question | StructuredQuestion | Echo, with filters normalised |
| reading | text | Plain sentence, e.g. "Booking rate · grouped by channel · Sep 1–30, 2026 · latest version of each call · out of answered calls" |
| metric_label, metric_kind | text | From the metric table |
| denominator_label | text \| null | e.g. "answered calls" |
| rows | list of AnswerRow | Sorted and limited; one row with label "All calls" when `group_by` is `none` |
| has_rows | bool | False when no calls match |
| empty_message | text \| null | "No calls match this question. The data covers Aug 1 – Oct 31, 2026." |
| data_range | {start, end} \| null | Date range of all loaded calls |
| period | Period \| null | Period used for spend (spend metrics only) |
| notes | list of text | Engine notes, e.g. "Spend isn't tracked by agent" or "Spend counts whole campaigns; the outcome filter narrows calls only" |

### AnswerRow

| Field | Type | Rule |
|-------|------|------|
| label | text | Campaign or location name, channel display name, agent name or ID, "Human" / "AI" / "Type unknown", outcome label, date or week start |
| key | text | Matching filter key (for drill-down) |
| value | Figure | Spec 2 `Figure`: value (null shows a dash, with a note), numerator, denominator, denominator_label, confidence (rates only) |

### QueryOptions (response of `GET /query/options`)

| Field | Type | Rule |
|-------|------|------|
| metrics | list of {key, label, kind, denominator_label, description} | The metric table |
| groupings | list of {key, label} | |
| campaigns, channels, locations, agents | list of {key, label} | Known names in the loaded data (agents: ID and name) |
| agent_types, outcomes | list of {key, label} | Fixed lists |
| data_range | {start, end} \| null | |
| examples | list of text | 3 example questions the list can answer (FR-306) |
| quick_questions | list of text | The Ask page's one-click questions: the 3 examples first, then extras, at most 6, no repeats (FR-306a) |
| question_groups | list of {topic, questions} | The "Browse questions" list: 7 topics, 42 questions (FR-306a) |

## Response shapes (AI service)

### QuestionRequest / QuestionResult (`POST /ai/questions`)

Request: `question` (text, 1 to 500 characters after trimming) and `version_mode` (`latest` \|
`all`, default `latest`). The version mode is the reading's default unless the question names
one.

| Field | Type | Rule |
|-------|------|------|
| status | `answered` \| `unsupported` \| `unknown_names` \| `unreadable` | |
| structured | StructuredQuestion \| null | Set when status is `answered` |
| answer | QueryAnswer \| null | Set when status is `answered` |
| notes | list of text | How vague words were read, e.g. "I read 'best' as booking rate" |
| unknown_names | list of {field, name, suggestions[≤3]} | Set when status is `unknown_names` |
| message | text \| null | Plain text for `unsupported`, `unknown_names` and `unreadable` |
| examples | list of text | 3 examples, for `unsupported` |
| cached | bool | True when the saved reading was used |
| cost_usd | float | 0 when cached |

### TakeawaysRequest / TakeawaysResult (`POST /ai/takeaways`)

Request: `page` (`dashboard` \| `spend` \| `agents` \| `paths` \| `scoring`), `version_mode`, and
`agent_type` (`all` \| `human` \| `ai`, default `all`; used on Paths only).

| Field | Type | Rule |
|-------|------|------|
| status | `ok` \| `unchecked` | `unchecked` means fewer than 3 takeaways passed the check |
| takeaways | list of Takeaway | 3 to 5 when `ok`; empty when `unchecked` |
| dropped | int | Takeaways removed by the check |
| message | text \| null | "The AI answer could not be checked against the page, so no takeaways are shown." |
| cached | bool | |
| cost_usd | float | |

Takeaway: `statement`, `next_step`, `figures` (list of {label, shown_value}, at least 1).

### CallSummaryRequest / CallSummary (`POST /ai/call-summaries`)

Request: `call_id`. Response: `call_id`, `updated_at`, `summary`, `went_well` (list),
`could_be_better` (list), `cached`, `cost_usd`.

### SpendReport (`GET /ai/spend`)

| Field | Type | Rule |
|-------|------|------|
| as_of | datetime | When the report was built |
| logged_usd | float | Sum of cost_log, rounded to the cent |
| outside_usd | float | `AI_SPEND_OFFSET_USD` |
| total_usd | float | logged + outside |
| cap_usd | float | 250 |
| left_usd | float | max(0, cap − total) |
| by_purpose | list of BreakdownRow | Always all five purposes, in the order judge, rewrite, question, insights, call summary; zeros where unused |
| by_model | list of BreakdownRow | Cost descending |
| recent | list of CostLogEntry | 20 newest |

BreakdownRow: `key`, `label`, `calls`, `input_tokens`, `output_tokens`, `cost_usd`.

`GET /ai/spend/report.md` renders a SpendReport as markdown in this order: title, as-of date,
the totals table (logged, outside, total, cap, left), the by-purpose table and the by-model
table. Every figure is formatted to the cent.

### AiStatus (from spec 3, one field added)

| Field | Type | Rule |
|-------|------|------|
| cap_reached | bool | True when logged spend + `AI_SPEND_OFFSET_USD` ≥ the $250 cap. Additive |

The spec 4 screens use `ai_enabled` and `cap_reached` to show the off and cap messages before
any press. They never use `limit_reached`, which also covers spec 3's $15 judge limit.

## Changed shapes

- **Analytics `CallHistory`**: gains `has_conversation: bool` (additive).
- **AI `CostLogEntry.purpose`**: the description lists all five purposes.
- **AI `AiStatus`**: gains `cap_reached: bool` (additive).

## States

- **Question**: `answered`, `unsupported`, `unknown_names` or `unreadable`. Only `answered`
  carries numbers. `unreadable` is not saved.
- **Takeaways**: `ok` or `unchecked`. Only `ok` is saved per page, version mode and data state.
- **Any AI request**:
  1. Look in the cache. On a hit, return the saved result with no call and no reservation.
  2. On a miss: key off → 409 "off". Cap reached → 409 "cap".
  3. Otherwise reserve, call Claude, log and save.
  4. If Claude can't be reached → 502 naming "Claude". The reservation is released and
     nothing is saved.
