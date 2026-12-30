# Feature Specification: Custom Questions, AI Spend Report and AI Insights

**Feature Branch**: `004-ai-questions-insights`

**Created**: 2026-12-29

**Status**: Draft

**Input**: User description: "spec 4 for F10-F12". Spec 4 of 4 from the Conversational Messaging
Async Assessment build prompt and kickoff: F10 marketer-defined custom questions over the
uploaded data; F11 AI spend log (model, purpose, cost) with the total reported; F12 optional AI
features in the product. Owner decisions (2026-12-29):

- **F10**: an AI model turns the marketer's question into a structured question chosen from an
  allowed list (a metric, filters, a grouping and a version mode). The app computes the
  numbers itself and shows how it read the question. Questions outside the list get a plain
  "can't answer that yet". The stronger model tier (Sonnet) is used, by owner choice.
- **F11**: a new AI spend page shows the total against the $250 cap, a breakdown by purpose and
  model, and recent AI calls. An export writes the spend breakdown as a document for the
  decision summary.
- **F12**: custom questions count as an in-product AI feature. Two more are added: plain-English
  insights on the Dashboard and Spend pages, and a one-click AI summary of a call in Call
  history.
- Core views keep working without a key. Every AI call is logged and stops at the $250 cap.
- **Limits**: the new AI features have no separate spend limit; only the $250 cap applies.

## Clarifications

### Session 2026-12-29

- Q: Which model should write the AI takeaways and the call summaries? → A: Sonnet 5.6 for all
  three features (questions, takeaways, summaries), one configured model.
- Q: How must a takeaway's cited figure match the page? → A: It must equal the page's displayed
  value at the page's rounding (percentages to 1 decimal or whole number, money to the cent or
  whole dollar, counts exactly).
- Q: Should custom questions cover spec 3 data? → A: Add Good / OK / Poor / no-conversation
  shares as metrics; paths and steps stay on the Paths page.
- Q: How is the AI spend export run and where does it go? → A: Both a one-line command that
  writes `docs/ai-spend.md` and a "Download report" button on the AI spend page giving the same
  document.
- Q: Must numbers written in a takeaway's sentence also match the page? → A: Yes. Every
  number in the statement must be one of its cited figures' shown forms (analysis I3).
- Q: When takeaways fail the check, can the marketer retry on unchanged data? → A: Yes. Only
  checked takeaways are saved; a failed result is not saved, so the next press retries
  (analysis A1).
- Q: Does a question use the Ask page's version mode? → A: Yes. The page's version mode is
  sent with the question and is the default reading unless the question says otherwise
  (analysis U1).
- Q: Does the AI spend breakdown list unused purposes? → A: Yes. All five purposes are always
  listed, with zeros where unused (analysis I2).

### Session 2026-12-29 (convergence)

Owner decisions recorded after `/speckit-converge` compared the code with this spec:

- Q: AI takeaways were added to the Agents, Paths and Scoring pages; keep them? → A: Keep and
  record them (US3, FR-314). On Paths the takeaways follow the page's agent filter.
- Q: Takeaways open from an "AI takeaways" header button into a side panel that writes them as
  soon as it opens, with no inner "Get AI takeaways" button; keep that? → A: Keep and record it.
- Q: With no key, should the takeaways header button stay (showing "off" inside the panel) or be
  replaced? → A: Replaced by the "off" text, as US3/AC4 and FR-324 say.
- Q: At the $250 cap, how do saved takeaways and summaries stay visible? → A: They load
  automatically (saved ones cost nothing); with nothing saved, only the cap message shows.
- Q: Where should the Ask page's ready-made questions (one-click buttons and the "Browse
  questions" list) live? → A: Served by Analytics with the query options, so the UI only renders
  them (FR-306a).
- The saved-summary key includes a fingerprint of the conversation (FR-320); the nav puts
  "Upload data" on the right after "AI spend"; the AI end-to-end harness and synthetic dataset
  are recorded in the plan; page figures for takeaways use a 30-second timeout. All recorded as
  built.

### Session 2026-12-30

- Q: Which model does each AI feature use? → A: Per purpose (constitution v1.1.0 V). Call
  summaries, question readings and the transcript rewrite (bulk, simple work) default to Haiku
  5.5; the judge and takeaways stay on Sonnet 5.6 (owner decision). `AI_MODEL` puts every
  purpose on one model; `AI_MODEL_<PURPOSE>` sets one. Saved answers are kept. FR-327 added.
- Q: How is AI answer quality checked? → A: A golden eval set (services/ai/evals/golden.json:
  13 questions (one with three questions in a message), 5 summaries, 6 judge labels, 2 takeaway pages) run by `scripts/run_evals.py
  --yes-spend`, which calls `POST /ai/evals`; every call is logged as purpose "eval". Every logged
  call records its prompt version, time and stop reason, and the spend report shows unusable
  answers and average time per purpose. FR-321 extended, FR-328 added.

- Q: Keep the "Count calls by" switch (Latest / All versions)? → A: No. Remove it from every page;
  every page counts the latest version of each call, with no line explaining it. Find a call still
  lists every version of a call. The services keep their version mode option (default latest); the
  app never asks for all versions. On Ask, a question the AI reads as "every version" is worked
  out again for the latest version (Analytics only, no AI cost) with the note "Counted the latest
  version of each call." FR-302 and FR-305 now
  say so.
- Q: What happens when one message holds several questions? → A: Answer every question, up to 3
  (owner decision). One AI call reads them all and returns one reading per question, in the order
  asked; each is checked and answered on its own, and the panel shows each question as a heading
  with its answer or what the AI said instead. A 4th question and later get the note "Your
  message has N questions. I answered the first 3; ask the others separately." The dropdowns
  follow the first question. Saved readings record the prompt version; readings saved under an
  older prompt are read again once. FR-302a added, FR-309 extended.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Ask my own question about the calls (Priority: P1)

A marketer has a question the fixed pages don't answer, for example "Which channel had the
highest booking rate last month?" or "How many calls from Social Ads were not qualified, by
location?". They type it in plain words on an "Ask a question" page. The app shows how it read
the question (for example: *Booking rate · grouped by channel · Sep 1–30, 2026 · latest version
of each call*), then a table and simple chart of the answer. Every rate shows its denominator
and a confidence badge, as on the other pages. The marketer can adjust how the question was
read (change the grouping, a filter or the dates) and see the new answer without asking the AI
again.

**Why this priority**: This was asked for in the kickoff to cover use cases nobody foresaw. It
is the most visible AI feature. The numbers stay trustworthy because the app computes them, not
the model.

**Independent Test**: With the sample data loaded and a key set, ask 10 prepared questions.
Each answer's numbers must match the same figures on the existing pages or the reference check.
Ask one question outside the allowed list; it gets "can't answer that yet" with examples of
what can be asked.

**Acceptance Scenarios**:

1. **Given** sample data and a key, **When** the marketer asks "Which channel had the highest
   booking rate?", **Then** the app shows its reading (Booking rate, grouped by channel, all
   dates, latest version of each call) and one row per channel, sorted highest first. Each
   rate shows "N of M answered calls" and a confidence badge. The rates match the same
   figures computed elsewhere in the app.
2. **Given** an answer is shown, **When** the marketer changes the grouping from channel to
   location in the reading panel, **Then** the answer is recomputed for locations with no new
   AI call, and the AI spend does not change.
3. **Given** a question the allowed list can't express (for example "Why do callers hang up?"),
   **When** it is asked, **Then** the app says it can't answer that yet, in plain words, lists 3
   example questions it can answer, and shows no numbers.
4. **Given** no key is set, **When** the marketer opens "Ask a question", **Then** the free-text
   box says AI is off, and the marketer can still build a question with the reading panel's
   dropdowns and get an answer.
5. **Given** a question names something that isn't in the data (for example a campaign that
   doesn't exist), **When** it is asked, **Then** the app says which name it couldn't find and
   lists the closest known names. It does not guess silently.

---

### User Story 2 - See what the AI has cost (Priority: P2)

The marketer, or the person submitting the project, opens an "AI spend" page. It shows:
- Total AI spend so far against the $250 cap, counting spend made outside the app.
- How much is left.
- A breakdown by purpose (judge, rewrite, questions, insights, call summaries) and by model,
  each with calls, tokens and cost.
- The most recent AI calls.

An export writes the same breakdown as a document that can go straight into the decision
summary.

**Why this priority**: The brief asks for AI spend to be tracked and the total reported, and how
the budget was spent is evaluated. It needs no AI itself and makes every other AI feature
accountable.

**Independent Test**: With the existing cost log (132 rewrite calls and 100 judge calls), open
the page. The total, the per-purpose and per-model figures, and the remaining budget must match
the cost log to the cent. Run the export; the document must show the same figures.

**Acceptance Scenarios**:

1. **Given** the current cost log, **When** the AI spend page opens, **Then** it shows total
   spend (app-logged plus the configured outside spend), the $250 cap, the amount left, and a
   table by purpose and by model with calls, input tokens, output tokens and cost.
2. **Given** outside spend is configured, **When** the page opens, **Then** that amount is
   shown as its own line ("Spend outside the app") and counted in the total.
3. **Given** the cost log, **When** the export command runs or "Download report" is pressed,
   **Then** it gives a document with the
   date, the total, the cap, the amount left, and the purpose and model breakdowns. The figures
   match the page.
4. **Given** the AI service is not running, **When** the page opens, **Then** it shows a plain
   message that AI spend can't be loaded right now, with "Try again". The other pages are
   unaffected.
5. **Given** no AI call has ever been made, **When** the page opens, **Then** it shows $0.00
   spent and the full $250 left, with no error.

---

### User Story 3 - Get plain-English takeaways (Priority: P3)

On the Dashboard, Spend, Agents, Paths and Scoring pages, the marketer presses the "AI
takeaways" button in the page header. A panel opens on the right and the app straight away sends
the numbers already shown on that page (never raw call rows) to the AI. It returns 3 to 5 short
next-step takeaways, for example *"Social Ads: 41% of calls were not qualified (above the 32%
average). Consider tighter targeting."* Each takeaway lists the figures it is based on, and each
of those figures matches a number on the page.

**Why this priority**: This turns numbers into the "what do I do next" a non-technical marketer
wants. It is useful but optional, because the pages already show every number.

**Independent Test**: Open the panel on each of the five pages with the sample data. Each
takeaway cites figures that appear on the page. Closing and reopening the panel, or opening it
again on unchanged data, shows the saved takeaways at no cost.

**Acceptance Scenarios**:

1. **Given** the Dashboard with data and a key, **When** the marketer presses "AI takeaways" in
   the page header, **Then** a panel opens on the right, shows a loading placeholder, and then
   3 to 5 takeaways, each with its next step and the figures it used. The panel is clearly
   labelled as AI-written. There is no second button inside the panel.
2. **Given** a takeaway cites a figure that does not match any number sent from the page,
   **When** the answer comes back, **Then** that takeaway is dropped. If fewer than 3 remain,
   the app says the AI answer could not be checked and shows none.
3. **Given** takeaways were made for the current data and version mode (and, on Paths, agent
   filter), **When** the panel is opened again, **Then** the saved takeaways are shown with no
   new AI call. New data, a different version mode or a different agent filter makes fresh ones;
   if that change happens while the panel is open, it writes them straight away.
4. **Given** no key, **When** any of the five pages opens, **Then** the header button is
   replaced by "AI takeaways are off. Add a Claude key to turn them on." Everything else works.

---

### User Story 4 - Summarise one call (Priority: P4)

In Call history, for a call that has a conversation, the marketer presses "Summarise this
call". The AI reads the transcript, steps and outcome and returns:
- a one-to-two sentence summary;
- what went well;
- what could have gone better.

**Why this priority**: This helps a manager coach an agent or check a call quickly. It covers
one call at a time, so it matters least for the marketing-spend goal.

**Independent Test**: Summarise 3 sample calls (booked, qualified lead, not qualified). Each
summary mentions the outcome correctly and doesn't contradict the steps. A second press shows
the saved summary at no cost.

**Acceptance Scenarios**:

1. **Given** a call with a conversation and a key, **When** "Summarise this call" is pressed,
   **Then** a summary, "What went well" and "What could be better" appear, labelled AI-written,
   within 15 seconds.
2. **Given** the call has no conversation, **When** Call history opens it, **Then** there is no
   button, only the note "No conversation data for this call."
3. **Given** a summary exists for the call's latest version, **When** the button is pressed
   again, **Then** the saved summary shows with no new AI call. A newer version of the call
   makes a fresh one.
4. **Given** no key, **When** Call history opens a call, **Then** the button is replaced by
   "AI summaries are off. Add a Claude key to turn them on."

### Edge Cases

- **Ambiguous question**: for example "best campaign". The app picks a reading (booking rate),
  shows it, and says "I read 'best' as booking rate", so the marketer can change it.
- **Question with no matching calls**: for example a date range outside the data. The app shows
  "No calls match this question" and names the data's date range.
- **Very long or empty question**: an empty question can't be submitted. A question over 500
  characters is refused with a plain message.
- **Question trying to change data or reach other systems**: the allowed list has no actions,
  only read-only questions, so it gets "can't answer that yet".
- **AI answer in the wrong shape, cut off or refused**: the marketer sees "The AI couldn't read
  that question. Try rephrasing it." The call is still logged with its cost.
- **$250 cap reached**: every AI button says AI spend has reached the cap and nothing else
  will be sent. Questions can still be answered through the dropdowns. Saved takeaways and
  summaries stay visible: opening the takeaways panel, or opening a call in Call history, loads
  the saved ones automatically (they cost nothing) under the cap message; with nothing saved,
  only the cap message shows.
- **AI service down or Claude unreachable**: a plain "can't reach" message with "Try again".
  The rest of the page works.
- **Version mode**: questions, takeaways and figures respect the page's version mode (latest by
  default). A question that names a mode ("every version") overrides it. The reading panel
  shows which mode is used.
- **Non-leads**: questions about rates keep "Not qualified" calls in denominators, as everywhere
  else.
- **Personal data**: no call transcript leaves the app except in a call summary request.
  Caller number hashes are never sent to the AI.

## Requirements *(mandatory)*

### Functional Requirements

**Custom questions (F10)**

- **FR-301**: The app MUST provide an "Ask a question" page where the marketer types a question
  in plain words, up to 500 characters.
- **FR-302**: The AI MUST turn the question into a structured question chosen only from an
  allowed list:
  - **Metrics**: calls, answered calls, answer rate, booking rate, lead rate, non-lead share,
    revenue, revenue per call, average booking value, average call length, spend, cost per
    call, cost per lead, cost per booking, return on spend, and the Good, OK, Poor and
    no-conversation shares of answered calls (spec 3 scoring rules). Conversation paths and
    steps are not in the list; they stay on the Paths page.
  - **Groupings**: none, campaign, channel, location, agent, agent type, outcome, day, week.
  - **Filters**: date range, campaign, channel, location, agent type, outcome, answered.
  - **Version mode**: latest or all in the structured question; the app always answers for the
    latest version of each call and notes when the question asked for every version (2026-12-30).
  - **Sort and limit**: highest first, lowest first, top N.
- **FR-302a**: A message with several questions (each asking for its own figure) MUST get one
  answer per question, up to 3, in the order asked, from one AI call. Each answer shows the
  question it answers. Questions past the 3rd are not answered, and a note says how many there
  were. One question that compares groups ("human vs AI agents") is one question. The dropdowns
  change the answer to the first question only, and the panel says so.
- **FR-303**: The app MUST compute every number in an answer itself, using the same definitions
  as the Dashboard, Spend and Agents pages, so an answer matches the same figure shown
  elsewhere. The model never produces the numbers.
- **FR-304**: Every answer MUST show the app's reading of the question in plain words. It MUST
  also show a table, and a bar chart when there is a grouping. Each rate MUST show its
  denominator and a confidence badge, using the shared confidence rule from spec 3.
- **FR-305**: The marketer MUST be able to change the reading with dropdowns (metric, grouping,
  filters, dates) and get a new answer without a new AI call. The dropdowns MUST
  also work with no key.
- **FR-306**: A question the allowed list can't express MUST get a plain "I can't answer that
  yet" with 3 example questions it can answer, and no numbers.
- **FR-306a**: The Ask page MUST offer ready-made questions: up to 6 one-click "Try:" buttons
  (the 3 examples first, then extras) and a "Browse questions" list of 42 questions in 7 topics.
  Picking either puts the question in the box and asks it straight away (an AI question, logged
  and capped like a typed one). Both lists come from Analytics with the query options; the UI
  only renders them. They are disabled with no key, at the cap, or while a question is being
  answered. Each question uses only the allowed list and names no campaign, agent or location.
- **FR-307**: A name in the question that isn't in the loaded data MUST be reported, with the
  closest known names offered. It MUST NOT be silently dropped or guessed.
- **FR-308**: When the AI reads a vague word (such as "best" or "worst"), the reading MUST say
  how it read it.
- **FR-309**: The same question text with the same version mode and loaded data MUST reuse the
  saved reading at no cost. A saved reading is reused only under the prompt version that made it
  (FR-302a); a message with several questions saves all its readings together.

**AI spend report (F11)**

- **FR-310**: The app MUST provide an "AI spend" page. It MUST show:
  - total AI spend: app-logged spend plus the configured spend made outside the app, shown as
    its own line;
  - the $250 cap and the amount left;
  - a breakdown by purpose and by model, each with calls, input tokens, output tokens and cost;
  - the 20 most recent AI calls.
- **FR-311**: The purposes MUST include judge, rewrite, question, insights and call summary.
  All five MUST always be listed in the breakdown, with zeros where unused.
- **FR-312**: A one-line command MUST write the same breakdown, dated, to `docs/ai-spend.md` for
  the decision summary. The AI spend page MUST offer a "Download report" button that gives the
  same document. Figures in both MUST match the page to the cent.
- **FR-313**: The AI spend page MUST work with no key, showing whatever has been logged.

**AI takeaways (F12)**

- **FR-314**: The Dashboard, Spend, Agents, Paths and Scoring pages MUST offer AI takeaways
  through an "AI takeaways" button in the page header that opens a side panel on the right and
  writes the takeaways as soon as it opens. The request names only the page, its version mode
  and (Paths only) its agent filter; the AI service fetches that page's computed figures
  itself, never raw call rows. The panel keeps its takeaways while closed.
- **FR-315**: The AI MUST return 3 to 5 takeaways. Each has a short statement, a suggested next
  step, and the figures it is based on.
- **FR-316**: The app MUST check every cited figure against the figures it sent. A cited figure
  matches when it equals that figure's displayed value at the page's rounding: a percentage at
  1 decimal place or as a whole number (41.2% or 41%), money to the cent or the whole dollar
  ($1,234.56 or $1,235), and counts exactly. Every number written in a takeaway's statement
  MUST also equal one of its cited figures' shown values. A takeaway with any figure or number
  that doesn't match is dropped. If fewer than 3 remain, no takeaways are shown and the app
  says the answer could not be checked.
- **FR-317**: Checked takeaways MUST be saved per page, version mode and data state. A repeat
  request on unchanged data MUST return the saved takeaways with no AI call. A result that
  failed the check MUST NOT be saved, so pressing the button again retries.

**Call summaries (F12)**

- **FR-318**: Call history MUST offer "Summarise this call" for calls with a conversation. It
  returns a one-to-two sentence summary, "What went well" and "What could be better".
- **FR-319**: The summary request MUST send only the transcript, the steps, the objection flag,
  the outcome, the duration and the agent type. It MUST NOT send the caller number hash or the
  tracking number.
- **FR-320**: Summaries MUST be saved per call version and reused at no cost. A new version of
  the call makes a fresh one. The saved key also includes a fingerprint of the call's
  conversation (transcript, steps, objection), so a re-uploaded conversation for the same
  version makes a fresh summary.

**AI governance (all AI features)**

- **FR-321**: Every AI call (question, insights, call summary) MUST be logged with model,
  purpose, input and output tokens, cost and time, in the same log as the judge and rewrite. Each
  row MUST also record the prompt version, the call's duration and its stop reason; the spend
  report MUST show, per purpose, unusable answers, average seconds and the prompt versions seen.
- **FR-322**: Every AI call MUST be refused before it is sent if it would take total spend
  (app-logged plus outside spend plus open reservations) past $250. The marketer MUST see a
  plain message.
- **FR-323**: Questions, insights and call summaries MUST NOT have a separate spend limit (owner
  decision). They are bounded only by the $250 project cap in FR-322. Repeat requests are kept
  cheap by the saved readings, takeaways and summaries (FR-309, FR-317, FR-320).
- **FR-324**: With no key, every AI button MUST be replaced by a plain "off" message. All core
  views and the question dropdowns MUST keep working.
- **FR-325**: All AI-written text MUST be labelled as AI-written.
- **FR-326**: The Claude key MUST never appear in logs, responses, exports or the repository.
- **FR-327**: Each AI purpose MUST have its own model setting. Defaults: call summaries, question
  readings and transcript rewrites on Haiku 5.5; judge and takeaways on Sonnet 5.6. `AI_MODEL`
  sets every purpose; `AI_MODEL_<PURPOSE>` sets one and wins. Requests to a model without
  server-side refusal fallback MUST NOT send the fallback settings. `GET /ai/status` lists the
  model per purpose.
- **FR-328**: A golden eval set MUST cover questions, call summaries, the judge and takeaways,
  graded by plain code (expected metric and grouping, or a refusal; summary with both lists;
  labelled band; takeaways passing the figure check). `POST /ai/evals` runs it on up to three
  models from the price table and needs a key; each call is guarded by the $250 cap and logged
  as purpose "eval". `scripts/run_evals.py` refuses to run without `--yes-spend` and writes
  docs/evals.md.

### Key Entities

- **Structured question**: the allowed-list form of a question. It has a metric, an optional
  grouping, filters, a date range, a version mode, a sort and a limit, plus plain-text notes on
  how vague words were read. It is either valid or "unsupported" with a reason.
- **Question answer**: the reading in plain words, plus rows (label, value, numerator,
  denominator, confidence) and the date range of the data used.
- **Saved reading**: question text plus data state mapped to a structured question. It is
  reused to avoid repeat AI calls.
- **Takeaway**: statement, next step and cited figures (name and value), for a page, version
  mode and data state.
- **Call summary**: summary, what went well and what could be better, for one call version.
- **AI cost log entry** (from spec 3): time, model, purpose, tokens in and out, cost, and
  optional call ID. It gains purposes question, insights and call summary.
- **AI spend report**: totals by purpose and model, outside spend, cap and amount left, as of a
  date.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-301**: For a prepared set of 20 sample questions within the allowed list, at least 18
  are read correctly on the first try. Every number in every answer matches the independent
  reference or the existing pages exactly.
- **SC-302**: An answer (reading plus numbers) appears within 10 seconds of asking. Changing the
  reading with dropdowns updates the answer within 2 seconds.
- **SC-303**: The AI spend page and the export match the cost log to the cent and load within 2
  seconds.
- **SC-304**: Every takeaway shown cites at least one figure, and 100% of cited figures match a
  number on its page.
- **SC-305**: A call summary appears within 15 seconds. In a review of 10 sample summaries, none
  contradicts the call's outcome or steps.
- **SC-306**: Repeating a question, takeaway or summary on unchanged data costs $0.00.
- **SC-307**: Building and demonstrating all spec 4 AI features costs under $10 of AI spend,
  logged in the cost log.
- **SC-308**: With no key, every page except the AI parts works exactly as before, and the
  question dropdowns give correct answers.
- **SC-309**: A marketer with no technical background can ask a question and read its answer
  unaided within 2 minutes (needs a person).

## Assumptions

- **Model**: the configured model (Sonnet 5.6) is used for questions, takeaways and call
  summaries. This is an owner decision for all three, so only one model is configured. The constitution's written justification for the costlier tier is this owner
  decision.
- **Allowed list**: the list covers the metrics already defined in specs 1 to 3. Adding a
  metric later means adding it to the list, not changing how answers are computed.
- **Dates**: date filters use the call's start date in UTC, as elsewhere in the app. "Last
  month" means the last full calendar month in the data, not the current date.
- **Spend figures**: spend-based metrics in questions use spec 2's estimate (daily budget × days
  in the selected period).
- **Export**: the command writes `docs/ai-spend.md` (markdown) and the page button downloads the
  same markdown. Writing the decision summary itself is out of scope.
- **Outside spend**: spend made outside the app stays one configured amount. It is not broken
  down by model or purpose.
- **Data state**: the data state used for saved readings and takeaways changes whenever a file
  is uploaded.
- **Out of scope**: multi-turn chat, saving or sharing questions, scheduled reports, questions
  across transcripts (only the structured fields), questions about conversation paths or steps,
  and editing data through questions.
- **Dependencies**: this spec depends on spec 3's AI service, cost log and $250 guard, and on
  the existing metric definitions in specs 1 to 3.
