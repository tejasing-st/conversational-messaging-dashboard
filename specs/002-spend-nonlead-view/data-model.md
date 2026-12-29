# Data Model: Spend and Non-Lead View

No new stored data. Ingestion's tables (call versions, campaigns, locations) are unchanged; see
[../001-call-data-dashboard/data-model.md](../001-call-data-dashboard/data-model.md). Everything
below is computed by Analytics per request and returned by `GET /metrics/spend`
([contracts/analytics-spend.openapi.yaml](./contracts/analytics-spend.openapi.yaml)).

## Inputs

| Source | Fields used |
|--------|-------------|
| Call version | `call_id`, `started_at`, `updated_at`, `campaign_id`, `marketing_channel`, `location_id`, `outcome`, `revenue_usd` |
| Campaign | `campaign_id`, `name`, `channel`, `daily_budget_usd` |
| Location | `location_id`, `name` |

Call set: latest version of each call (`version_mode=latest`) or every version (`all`), using
spec 1's latest-version rule.

## Derived values

| Name | Definition | Spec |
|------|------------|------|
| `period_start`, `period_end` | min / max UTC date of `started_at` in the call set | FR-102 |
| `period_days` | `period_end − period_start + 1` | FR-102 |
| campaign spend | `daily_budget_usd × period_days`, every loaded campaign | FR-103, FR-104a |
| calls | calls in the row | FR-105 |
| leads | outcome `booked` or `qualified_lead` | FR-105 |
| bookings | outcome `booked` | FR-105 |
| booked revenue | sum of `revenue_usd` over booked calls in the row | FR-105 |
| non-leads | outcome `not_qualified` | FR-109 |
| cost per call / lead / booking | spend ÷ calls / leads / bookings | FR-105 |
| return on spend | booked revenue ÷ spend | FR-105, FR-106 |
| non-lead share | non-leads ÷ calls (all outcomes in denominator) | FR-110 |
| spend on non-leads | spend × non-lead share | FR-111 |
| all-calls non-lead share | non-leads ÷ calls over the whole call set | FR-112 |
| above-average flag | row non-lead share > all-calls non-lead share and calls > 0 | FR-112a |

All values at full precision; no rounding in Analytics (FR-120a).

## Row kinds

Every table row has a `kind` that drives its "—" rules (FR-107, FR-104a):

| Kind | Applies to | Spend | Cost numbers, spend on non-leads | Note |
|------|-----------|-------|----------------------------------|------|
| `paid` | campaign with budget > 0 and calls > 0 | number | numbers (null + note if denominator 0) | "No leads yet" / "No bookings yet" |
| `paid_no_calls` | campaign with budget > 0 and 0 calls | number | null | "No calls yet" |
| `no_budget` | campaign with budget 0 | 0 | null | "No budget" |
| `no_campaign` | calls with empty `campaign_id` | null | null | "No campaign" |
| `unknown_campaign` | calls whose `campaign_id` is not loaded | null | null | "Campaign not in the campaigns file" |
| `no_paid_campaigns` | channel or location row with spend 0 | 0 | null | "No paid campaigns" |
| `no_campaigns_loaded` | every channel and location row when no campaigns are loaded | null | null | "Upload a campaigns file to see spend." |

Channel and location rows use `kind` = `paid` when their spend > 0, otherwise
`no_paid_campaigns` (spend 0, note "No paid campaigns"). When the campaigns list is empty, every
channel and location row is `no_campaigns_loaded` (FR-117). Exception: the location row "Not linked to a location"
(`kind` = `paid_no_calls`, 0 calls, spend = sum of `paid_no_calls` campaign spend).

## Tables

- **Campaign rows** (FR-104, FR-104a): one per loaded campaign with calls or with budget > 0,
  plus one "No campaign" and one "Unknown campaign" row when such calls exist. Label = campaign
  name.
  - A loaded $0-budget campaign with no calls is not listed (no calls, no spend).
- **Channel rows** (FR-114): one per `marketing_channel` value with calls or with campaign spend.
  - Calls are grouped by the call's own channel.
  - Spend = sum of spend of loaded campaigns whose `channel` matches.
  - Label = channel display name (spec 1 FR-020a).
- **Location rows** (FR-115, FR-116):
  - One row per location with calls; label = location name, or "Unknown location".
  - Location spend = Σ over paid campaigns with calls of campaign spend × (campaign calls at the
    location ÷ campaign calls).
  - Calls from no-campaign, unknown-campaign and $0 campaigns add calls but no spend.
  - Plus "Not linked to a location" when a `paid_no_calls` campaign exists.
- **Totals** (FR-108, FR-110, FR-111, FR-112):
  - Total spend = sum of spend over `paid` + `paid_no_calls` campaigns.
  - Calls, leads, bookings, booked revenue and non-leads = sums over `paid` campaign rows.
  - Cost numbers and return on spend = total spend ÷ those sums (same "—" rules).
  - Non-lead share = paid non-leads ÷ paid calls.
  - Spend on non-leads = sum of the `paid` rows' values.
  - Also carries the all-calls non-lead share (whole call set, FR-112).
- **Chart bars** (FR-117a): one per campaign row with spend > 0, in table order. Each bar has
  `non_lead_spend` and `other_spend` (= spend − non_lead_spend).
  - A `paid_no_calls` campaign is charted as all "Other spend".

## Ordering (FR-118)

Within each table, rows with spend > 0 are sorted by spend descending, then label ascending.
Rows with spend 0 or null follow, sorted by label ascending.

## Invariants (tests)

- Calls summed over the rows of each table equal calls in the call set (SC-103).
- Location spend summed over location rows equals total spend, within $0.01 (SC-103).
- Channel spend summed over channel rows equals total spend.
- Non-lead counts summed over the rows of each table equal non-leads in the call set (SC-104).
- Spend is the same in both version modes when the period is the same (FR-119).
