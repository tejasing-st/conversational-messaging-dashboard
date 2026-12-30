# Feature Specification: Agent Analysis and Scoring

**Feature Branch**: `003-agent-analysis-scoring`

**Created**: 2026-12-29

**Status**: Draft

**Input**: User description: "spec 3 for F6-F9". Spec 3 of 4 from the Conversational Messaging
Async Assessment build prompt and kickoff: F6 human-agent conversation paths that improve
results; F7 human vs AI agent comparison; F8 call scoring (rule-based, AI judge, or a mix,
using the `outcome` field); F9 an accuracy / confidence indicator on metrics.

## Clarifications

### Session 2026-12-29

Owner decisions taken before the spec was written. The supplied calls file has no transcripts,
no conversation steps and nothing that marks an agent as human or AI, so the mock data is
extended (the brief allows this).

- Q: How is F6 handled when the data has no conversation steps? → A: Extend the mock data with a
  new per-call conversations file.
- Q: What does the conversations file hold? → A: One row per call: an ordered list of
  conversation steps plus a short transcript.
- Q: How is the sample conversation data made? → A: A repeatable script builds steps and
  transcripts for every answered call; then an AI model rewrites about 100 transcripts once, at
  build time, so they read more realistically. The rewritten text is saved into the sample data.
- Q: Which model and limit for that rewrite? → A: The stronger model tier (Sonnet), using the
  Claude key supplied through the project's environment settings; no rewrite-specific budget.
  The project-wide hard cap still applies.
- Q: Which steps exist, and which are key? → A: Eight steps: greeting, identify need, qualify,
  quote price, handle objection, confirm details, offer booking, wrap-up. Key steps: identify
  need, qualify, handle objection, offer booking.
- Q: How does the Paths view decide a path improves results? → A: Rank step sequences by booking
  rate among answered calls; only paths with at least 30 calls get their own row; smaller paths
  are grouped as "Other paths"; compare each with the overall rate.
- Q: How are agents typed human or AI? → A: A new agents file (agent_id, name, type human/ai)
  as a new upload type. Agents not in the file show as "Type unknown".
- Q: Which agents are AI in the shipped sample? → A: agt_25, agt_26, agt_27 and agt_28; all
  others human. The calls file is not changed.
- Q: Which scoring method? → A: Rule-based bands for every call, plus an optional AI judge that
  scores a sample so the two can be compared on agreement and cost.
- Q: What are the rule-based bands? → A: Good / OK / Poor. Good = booked or qualified lead and
  all 4 key steps happened (refined in the clarify answers: handle objection counts only when an
  objection was raised). OK = answered and at least 2 key steps happened, or a qualified
  lead. Poor = everything else.
- Q: Which model and limits for the AI judge? → A: The stronger model tier (Sonnet), 100 sampled
  calls, run on demand, stopping at $15 of judge spend; results cached.
- Q: What is the confidence indicator based on? → A: Sample size and data gaps (share of calls
  with a missing outcome).
- Q: Confidence thresholds? → A: High: at least 100 calls and under 10% missing. Medium: 30–99
  calls, or 10–25% missing. Low: under 30 calls, or over 25% missing.
- Q: Where do confidence indicators appear? → A: On every rate on every page: Dashboard, Spend,
  and the three new pages.
- Q: Where do the new views live? → A: Three new pages: Agents, Paths and Scoring.

Clarify answers:

- Q: Many callers never object, so how does "handle objection" count toward Good? → A: Only
  when the caller raised an objection. Each conversation row says whether an objection was
  raised; handle_objection is a required key step only for those calls.
- Q: What band does an answered call with no conversation row get? → A: None. It goes in its
  own "No conversation data" group next to Good / OK / Poor, kept in counts but not banded.
- Q: Which 100 calls does the AI judge score? → A: A sample balanced by rule band (about a
  third each of Good, OK and Poor), with at least 20 AI-agent calls, the same pick for the same
  data.
- Q: Which calls count as "missing outcome" for confidence? → A: Only calls with an empty
  outcome (not yet classified); missed and voicemail are real outcomes.
- Q: Is the $15 judge limit per run or in total, and is spend shown? → A: $15 across all judge
  runs ever, shown on the Scoring page as "AI judge spend: $X of $15".

Analyze follow-up answers:

- Q: Does the AI judge follow the latest / all versions toggle? → A: No. It always judges the
  latest version of each call, and the AI section says so.
- Q: What spend does the $250 guard count? → A: AI spend logged by the app plus a configured
  offset for AI used outside the app.
- Q: Does the AI judge agreement rate get a confidence badge? → A: Yes, worked out with the
  same rule as every other rate.

### Session 2026-12-29 (convergence)

- Q: How should the Agents page count an answered call with no agent ID? → A: In the "Type
  unknown" group and as a "No agent recorded" row in the agent table, so rows add up to all
  answered calls and match the Scoring page.
- Q: Should the Scoring page always show the "Type unknown" summary? → A: Only when any exist,
  as on the Agents page (FR-216 now says so).
- Q: If Claude rejects one judge request (for example rate limited or overloaded), should only
  that call be marked "AI could not score"? → A: No; keep the current design: an API error
  stops the run with "can't reach" and "Try again", scored calls stay saved, and a retry
  resumes. The edge case now says so.

### Session 2026-12-30

- Q: Which tab names should the marketer see? → A: Rename only the unclear ones: Spend → "Campaign
  spend", Paths → "Call steps", Scoring → "Call quality", Call history → "Find a call". Dashboard,
  Ask a question, Agents, AI spend and Upload data keep their names. Each page title matches its
  tab. FR-231 now
  gives the labels.
- Q: Keep the "Count calls by" switch (Latest / All versions)? → A: No. Remove it from every page;
  every page counts the latest version of each call, with no line explaining it. Find a call still
  lists every version of a call. The services keep their version mode option (default latest); the
  app never asks for all versions. FR-230 now says
  so.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Compare human and AI agents (Priority: P1)

A marketing lead uploads the agents file next to the call data and opens the **Agents** page.
They see human agents and AI agents side by side (calls answered, booking rate, non-lead share,
score bands) and a table of every agent with the same figures, so they can tell whether AI
agents convert callers as well as people do.

**Why this priority**: The kickoff names the human vs AI comparison as a goal, and it needs only
one small new file. It delivers value without conversation data or AI.

**Independent Test**: Upload the sample locations, campaigns, calls and agents files; open
Agents; check the human and AI totals and each agent row against an independent count.

**Acceptance Scenarios**:

1. **Given** the sample data and agents file are loaded, **When** the user opens Agents,
   **Then** they see one "Human agents" and one "AI agents" summary with calls answered, booking
   rate, non-lead share and each rate's calls and denominator.
2. **Given** the agents file does not list some agent seen in calls, **When** the user opens
   Agents, **Then** that agent appears with type "Type unknown" and a "Type unknown" group is
   shown next to Human and AI.
3. **Given** no agents file has been uploaded, **When** the user opens Agents, **Then** every
   agent is "Type unknown", the agent table still shows, and a note says "Upload an agents file
   to compare human and AI agents."

---

### User Story 2 - See which conversation paths lead to bookings (Priority: P2)

The marketing lead uploads the conversations file and opens the **Paths** page. They see the
common step sequences agents follow, each with its booking rate and how it compares with the
overall booking rate, and which steps were skipped, so they can coach agents toward the paths
that work.

**Why this priority**: The kickoff's first secondary goal; needs the new conversations file.

**Independent Test**: Upload sample data including conversations; open Paths; check each listed
path's call count and booking rate against an independent count, and that every answered call is
counted in exactly one row.

**Acceptance Scenarios**:

1. **Given** sample data with conversations, **When** the user opens Paths, **Then** each step
   sequence with at least 30 answered calls has its own row with calls, bookings, booking rate,
   and the difference from the overall booking rate, sorted by booking rate high to low.
2. **Given** some sequences have fewer than 30 calls, **When** the user opens Paths, **Then**
   they are combined into one "Other paths" row shown last.
3. **Given** some answered calls have no conversation row, **When** the user opens Paths,
   **Then** they appear in a "No conversation data" row, so row calls add up to all answered
   calls.
4. **Given** the user filters to Human or AI agents, **When** the filter changes, **Then** the
   paths and the overall rate are recalculated for that group only.

---

### User Story 3 - Score calls and compare rules with an AI judge (Priority: P3)

The marketing lead opens the **Scoring** page. Every answered call has a Good / OK / Poor band
from fixed rules, shown in total and by agent type. They can press a button to have an AI judge
score a sample of 100 calls from the transcript and call details, and see how often the judge
agrees with the rules and what it cost. Without an AI key the page still shows the rule bands.

**Why this priority**: Builds on the conversation data (US2). The AI comparison is optional.

**Independent Test**: With sample data loaded, check band counts against the rules; with an AI
key, run the judge, check that 100 calls were scored, agreement rate and cost are shown, and a
second run costs nothing.

**Acceptance Scenarios**:

1. **Given** sample data with conversations, **When** the user opens Scoring, **Then** they see
   counts and shares of Good, OK, Poor and No conversation data among answered calls, overall
   and for Human, AI and Type unknown agents, plus a "Not answered" count kept separate.
2. **Given** an AI key is configured and the judge has not run, **When** the user presses
   "Score a sample with AI", **Then** 100 sampled calls are scored Good / OK / Poor with a short
   reason each, and the page shows the agreement rate with the rule bands, a table of
   disagreements, and the AI cost of the run.
3. **Given** the judge already scored the sample, **When** the user reopens Scoring or presses
   the button again, **Then** cached results are shown and no new AI cost is added.
4. **Given** no AI key is configured, **When** the user opens Scoring, **Then** the rule bands
   show and the AI section says "AI scoring is off. Add a Claude key to turn it on."
5. **Given** the judge has spent $15 in total across all runs, **When** the user presses the
   button, **Then** no AI call is made and the page says the AI scoring limit has been reached.
6. **Given** the judge has run before, **When** the user opens Scoring, **Then** the page shows
   "AI judge spend: $X of $15".

---

### User Story 4 - Know how far to trust each number (Priority: P4)

On every page, each rate carries a **High**, **Medium** or **Low** confidence badge with a plain
reason (for example "Low: based on 22 calls"), so the marketing lead knows which numbers are
solid and which rest on too few calls or too many gaps.

**Why this priority**: Cuts across all pages; adds trust after the views exist.

**Independent Test**: For chosen rates on Dashboard, Spend, Agents, Paths and Scoring, compute
calls behind the figure and missing-outcome share by hand and check the badge and reason.

**Acceptance Scenarios**:

1. **Given** a rate based on 150 calls with 4% missing outcome, **When** shown, **Then** it has
   a High badge.
2. **Given** a rate based on 60 calls, **When** shown, **Then** it has a Medium badge with
   reason "based on 60 calls".
3. **Given** a rate based on 200 calls with 30% missing outcome, **When** shown, **Then** it has
   a Low badge with reason "30% of calls have no outcome yet".
4. **Given** the Dashboard and Spend pages from specs 1 and 2, **When** opened, **Then** their
   rates also carry badges, and no figure they showed before has changed.

---

### Edge Cases

- A conversations row names a call_id not in the calls data: the row is loaded, listed as a
  warning in the upload summary, and ignored in views until the call exists.
- A conversations row is for a call that was not answered: loaded with a warning; the call stays
  "Not answered" and is not scored.
- A conversations row has an unknown step name, an empty step list, or a repeated call_id in one
  file: unknown step or empty list → row skipped with its line number and reason; repeated
  call_id → last row wins with a warning (same rule as spec 1).
- An answered call has no conversation row: path "No conversation data" and score group "No
  conversation data" (not banded, still counted in every total).
- A conversations row has an objection_raised value other than true or false: row skipped with
  its line number and reason.
- An agents row has a type other than human or ai: row skipped with its line number and reason.
- An agents row names an agent never seen in calls: loaded; shown in the agent table with 0
  calls.
- An agent's calls are all missing an outcome: rates shown with a Low badge and reason; the
  agent is not dropped.
- The AI judge returns an answer that is not Good, OK or Poor (refused, cut off, or not in the
  required shape): that call is marked "AI could not score" with the reason, counted
  separately, and excluded from the agreement rate's denominator (which is stated). An error
  from Claude's API itself (not reachable, wrong key, rate limited, overloaded) stops the run
  with the "can't reach" message and "Try again"; calls already scored stay saved and a retry
  resumes from them (owner decision 2026-12-29, matching research R7 and contracts/ai.md).
- The AI service is unreachable or the key is wrong: the AI section shows a plain error and
  "Try again"; the rest of the page works.
- Fewer than 100 answered calls with a conversation exist: the judge scores all of them and
  says how many.
- A rate with zero calls behind it shows "—" and no badge.
- The latest / all versions toggle changes which calls are counted; conversation and agents rows
  are matched by call_id and agent_id in either mode.

## Requirements *(mandatory)*

### Functional Requirements

**New data files**

- **FR-201**: Users MUST be able to upload a conversations file with columns call_id, steps
  (the ordered step names separated by "|"), objection_raised (true or false) and transcript, using the same upload page, Merge /
  Replace choice, and upload summary as the existing files.
- **FR-202**: Allowed step names MUST be exactly: greeting, identify_need, qualify,
  quote_price, handle_objection, confirm_details, offer_booking, wrap_up. The key steps MUST be
  identify_need, qualify and offer_booking for every call, plus handle_objection for calls whose
  objection_raised is true (the call's "required key steps": 3 or 4).
- **FR-203**: Users MUST be able to upload an agents file with columns agent_id, name and type
  (human or ai), with the same upload behaviour.
- **FR-204**: Uploading a conversations or agents file MUST NOT change any figure on the
  Dashboard or Spend page.
- **FR-205**: The project MUST ship sample conversations and agents files: conversations for
  every answered sample call, built by a repeatable script that gives the same output every
  run and fits each call's outcome (for example, booked calls include offer_booking; calls with
  objection_raised true include handle_objection unless the script deliberately models a
  missed one); agents
  marking agt_25–agt_28 as ai and all other sample agents as human.
- **FR-206**: About 100 of the sample transcripts MUST be rewritten once by the AI model at
  build time and saved into the sample file, so the app never repeats this step. The rewrite
  MUST keep each call's steps and outcome unchanged, and its cost MUST be written to the AI
  cost log.

**Agents page (F7)**

- **FR-207**: The Agents page MUST show one summary each for Human agents, AI agents and (when
  any exist) Type unknown agents: calls answered, booking rate (booked ÷ answered calls), lead
  rate (booked + qualified lead ÷ answered calls), non-lead share (not qualified ÷ answered
  calls), and Good / OK / Poor shares.
- **FR-208**: The Agents page MUST show a table of every agent: name (or agent_id when no name),
  type, location, calls answered, and the same rates, sorted by calls answered high to low.
  Answered calls with no agent ID are one more row, "No agent recorded", of type "Type
  unknown", and count in the Type unknown group (FR-232; owner decision 2026-12-29).
- **FR-209**: Each rate MUST state its numerator and denominator (for example "62 of 183
  calls").

**Paths page (F6)**

- **FR-210**: A call's path MUST be its step sequence in order, shown in plain words (for
  example "Greeting → Identify need → Qualify → Offer booking").
- **FR-211**: The Paths page MUST list each path with at least 30 answered calls in its own row
  with calls, bookings, booking rate and its difference from the overall booking rate in
  percentage points, sorted by booking rate high to low.
- **FR-212**: Paths with fewer than 30 calls MUST be combined into one "Other paths" row, and
  answered calls with no conversation into one "No conversation data" row; both shown last, so
  that row calls add up to all answered calls.
- **FR-213**: The Paths page MUST show, for each of the eight steps, the booking rate of
  answered calls that include it and of those that skip it.
- **FR-214**: The Paths page MUST let the user filter to All agents, Human agents or AI agents.

**Scoring page (F8)**

- **FR-215**: Every answered call with a conversation MUST get one rule band: **Good** if its
  outcome is booked or qualified lead and all its required key steps happened; otherwise **OK**
  if at least two of its required key steps happened or its outcome is qualified lead;
  otherwise **Poor**. Answered calls with no conversation MUST be counted as "No conversation
  data" and not banded. Calls not answered MUST be counted as "Not answered" and not banded.
- **FR-216**: The Scoring page MUST show Good / OK / Poor / No conversation data counts and
  shares of answered calls, overall and for Human, AI and Type unknown agents (Type unknown
  only when any exist, as in FR-207), plus the Not answered count.
- **FR-217**: The Scoring page MUST explain the band rules in plain words on the page.
- **FR-218**: When an AI key is configured, the Scoring page MUST offer "Score a sample with
  AI". It MUST pick 100 answered calls that have a conversation, balanced by rule band (about
  a third each of Good, OK and Poor, filling from the other bands when one runs short) and
  including at least 20 AI-agent calls when that many exist, the same calls each time for the
  same data, always using the latest version of each call whatever the page's version
  toggle says (the AI section states this), and ask the AI judge to band each one Good / OK / Poor from its transcript,
  steps and call details, with a one-sentence reason.
- **FR-219**: After a judge run the page MUST show: calls scored, agreement rate (calls where
  judge band = rule band ÷ calls the judge scored), a table of disagreements (call, rule band,
  judge band, reason), and the run's AI cost.
- **FR-220**: Judge results MUST be kept and reused for the same call and version, so repeating
  a run or reopening the page adds no AI cost.
- **FR-221**: AI judge spend MUST stop at $15 in total across all runs; when reached, no further
  judge call is made and the page says so. The Scoring page MUST show "AI judge spend: $X of
  $15".
- **FR-222**: Every AI call (judge and rewrite) MUST be logged with model, purpose, tokens and
  cost, and MUST be blocked if it would take AI spend logged by the app, plus a configured
  offset for AI used outside the app, past the $250 cap.
- **FR-223**: With no AI key, or when the AI service fails, every page MUST still work; the AI
  section MUST show a plain message instead.
- **FR-224**: The AI key MUST be read from environment settings and never shown, logged or
  stored in project files.

**Confidence (F9)**

- **FR-225**: Every rate shown on the Dashboard, Spend, Agents, Paths and Scoring pages,
  including the AI judge agreement rate, MUST carry a confidence level: **High** when at least 100 calls are behind it and under 10% of
  those calls have no outcome (an empty outcome; missed and voicemail are outcomes); **Low** when under 30 calls or over 25% with no outcome;
  **Medium** otherwise.
- **FR-226**: Each confidence badge MUST show a plain reason naming what lowered it (for
  example "Low: based on 22 calls" or "Medium: 14% of calls have no outcome yet"); High shows
  "High: based on N calls".
- **FR-227**: A rate with zero calls behind it MUST show "—" and no badge.
- **FR-228**: Adding confidence badges MUST NOT change any existing figure on the Dashboard or
  Spend page.
- **FR-229**: Each page MUST explain the confidence levels in one short line.

**Shared**

- **FR-230**: The Agents, Paths and Scoring pages MUST count the latest version of each call, as
  the Dashboard does (spec 1 FR-018, updated 2026-12-30), with no version switch.
- **FR-231**: The three pages MUST be added to the navigation after Campaign spend, labelled
  "Agents", "Call steps" (the Paths page) and "Call quality" (the Scoring page), each with a
  matching page title (renamed from "Paths" and "Scoring" on 2026-12-30), and show plain
  loading, error ("Try again") and empty states like existing pages.
- **FR-232**: Non-leads MUST stay in every view and count; no call is dropped from any
  denominator.

### Key Entities

- **Conversation**: one per call_id; ordered steps (from the allowed eight), whether the caller
  raised an objection, short transcript.
- **Agent**: agent_id, display name, type (human, ai); unknown when not in the agents file.
- **Path**: a distinct step sequence; calls, bookings, booking rate, difference from overall.
- **Rule band**: Good / OK / Poor per answered call with a conversation, from outcome and
  required key steps; "No conversation data" otherwise.
- **Judge result**: per call and version: judge band, reason, model, cost, time.
- **AI cost log entry**: time, model, purpose (rewrite or judge), tokens in and out, cost.
- **Confidence**: level (High / Medium / Low) and reason, attached to a shown rate; from calls
  behind it and share with no outcome.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-201**: On the sample data, every count and rate on the Agents, Paths and Scoring pages
  matches an independent recount exactly (rates to 0.1 percentage point).
- **SC-202**: On every page, row calls add up to the stated total, with no answered call
  missing or counted twice.
- **SC-203**: Every rate on every page shows a confidence badge whose level matches the stated
  thresholds, checked on at least 20 rates across all five pages.
- **SC-204**: With no AI key, all five pages load and show every non-AI figure.
- **SC-205**: A first judge run on 100 calls finishes within 3 minutes and costs under $15; a
  repeat run adds $0.00 and finishes within 2 seconds.
- **SC-206**: Each new page shows its numbers within 2 seconds of opening on the sample data.
- **SC-207**: A marketer can answer "Do AI agents book more than human agents?", "Which path
  books best?" and "How many calls scored Good?" within 1 minute each, unaided.
- **SC-208**: Dashboard and Spend figures are identical before and after this feature (badges
  added only).

## Assumptions

- Mock data may be extended (brief: "extend it as you would like"); the original three sample
  files are not changed.
- The AI model uses the stronger tier by owner decision, for more realistic transcripts and a
  better judge; this is the written justification the constitution asks for when a costlier
  model is used.
- For rates whose denominator is spend (return on spend), confidence uses the number of calls
  behind that row.
- Each agent works at one location (true in the sample); if an agent appears at several, the
  location column lists them.
- Custom questions (F10), the AI spend summary report (F11) and other AI features (F12) are spec
  4. Spec 3 writes the AI cost log those later features will report on.
