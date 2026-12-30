# Feature Specification: Spend and Non-Lead View

**Feature Branch**: `002-spend-nonlead-view`

**Created**: 2026-12-29

**Status**: Draft

**Input**: User description: "spec 2 for F4-F5". Spec 2 of 4 from the Conversational Messaging
Async Assessment build prompt and kickoff: F4 marketing-spend view by campaign, channel and
location (using each campaign's daily budget) to show whether marketing attracts the right
callers; F5 non-lead callers shown in the analysis, not dropped.

## Clarifications

### Session 2026-12-29

Owner decisions taken before the spec was written:

- Q: How is a campaign's spend worked out, given only a daily budget? → A: Daily budget × number
  of days in the loaded data (first to last call start date, UTC, both days counted).
- Q: Which outcomes make a caller a "non-lead"? → A: "Not qualified" only. Missed, voicemail and
  unknown outcomes are not non-leads.
- Q: Which cost numbers are shown? → A: Cost per call, cost per lead, cost per booking, return on
  spend, and spend on non-leads.
- Q: How is spend shown by location, when budgets belong to campaigns? → A: Each campaign's spend
  is split across locations by that campaign's share of calls, labeled as an estimate.
- Q: Where does the view live? → A: A new "Spend" page, next to Dashboard.
- Q: Does the spend view follow the "latest version / all versions" toggle? → A: Yes, the same
  toggle, opening in "latest version of each call".
- Q: What is non-lead share divided by? → A: All calls (including missed, voicemail and unknown).
- Q: How are calls with no campaign, an unknown campaign, or a $0 budget treated? → A: They stay
  as rows with calls and non-lead share; cost numbers show "—" with a short note. Totals cover
  paid campaigns only.
- Q: Which channel does a call count under? → A: The call's own marketing channel. Channel spend
  is the sum of spend of campaigns with that channel.
- Q: How are rows ordered? → A: Spend, highest first; rows with $0 or unknown spend last; ties by
  name.
- Q: Does a campaign with a budget but no calls still count? → A: Yes: row with 0 calls, in total
  spend, "Not linked to a location" row in the location table.
- Q: How is return on spend shown? → A: "$3.41 per $1" (booked revenue per dollar spent).

### Session 2026-12-29 (clarify)

- Q: Should the Spend page show a chart, or tables only? → A: One stacked bar chart for campaigns:
  each bar is the campaign's spend, split into spend on non-leads and the rest; tables below.
- Q: Should the page point out problem rows? → A: Yes. Rows whose non-lead share is above the
  "All calls" non-lead share get a plain tag "Above average non-leads", in every table.
- Q: When are spend numbers rounded to cents? → A: Only when shown. All sums, splits and
  divisions use full precision.
- Analyze fixes (2026-12-29), owner decisions: with no campaigns loaded, channel and location
  rows show spend "—" with "Upload a campaigns file to see spend."; $0 channel and location rows
  use the note "No paid campaigns"; no-campaigns-file edge case reworded to one "Unknown
  campaign" row.
- Q: How fast must the Spend page show its numbers for the sample data? → A: Within 2 seconds of
  opening the page or switching the version toggle, on a normal laptop.

### Session 2026-12-29 (convergence)

- Q: The Spend page uses the compact version switch (short labels, caption behind an info
  mark), as the Dashboard does; keep it? → A: Keep it; spec 1 FR-018 now describes the switch,
  and FR-119 and US4 follow it.

### Session 2026-12-30

- Q: Which dates set the spend period? → A: Local call dates, the same rule as the Dashboard
  (spec 1 FR-016). The sample period becomes Aug 31 – Oct 29, 2026, still 60 days, so spend is
  unchanged. FR-102 updated.

- Q: Which tab names should the marketer see? → A: Rename only the unclear ones: Spend → "Campaign
  spend", Paths → "Call steps", Scoring → "Call quality", Call history → "Find a call". Dashboard,
  Ask a question, Agents, AI spend and Upload data keep their names. Each page title matches its
  tab. FR-101 now says
  "Campaign spend".
- Q: Keep the "Count calls by" switch (Latest / All versions)? → A: No. Remove it from every page;
  every page counts the latest version of each call, with no line explaining it. Find a call still
  lists every version of a call. The services keep their version mode option (default latest); the
  app never asks for all versions. FR-119 now
  says so.

## User Scenarios & Testing *(mandatory)*

The user is the same marketer as in spec 1 (technical skill roughly 3-4 out of 10). Their main
goal from the kickoff: see whether marketing attracts the right callers, and use that to decide
where future money goes. Callers who were not real prospects still matter: "if I spent $1,000
and 20% of callers weren't a lead, I can rethink targeting".

### User Story 1 - See spend and cost per result by campaign (Priority: P1)

The marketer opens the Spend page and sees one row per campaign with its spend for the period,
its calls, and what each call, lead and booking cost, plus how much booked revenue each dollar
returned. A totals line sums the paid campaigns.

**Why this priority**: This is the core of F4 and answers the brief's main question: which
campaigns are worth the money.

**Independent Test**: Load the sample data, open the Spend page, and compare every campaign row
and the totals line with an independent manual calculation.

**Acceptance Scenarios**:

1. **Given** the sample data is loaded, **When** the marketer opens the Spend page, **Then** they
   see the period used ("Sep 1, 2026 – Oct 30, 2026, 60 days") and one row per campaign with
   spend, calls, cost per call, cost per lead, cost per booking and return on spend.
2. **Given** a campaign with a $150 daily budget and 60 days in the data, **When** the page
   loads, **Then** its spend shows "$9,000.00".
3. **Given** campaigns with a $0 budget, calls with no campaign, and calls whose campaign is not
   in the loaded campaigns, **When** the page loads, **Then** each appears as its own row below
   the paid campaigns, with its calls counted and every cost number shown as "—" with a short
   note ("No budget", "No campaign", "Campaign not in the campaigns file").
4. **Given** the sample data, **When** the page loads, **Then** the totals line shows total spend
   "$85,800.00" and its cost numbers use only calls of campaigns with a budget above $0.

---

### User Story 2 - See how much spend drew non-lead callers (Priority: P2)

On every row the marketer sees what share of calls were "Not qualified" and how many dollars of
that row's spend went to drawing those callers.

**Why this priority**: This is F5 and the kickoff's explicit ask: non-leads are shown and
measured, not dropped.

**Independent Test**: Load the sample data and check, for every row and the totals line, that
non-lead share equals "Not qualified" calls ÷ all calls in the row and that spend on non-leads
equals spend × that share.

**Acceptance Scenarios**:

1. **Given** a campaign with $9,000 spend, 600 calls and 150 "Not qualified" calls, **When** the
   page loads, **Then** its row shows non-lead share "25.0% — 150 of 600 calls" and spend on
   non-leads "$2,250.00".
2. **Given** a row with missed, voicemail and unknown-outcome calls, **When** non-lead share is
   shown, **Then** those calls are in the denominator but not in the non-lead count.
3. **Given** a row with no spend (no budget, no campaign, unknown campaign), **When** the page
   loads, **Then** non-lead share is still shown and spend on non-leads shows "—".
4. **Given** the "All calls" non-lead share is 32.4%, **When** a row's non-lead share is 40.0%,
   **Then** that row carries the tag "Above average non-leads"; a row at 32.4% or lower does not.
5. **Given** the sample data, **When** the page loads, **Then** a bar chart above the campaign
   table shows one bar per campaign with spend, each split into "Spend on non-leads" and "Other
   spend".

---

### User Story 3 - Compare channels and locations (Priority: P3)

Below the campaign table the marketer sees the same numbers grouped by marketing channel and by
location, so they can tell which channels and which service areas draw the best callers for the
money.

**Why this priority**: Adds the channel and location views named in F4, on top of the campaign
view.

**Independent Test**: Load the sample data and compare every channel row and location row with
an independent manual calculation, including the location spend split.

**Acceptance Scenarios**:

1. **Given** the sample data, **When** the page loads, **Then** the channel table has one row per
   marketing channel that has calls, each call counted under its own marketing channel (calls
   with no campaign included), and channel spend equal to the sum of spend of campaigns whose
   channel matches.
2. **Given** a campaign with $9,000 spend whose calls are 40% at Location A and 60% at Location
   B, **When** the page loads, **Then** that campaign adds $3,600 to Location A's spend and
   $5,400 to Location B's.
3. **Given** the location table is shown, **When** the marketer reads it, **Then** a caption
   says location spend is an estimate: "Location spend is estimated by splitting each campaign's
   budget by its share of calls at each location."

---

### User Story 4 - Switch between latest and all versions (Priority: P4)

The Spend page has the same "latest version / all versions" toggle as the dashboard, opening on
"latest version of each call", with the same caption.

**Why this priority**: Keeps the Spend page consistent with the dashboard; the default already
gives correct per-call numbers.

**Independent Test**: Switch the toggle on the sample data and confirm call counts change from
5,000 to 5,411 while spend stays the same.

**Acceptance Scenarios**:

1. **Given** the Spend page is open, **When** it first loads, **Then** "Latest version of each
   call" is selected (the switch's "Latest" segment, spec 1 FR-018).
2. **Given** "All versions" is selected, **When** numbers refresh, **Then** call counts, outcome
   counts and revenue count every version, spend is unchanged, and the caption "All versions
   counts every update of a call, so one call can be counted more than once." is available
   beside the switch (on hover of its "i" mark and to screen readers, spec 1 FR-018).

---

### Edge Cases

- No calls loaded: the page shows "No calls loaded yet. Upload a calls file to see spend." and no
  tables.
- Calls loaded but no campaigns file: every call with a campaign ID is in the one "Unknown
  campaign" row (note "Campaign not in the campaigns file"); channel and location rows show spend
  "—" with the note "Upload a campaigns file to see spend." (FR-117); total spend shows "—" with the note "Upload a campaigns file to see
  spend."
- All calls on one day: the period is 1 day and spend is one day's budget.
- A row with spend but zero leads (or zero bookings): cost per lead (or per booking) shows "—"
  with a note ("No leads yet" / "No bookings yet"), not $0 or infinity.
- A row with spend but zero booked revenue: return on spend shows "$0.00 per $1".
- Loaded campaign with a budget above $0 but no calls in the data: its spend still counts. It
  gets a row with 0 calls, its spend is in total spend, its cost numbers show "—" ("No calls
  yet"), and in the location table its spend goes to a "Not linked to a location" row (FR-104a).
- A call's marketing channel differs from its campaign's channel: the call counts under its own
  channel; its campaign's spend counts under the campaign's channel.
- Unknown location: calls whose location is not in the loaded locations form an "Unknown
  location" row and receive their share of campaign spend.
- Data service down or slow: the same "can't reach the data" message and "Try again" button as
  the dashboard (spec 1 FR-020c).

## Requirements *(mandatory)*

### Functional Requirements

**Page and period**

- **FR-101**: The app MUST have a spend page, labelled "Campaign spend" in the navigation and as
  its title (renamed from "Spend"), reachable from the main navigation after "Ask a question".
- **FR-102**: The period MUST run from the earliest to the latest call start date in the data
  for the selected version mode, using each call's local start date at its location (UTC when
  unknown; spec 1 FR-016), counting both days. The page MUST show it as
  "[start date] – [end date], [N] days" (e.g., "Aug 31, 2026 – Oct 29, 2026, 60 days").
- **FR-103**: A campaign's spend MUST equal its daily budget × the number of days in the period.

**Campaign table (F4)**

- **FR-104**: The campaign table MUST have one row per campaign that has calls in the data, plus
  separate rows for "No campaign" and "Unknown campaign" when such calls exist. Unknown campaigns
  form one row (same grouping as spec 1 FR-017a).
- **FR-104a**: A loaded campaign with a budget above $0 and no calls in the data MUST still have a
  row with 0 calls and its spend; its spend MUST count in total spend and in the channel table;
  its cost numbers MUST show "—" with the note "No calls yet". In the location table its spend
  MUST go to a "Not linked to a location" row.
- **FR-105**: Each row MUST show: spend, calls, leads (booked + qualified lead), bookings, booked
  revenue, cost per call (spend ÷ calls), cost per lead (spend ÷ leads), cost per booking
  (spend ÷ bookings), and return on spend (booked revenue ÷ spend).
- **FR-106**: Return on spend MUST be shown as dollars of booked revenue per $1 spent, e.g.,
  "$3.41 per $1".
- **FR-107**: For rows with no spend (budget $0, "No campaign", "Unknown campaign"), spend MUST
  show "$0.00" for a $0 budget and "—" when spend is unknown; every cost number and spend on
  non-leads MUST show "—" with a short note: "No budget", "No campaign", or "Campaign not in the
  campaigns file".
- **FR-108**: A totals line MUST show total spend, and calls, leads, bookings, booked revenue and
  cost numbers counting only calls of campaigns with a budget above $0. Its caption MUST say
  "Totals include paid campaigns only."

**Non-leads (F5)**

- **FR-109**: A non-lead MUST be a call whose outcome is "Not qualified". Missed, voicemail and
  unknown outcomes are not non-leads.
- **FR-110**: Every row and the totals line MUST show non-lead share = non-lead calls ÷ all
  calls in that row (missed, voicemail and unknown included in the denominator).
- **FR-111**: Every row with spend MUST show spend on non-leads = spend × non-lead share. The
  totals line MUST show the sum over paid campaigns.
- **FR-112**: The totals line MUST also show non-lead share across all calls in the data, labeled
  "All calls", next to the paid-campaigns figure.
- **FR-112a**: In every table, a row whose non-lead share is strictly above the "All calls"
  non-lead share (FR-112) MUST carry the plain tag "Above average non-leads". Rows with 0 calls
  get no tag.
- **FR-113**: No call MUST ever be dropped from any count on this page because of its outcome.

**Channel and location tables (F4)**

- **FR-114**: The channel table MUST group calls by each call's own marketing channel. Channel
  spend MUST be the sum of spend of campaigns whose channel matches. Cost numbers MUST divide
  that spend by all calls in the channel row, including calls with no campaign or an unknown
  campaign.
- **FR-115**: The location table MUST group calls by location, with an "Unknown location" row
  when needed. A location's spend MUST be the sum, over campaigns, of campaign spend × (that
  campaign's calls at the location ÷ that campaign's calls), plus the "Not linked to a location"
  row from FR-104a when needed.
- **FR-116**: The location table MUST carry the caption "Location spend is estimated by splitting
  each campaign's budget by its share of calls at each location."
- **FR-117**: Channel and location rows MUST show the same columns as campaign rows (FR-105,
  FR-110, FR-111) and the same "—" rules (FR-120). A channel or location row with $0 spend MUST
  show its cost numbers and spend on non-leads as "—" with the note "No paid campaigns". When no
  campaigns are loaded, every channel and location row MUST show spend, every cost number and
  spend on non-leads as "—" with the note "Upload a campaigns file to see spend."; calls and
  non-lead share are still shown.

**Shared rules**

- **FR-117a**: Above the campaign table the page MUST show one bar chart with one bar per
  campaign row that has spend above $0, in table order. Each bar MUST be split into "Spend on
  non-leads" and "Other spend", with a legend and readable text labels (spec 1 accessibility
  rule). Rows with $0 or unknown spend are not charted.
- **FR-118**: Rows in every table MUST be ordered by spend, highest first. Rows with $0 or unknown
  spend MUST come last. Ties MUST be ordered by name.
- **FR-119**: The page MUST count the latest version of each call, as the Dashboard does (spec 1
  FR-018, updated 2026-12-30), with no version switch. Spend depends only on the period.
- **FR-120**: Every rate, share and cost MUST show its denominator in a plain caption (e.g.,
  "Cost per lead $42.10 — $9,000.00 across 214 leads"). When the denominator is zero, the value
  MUST show "—" with a plain note, never zero or infinity.
- **FR-120a**: All calculations (spend, splits, sums, costs, shares) MUST use full precision.
  Values MUST be rounded only when shown (money to cents, percentages to 1 decimal, per spec 1
  FR-020b). Shown amounts may therefore differ from a shown total by a few cents.
- **FR-121**: Labels, display names, number formats and the "can't reach the data" message MUST
  follow spec 1 FR-020, FR-020a, FR-020b and FR-020c. Campaign and location names MUST be shown,
  not IDs.
- **FR-122**: All features in this spec MUST work without any AI model.
- **FR-123**: The Spend page MUST read the same loaded data as the dashboard; it MUST NOT need any
  new upload or file.

### Glossary

- **Period**: the days from the earliest to the latest call start date, UTC, both counted.
- **Spend**: daily budget × days in the period. An estimate; no actual ad spend is loaded.
- **Lead**: a call with outcome "Booked" or "Qualified lead".
- **Non-lead**: a call with outcome "Not qualified".
- **Paid campaign**: a loaded campaign with a daily budget above $0.
- **No campaign**, **Unknown campaign**, **Unknown location**: as in spec 1.

### Key Entities *(include if feature involves data)*

No new stored data. The page uses spec 1's entities:

- **Campaign**: its daily budget and channel give spend per campaign and per channel.
- **Call** (latest version or all versions): campaign, marketing channel, location, outcome and
  revenue give the calls, leads, bookings, non-leads and revenue per row.
- **Location**: names the location rows.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-101**: For the sample data, the page shows a 60-day period and total spend of $85,800.00.
- **SC-102**: Every number on the Spend page matches an independent manual calculation over the
  same data, for both version modes. The reference numbers come from separate test code that
  shares nothing with the page's calculation code.
- **SC-103**: Call counts in each of the campaign, channel and location tables add up to total
  calls; location spend across all location rows adds up to total spend, checked on
  unrounded values (difference under $0.01).
- **SC-104**: Zero calls are left out of any table because of their outcome; "Not qualified"
  calls appear in every count and denominator.
- **SC-105**: A marketer can answer "which campaign has the highest cost per lead?" and "how much
  of my spend drew non-lead callers?" from the Spend page within 1 minute of opening it, without
  help.
- **SC-106**: The Spend page works with AI turned off.
- **SC-107**: With the sample data loaded, all numbers and the chart on the Spend page are shown
  within 2 seconds of opening the page or switching the version toggle, on a normal laptop.

## Assumptions

- Spec 1 is built and its data rules apply unchanged (cleaning, unknown campaigns and locations,
  latest-version logic, display names and formats, error message, timeouts).
- Spend is an estimate from the daily budget; campaigns are assumed to run every day of the
  period. Actual ad spend data is out of scope.
- In "All versions" mode the period is still based on call start dates, so it rarely differs
  from "latest version"; revenue counts every version, as on the dashboard.
- No date-range filter in this spec; the period always covers all loaded calls.
- Agent analysis and scoring (F6-F9) and AI features (F10-F12) are separate later specs.
- Production auth, multi-tenancy, cloud deployment, polished UI and scale are out of scope (per
  brief).
