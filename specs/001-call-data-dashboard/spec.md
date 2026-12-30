# Feature Specification: Call Data Upload, Cleaning and Core Dashboard

**Feature Branch**: `001-call-data-dashboard`

**Created**: 2026-12-28

**Status**: Draft

**Input**: User description: "Identify the spec from the project document (Conversational Messaging
Async Assessment build prompt). Spec 1 of 4: F1 upload CSVs with backend processing, F2 clean
messy data, F3 core call-performance dashboard."

## Clarifications

### Session 2026-12-28

- Q: What should "revenue per call" be divided by? → A: Show both, clearly labeled: total
  revenue ÷ all calls, and total revenue ÷ booked calls (average booking value).
- Q: What should happen to a call whose campaign or location doesn't appear in the uploaded
  campaigns or locations files? → A: Load the call, show it as "Unknown campaign" / "Unknown
  location", and list it as a warning in the upload summary (Option A).
- Q: What should happen to a calls row with a bad value (unknown channel or outcome, unreadable
  timestamp, negative duration, end time before start time)? → A: Skip the row and report it
  with a plain-language reason.
- Q: If calls are uploaded before the campaigns or locations file, should those calls update
  automatically to the real names once that file is uploaded? → A: Yes, names update
  automatically on later upload (Option A).
- Q: What is the longest a marketer should need to get from opening the product to seeing the
  dashboard for the sample data, without help? → A: Under 5 minutes.
- Readiness-checklist review (2026-12-28), owner decisions: empty or non-CSV file rejected whole;
  revenue/outcome mismatch loaded with a warning; extra columns ignored with one warning; repeated
  reference ID in one file → last row wins with a warning; spreadsheet line numbers in reports;
  summary shows totals plus first 100 issues; all-or-nothing upload per file; no past-uploads
  page; "Processing…"/"Loading…" messages; outcome shares divided by all calls; duration labeled
  as including ring time; caption explaining "All versions"; FR-011 reworded (no outcome ever
  excluded); display names and formats (FR-020a, FR-020b); plain-language rule (FR-020);
  accessibility out of scope except chart labels; "Try again" message when a service is down
  (FR-020c); one error shape and 422 for invalid input; timeouts 10 s reads / 60 s uploads;
  gateway spec merged from service specs; calls by campaign (FR-017a); Replace drops → "Unknown
  campaign"; SC-005 timed walkthrough; SC-002 independent test code.

### Session 2026-12-29 (convergence)

- Q: The version switch was made compact (short labels, caption behind an info mark); keep it or
  restore the visible caption? → A: Keep the compact switch and record it in FR-018.
- Q: Upload messages name the column ("Duration (column duration_seconds)") and repeated IDs
  quote the ID; remove them or record them? → A: Record them as exceptions in FR-020.
- Q: Call history shows the raw agent ID; how should the Agent field read? → A: The agent's name
  from the agents file, falling back to the agent ID when no agents file is loaded or the agent
  has no name.

### Session 2026-12-30

- Q: Should the Dashboard show a booking rate, and out of which calls? → A: Yes, as a headline
  tile right after the answer rate, counted out of answered calls (booked ÷ answered), the same
  rule as the Agents, Paths and Ask pages, so the pages agree (30.5% on the sample data). The
  outcome breakdown keeps the Booked share of all calls.
- Q: Which tab names should the marketer see? → A: Rename only the unclear ones: Spend → "Campaign
  spend", Paths → "Call steps", Scoring → "Call quality", Call history → "Find a call". Dashboard,
  Ask a question, Agents, AI spend and Upload data keep their names. Each page title matches its
  tab. FR-019 names the call page.
- Q: Which page does the app open on? → A: The Dashboard (it used to open on Upload data). Upload
  data stays the last tab. FR-019a added.
- Q: Which date does a call count on in "calls per day"? → A: Its location's local date (the
  location's IANA timezone), not the UTC date: an 8 pm call in Los Angeles is an evening call. A
  call with no known location or timezone uses its UTC date. The same rule is used by the spend
  period and by Ask, so pages agree. On the sample data 322 of 5,000 calls move one day; the
  period stays 60 days (Aug 31 – Oct 29, 2026). FR-016 updated.
- Q: Keep the "Count calls by" switch (Latest / All versions)? → A: No. Remove it from every page;
  every page counts the latest version of each call, with no line explaining it. Find a call still
  lists every version of a call. The services keep their version mode option (default latest); the
  app never asks for all versions. FR-018 now says so.

## User Scenarios & Testing *(mandatory)*

The user is a marketer at a home-services brand (technical skill roughly 3-4 out of 10). They can
open a CSV and read a dashboard, and want clear, actionable numbers about inbound calls.

### User Story 1 - Upload call data (Priority: P1)

The marketer uploads the calls, campaigns and locations CSV files. For each upload they choose
whether the new data is merged with what is already loaded or replaces it. After the upload they
see a plain-language summary of how many rows were loaded and which rows were skipped and why.

**Why this priority**: Nothing else works without data in the system.

**Independent Test**: Upload the three sample CSVs into an empty system and confirm the summary
reports the loaded and skipped row counts correctly.

**Acceptance Scenarios**:

1. **Given** no data is loaded, **When** the marketer uploads valid calls, campaigns and
   locations files, **Then** all rows are loaded and the summary shows the row count per file.
2. **Given** data is loaded, **When** the marketer uploads a file and chooses "Replace",
   **Then** the previous data of that file type is removed and only the new file's rows remain.
3. **Given** data is loaded, **When** the marketer uploads a file and chooses "Merge",
   **Then** the new rows are added to the existing data.
4. **Given** a file contains some invalid rows, **When** it is uploaded, **Then** the valid rows
   are loaded and each skipped row is listed with a plain-language reason.
5. **Given** a file is missing required columns, **When** it is uploaded, **Then** the marketer
   sees a plain-language message naming the missing columns.

---

### User Story 2 - See core call performance (Priority: P2)

The marketer opens the dashboard and sees total calls, answer rate, outcome breakdown, revenue
(total and per call), calls over time and average call duration.

**Why this priority**: This is the core visibility the marketing team lacks today.

**Independent Test**: Load the sample data and confirm each dashboard number matches a manual
calculation over the same data.

**Acceptance Scenarios**:

1. **Given** data is loaded, **When** the marketer opens the dashboard, **Then** they see total
   calls, answer rate, outcome breakdown, total revenue, revenue per call, average booking
   value, calls over time and average duration.
2. **Given** some calls have no outcome, **When** the outcome breakdown is shown, **Then** those
   calls appear in a category labeled "Unknown / not yet classified".
3. **Given** some calls have no campaign, **When** results are grouped by campaign, **Then**
   those calls appear in a group labeled "No campaign".
4. **Given** some calls are not leads (e.g., not_qualified), **When** the dashboard is shown,
   **Then** those calls are counted and visible, not removed.
5. **Given** no data is loaded, **When** the marketer opens the dashboard, **Then** they see a
   plain-language message telling them to upload data.

---

### User Story 3 - Choose latest or all call versions (Priority: P3)

The same call can appear several times because it was updated later (for example, its outcome was
filled in two days after the call). The marketer can switch the dashboard numbers between "latest
version of each call" and "all versions".

**Why this priority**: Gives the marketer control over how updated calls are counted.

**Independent Test**: Load the sample data (5,411 rows, 5,000 unique calls) and confirm total
calls shows 5,000 with "latest version" and 5,411 with "all versions".

**Acceptance Scenarios**:

1. **Given** a call has several versions, **When** "latest version" is selected, **Then** only
   the version with the most recent update time counts in the dashboard numbers.
2. **Given** a call has several versions, **When** "all versions" is selected, **Then** every
   version counts in the dashboard numbers.
3. **Given** a toggle choice was made, **When** the marketer views any dashboard number, **Then**
   the page shows which choice is active.

---

### User Story 4 - View a call's history (Priority: P4)

The marketer opens a single call and sees every version of it in time order, with what changed
between versions.

**Why this priority**: Explains why numbers change between "latest" and "all versions" and builds
trust in the data.

**Independent Test**: Open call `c_000113` from the brief example and confirm two versions are
shown, with the outcome changing from empty to qualified_lead.

**Acceptance Scenarios**:

1. **Given** a call has several versions, **When** the marketer opens it, **Then** all versions
   are listed in update-time order.
2. **Given** two versions differ, **When** they are shown, **Then** the changed fields are
   highlighted.

---

### Edge Cases

- The same call appears in a merged upload with an update time already loaded: the exact repeat
  (same call ID and same update time) is ignored.
- A call references a campaign or location that is not in the uploaded campaigns or locations
  file: the call is loaded, shown as "Unknown campaign" / "Unknown location", and listed as a
  warning in the upload summary.
- A row has a value outside the allowed list (e.g., unknown marketing channel or outcome): the
  row is skipped and reported with a plain-language reason.
- A row has an unreadable timestamp, a negative duration, or an end time before its start time:
  the row is skipped and reported with a plain-language reason.
- A booked call has no revenue, or a non-booked call has revenue: the row is loaded, counted in
  metrics, and listed as a warning.
- An uploaded file is empty or is not a CSV: the whole file is rejected with a plain message
  (e.g., "This file is empty", "This isn't a CSV file") and nothing is loaded.
- A file has extra columns not in the schema: they are ignored and one warning names them.
- A campaigns or locations file repeats the same ID: the last row wins and a warning is listed.
- An upload fails partway through: nothing from that file is kept; data stays as it was before
  the upload.
- An upload has many skipped rows or warnings: the summary states the totals and lists the first
  100 issues.
- Calls are uploaded before their campaigns or locations files: the calls show as "Unknown
  campaign" / "Unknown location" until the matching file is uploaded, then show the real names
  without re-uploading the calls.
- Campaigns are replaced and a campaign used by calls is not in the new file: those calls show
  "Unknown campaign".
- A day in the date range has no calls: the calls-over-time view shows it as zero.
- A backend part is not running or does not answer in time: the marketer sees "The dashboard
  can't reach the data right now. Please try again in a minute." with a "Try again" button.

## Requirements *(mandatory)*

### Functional Requirements

**Upload (F1)**

- **FR-001**: System MUST let the marketer upload calls, campaigns and locations CSV files.
- **FR-001a**: Required columns per file type:
  - calls: call_id, started_at, ended_at, duration_seconds, caller_number_hash, tracking_number,
    campaign_id, marketing_channel, location_id, answered, outcome, revenue_usd, agent_id,
    updated_at
  - campaigns: campaign_id, name, channel, daily_budget_usd
  - locations: location_id, name, timezone
- **FR-002**: System MUST ask the marketer to choose "Merge" or "Replace" for each upload.
- **FR-003**: "Replace" MUST remove all previously loaded data of that file type before loading
  the new file.
- **FR-004**: "Merge" MUST add the new rows to the existing data of that file type. A call row
  with the same call ID and update time as a row already loaded, or as an earlier row in the same
  file, MUST be ignored, so re-uploading the same file does not double-count.
- **FR-005**: System MUST show an upload summary per file with rows loaded, rows ignored as
  repeats, and rows skipped. Rows loaded with a warning count as loaded. The summary states the
  totals and lists the first 100 skipped rows and warnings.
- **FR-005a**: An upload MUST be all-or-nothing per file: if processing fails partway, nothing
  from that file is kept.
- **FR-005b**: While an upload is processing or dashboard data is loading, the UI MUST show a
  plain "Processing…" or "Loading…" message.

**Cleaning and validation (F2)**

- **FR-006**: System MUST check that each file has its required columns (FR-001a) and name any
  missing columns in a plain-language message. An empty file or a file that is not a CSV MUST be
  rejected whole with a plain message. Extra columns MUST be ignored with one warning naming them.
- **FR-007**: System MUST load valid rows and skip invalid rows, listing each skipped row with its
  spreadsheet line number (header is line 1, first data row is line 2) and a plain-language
  reason. A calls row is invalid if it has a marketing channel or outcome outside the allowed
  list, an unreadable timestamp, a negative duration, or an end time before its start time.
- **FR-007a**: A booked call with no revenue, or a non-booked call with revenue, MUST be loaded
  and listed as a warning.
- **FR-007b**: When a campaigns or locations file repeats the same ID, the last row MUST win and a
  warning MUST be listed.
- **FR-008**: System MUST keep every version of a call (rows sharing a call ID with different
  update times).
- **FR-009**: System MUST treat a missing outcome as "Unknown / not yet classified".
- **FR-010**: System MUST treat a missing campaign as "No campaign".
- **FR-010a**: System MUST load a call whose campaign ID or location ID is not found in the
  loaded campaigns or locations, show it as "Unknown campaign" or "Unknown location", and list
  it as a warning in the upload summary. "Unknown campaign" (ID given but not found) MUST stay
  distinct from "No campaign" (ID empty).
- **FR-010b**: Campaign and location names shown on the dashboard MUST always reflect the
  currently loaded campaigns and locations, so uploading those files after the calls replaces
  "Unknown campaign" / "Unknown location" with real names without re-uploading the calls. After a
  campaigns or locations "Replace", calls whose ID is no longer present show "Unknown campaign" /
  "Unknown location".
- **FR-011**: No outcome (including not qualified, missed, voicemail and "Unknown / not yet
  classified") may ever be excluded from stored data or from any count.

**Dashboard (F3)**

- **FR-012**: Dashboard MUST show total calls.
- **FR-013**: Dashboard MUST show answer rate, defined as calls marked answered divided by total
  calls.
- **FR-012a**: Dashboard MUST show booking rate, defined as booked calls that were answered
  divided by answered calls, with the caption "N of M answered calls" and a confidence badge
  based on the answered calls. With no answered calls it shows the note "No answered calls yet"
  instead of 0%. It uses the same rule as the booking rate on the Agents, Paths and Ask pages.
- **FR-014**: Dashboard MUST show the count and share of each outcome, including "Unknown / not
  yet classified". Each share is divided by all calls (including missed, voicemail and unknown),
  so shares add up to 100%.
- **FR-015**: Dashboard MUST show total revenue and two clearly labeled averages: revenue per
  call (total revenue ÷ all calls) and average booking value (total revenue ÷ booked calls).
- **FR-016**: Dashboard MUST show calls over time, grouped by each call's local start date at
  its location (UTC when the location or its timezone is unknown), and label the chart "Calls per
  day (location time)". Days in the range with no calls MUST be shown as zero.
- **FR-017**: Dashboard MUST show average call duration, labeled "Average call length (includes
  ring time)".
- **FR-017a**: Dashboard MUST show the count and share of calls per campaign, including "No
  campaign" and "Unknown campaign" groups.
- **FR-018**: All dashboard numbers MUST count the latest version of each call (the version with
  the most recent update time). The page has no switch for this (owner decision 2026-12-30; the
  "Count calls by" switch of 2026-12-29 was removed). Analytics keeps an "all versions" mode for
  its API, used by tests only.
- **FR-019a**: The app MUST open on the Dashboard; the marketer reaches Upload data from its tab.
- **FR-019**: Marketer MUST be able to open a call by typing its call ID and see all its versions
  in update-time order, with changed fields highlighted. A field counts as changed when its stored
  value differs from the previous version; it is shown with its display name. The page is
  labelled "Find a call" in the navigation and as its title (renamed from "Call history").
- **FR-020**: All labels and messages MUST use plain language suitable for a non-technical
  marketer. UI text MUST NOT show raw codes or field names (e.g., `not_qualified`,
  `paid_search`); only display names (FR-020a). IDs appear only where the marketer typed them
  (call ID) or in unknown campaign/location warnings. Exceptions (owner decisions 2026-12-29):
  a skipped-row reason names the field by its plain label followed by its CSV column, e.g.
  "Duration (column duration_seconds)", so the marketer can find the cell to fix; a warning
  about a repeated campaign or location ID quotes that ID; and Call history's Agent field shows
  the agent ID when no agents file is loaded or the agent has no name (otherwise the name).
- **FR-020a**: Display names: booked → "Booked", qualified_lead → "Qualified lead",
  not_qualified → "Not qualified", missed → "Missed", voicemail → "Voicemail"; paid_search →
  "Paid search", social → "Social", display → "Display", organic → "Organic", direct →
  "Direct", referral → "Referral".
- **FR-020b**: Display formats: money as US dollars with 2 decimals ($1,234.56); percentages with
  1 decimal (80.0%); durations as minutes and seconds (5m 14s).
- **FR-020c**: When a backend part is not running or does not answer in time, the UI MUST show
  "The dashboard can't reach the data right now. Please try again in a minute." with a "Try
  again" button.
- **FR-021**: All features in this spec MUST work without any AI model.
- **FR-022**: Every rate, share and average on the dashboard MUST show its denominator in a plain
  caption under the value (e.g., "Answer rate 80% — 4,000 of 5,000 calls"; "Average booking
  value $210 — across 1,222 booked calls"). When the denominator is zero, the value MUST be shown
  as empty with a plain note (e.g., "No booked calls yet"), not as zero.

### Glossary

- **No campaign**: the call's campaign ID is empty.
- **Unknown campaign**: the call has a campaign ID that is not in the loaded campaigns.
- **Unknown location**: the call has a location ID that is not in the loaded locations.
- **Unknown / not yet classified**: the call's outcome is empty.

### Key Entities *(include if feature involves data)*

- **Call version**: One row of calls data. Identified by call ID plus update time. Holds start
  and end time, duration, caller hash, tracking number, campaign, marketing channel, location,
  answered flag, outcome, revenue and agent.
- **Call**: All versions sharing one call ID. Its latest version is the one with the most recent
  update time.
- **Campaign**: Campaign ID, name, channel, daily budget. Linked to calls by campaign ID.
- **Location**: Location ID, name, time zone. Linked to calls by location ID.
- **Upload**: One file upload. Records file type, chosen mode (merge or replace), time, rows
  loaded and rows skipped with reasons.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Uploading the sample data (5,411 call rows, 12 campaigns, 8 locations) loads every
  valid row, and the summary counts match the files.
- **SC-002**: Every dashboard number matches an independent manual calculation over the same data
  for both the "latest version" and "all versions" choices. The reference numbers come from
  separate test code that shares nothing with the dashboard's calculation code.
- **SC-003**: With "latest version" selected, total calls for the sample data equals 5,000; with
  "all versions" selected it equals 5,411.
- **SC-004**: Every skipped row in an upload is reported with a reason; zero rows are dropped
  silently.
- **SC-005**: A marketer can go from opening the product to seeing the dashboard for the sample
  data in under 5 minutes without help. Measured by a timed walkthrough: start with the product
  open, no data loaded and the sample files on disk; stop when the dashboard shows numbers; one
  first-time person, no help.
- **SC-006**: All dashboard views in this spec work with AI turned off.
- **SC-007**: Uploading the same calls file twice with "Merge" leaves all dashboard numbers
  unchanged.

## Assumptions

- Users and data come from the brief and kickoff: one marketing team, mock data only, no
  authentication or multi-tenancy (out of scope per brief).
- Required columns and allowed values are those in the brief's calls.csv schema and the
  campaigns/locations column lists. Checked on 2026-12-28: every row of the sample data uses
  only allowed values, has valid timestamps and durations, and references known campaigns and
  locations.
- The dashboard depends on the data-storing part of the system being available; when it is not,
  FR-020c applies. Timeouts: 10 seconds for reads, 60 seconds for uploads.
- Accessibility beyond readable text labels on charts is out of scope (polished UI is out of
  scope per the brief).
- A page listing past uploads is out of scope for this spec; upload records are still stored.
- Spend view and non-lead analysis (F4-F5), agent analysis and scoring (F6-F9) and AI features
  (F10-F12) are separate later specs.
