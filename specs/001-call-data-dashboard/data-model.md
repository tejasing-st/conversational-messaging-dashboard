# Data Model: Call Data Upload, Cleaning and Core Dashboard

All stored entities are owned by the **Ingestion** service (SQLite). Analytics and Gateway store
nothing. Field names match the brief's CSV columns.

## CallVersion

One row of `calls.csv`. Identity: (`call_id`, `updated_at`).

| Field | Type | Required | Validation (row is skipped if it fails, FR-007) |
|-------|------|----------|-------------------------------------------------|
| call_id | text | yes | non-empty |
| started_at | timestamp, UTC | yes | ISO 8601, parseable |
| ended_at | timestamp, UTC | yes | ISO 8601, parseable; not before `started_at` |
| duration_seconds | integer | yes | whole number, >= 0 |
| caller_number_hash | text | yes | non-empty |
| tracking_number | text | yes | non-empty |
| campaign_id | text | no | empty means "No campaign" (FR-010) |
| marketing_channel | enum | yes | paid_search, social, display, organic, direct, referral |
| location_id | text | yes | non-empty |
| answered | boolean | yes | `true` or `false` |
| outcome | enum | no | booked, qualified_lead, not_qualified, missed, voicemail; empty means "Unknown / not yet classified" (FR-009) |
| revenue_usd | decimal | no | number when present |
| agent_id | text | no | — |
| updated_at | timestamp, UTC | yes | ISO 8601, parseable |

Rules:

- A row with the same (`call_id`, `updated_at`) as a stored row is ignored on merge (FR-004).
  The same rule applies to exact repeats inside one file.
- A booked row with empty `revenue_usd`, or a non-booked row with `revenue_usd`, is loaded and
  reported as a warning (FR-007a).
- A `campaign_id` or `location_id` not found in loaded campaigns or locations is stored as-is and
  reported as a warning (FR-010a). It is shown as "Unknown campaign" / "Unknown location" until a
  matching row is loaded (FR-010b).

## Call (derived, not stored)

All CallVersions sharing a `call_id`. Its **latest version** is the one with the greatest
`updated_at`. Built by Analytics at request time.

## Campaign

Row of `campaigns.csv`. Identity: `campaign_id`.

| Field | Type | Required | Validation |
|-------|------|----------|------------|
| campaign_id | text | yes | non-empty |
| name | text | yes | non-empty |
| channel | enum | yes | same values as `marketing_channel` |
| daily_budget_usd | decimal | yes | number, >= 0 |

On merge, an existing `campaign_id` is overwritten by the new row. If one file repeats a
`campaign_id`, the last row wins and a warning is reported (FR-007b).

## Location

Row of `locations.csv`. Identity: `location_id`.

| Field | Type | Required | Validation |
|-------|------|----------|------------|
| location_id | text | yes | non-empty |
| name | text | yes | non-empty |
| timezone | text | yes | valid IANA time zone name |

On merge, an existing `location_id` is overwritten by the new row. If one file repeats a
`location_id`, the last row wins and a warning is reported (FR-007b).

## Upload

One file upload. Identity: `upload_id`.

| Field | Type | Notes |
|-------|------|-------|
| upload_id | integer | generated |
| file_type | enum | calls, campaigns, locations |
| mode | enum | merge, replace |
| uploaded_at | timestamp, UTC | |
| rows_loaded | integer | |
| rows_ignored_as_repeats | integer | exact repeats (calls only) |
| rows_skipped | integer | invalid rows |
| warnings | integer | rows loaded with a warning (counted in rows_loaded) |

## UploadIssue

A skipped row or a warning attached to an Upload.

| Field | Type | Notes |
|-------|------|-------|
| upload_id | integer | links to Upload |
| row_number | integer or empty | spreadsheet line number (header = 1, first data row = 2); empty for file-level warnings such as extra columns |
| severity | enum | skipped, warning |
| reason | text | plain-language message (FR-020) |

## State transitions

- Every upload runs as one all-or-nothing transaction per file (FR-005a).
- **Replace** upload of a file type: delete all stored rows of that type, then load the file.
- **Merge** upload: calls are added (exact repeats ignored); campaigns and locations are upserted.

## Derived metrics (computed by Analytics)

For the selected version mode (`latest` = one row per call, `all` = every CallVersion):

| Metric | Definition | Requirement |
|--------|------------|-------------|
| total_calls | count of rows | FR-012 |
| answer_rate | rows with `answered = true` ÷ total_calls | FR-013 |
| booking_rate | rows with `answered = true` and outcome `booked` ÷ rows with `answered = true`; caption label "answered calls" | FR-012a |
| outcome_breakdown | count and share per outcome (display names per FR-020a), plus "Unknown / not yet classified"; share = count ÷ total_calls | FR-014 |
| total_revenue | sum of `revenue_usd` | FR-015 |
| revenue_per_call | total_revenue ÷ total_calls | FR-015 |
| average_booking_value | total_revenue ÷ rows with outcome `booked` | FR-015 |
| calls_by_day | count per UTC date of `started_at`, every day from first to last call date, zero-call days as 0 | FR-016 |
| average_duration_seconds | mean of `duration_seconds` | FR-017 |
| calls_by_campaign | count and share per campaign name, "No campaign", "Unknown campaign" | FR-017a |

A rate or average whose denominator is zero is returned as empty with a plain-language note, not
as zero. Every rate, share and average is returned with its numerator and denominator so the UI
can caption it (FR-022).
