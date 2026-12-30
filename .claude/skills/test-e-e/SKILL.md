---
name: test-e-e
description: End-to-end validation of the running dashboard in a real browser (Claude in Chrome), using the browser-testable scenarios from the spec quickstarts. Use when the user types /test-e-e <suite> (for example /test-e-e test-upload, /test-e-e analyze dashboard, /test-e-e spend, /test-e-e all) or asks to validate the app end to end in a browser.
argument-hint: "<suite | all | list> [paid]"
---

# /test-e-e

Clicks through the real app in Chrome, using the browser-testable scenarios from
`specs/00*/quickstart.md`, and checks what the page shows against the expected figures.

## Arguments

`$ARGUMENTS` is a suite name (or an alias), `all` or `list`, plus an optional `paid`.

- `list`: print the suite table below and stop.
- `all`: run every validated suite in table order, with the destructive ones last.
- Leading words `test-`, `analyze` and `validate` are ignored, so `test-upload`,
  `analyze dashboard` and `validate spend` work.
- `paid`: also run the steps marked **$**. Without it, skip them and say so in the report.
  Paid steps make real Claude calls, and the cost appears on the AI spend page.
- An unknown suite: print the table and stop.

## Before any suite

1. **App running.** Run `curl -s localhost:8000/api/health`. If it fails or a service isn't
   `ok`, start the app with `./run.sh` in the background and wait for health. Never start a
   second copy.
2. **Sample data.** Run `python3 .claude/skills/test-api/live_check.py ingestion`. If it fails,
   run the `upload` suite first, or say the data isn't the sample.
3. **Browser.** Load the Chrome tools in one ToolSearch call:
   `select:mcp__claude-in-chrome__tabs_context_mcp,mcp__claude-in-chrome__tabs_create_mcp,mcp__claude-in-chrome__navigate,mcp__claude-in-chrome__computer,mcp__claude-in-chrome__find,mcp__claude-in-chrome__get_page_text,mcp__claude-in-chrome__file_upload,mcp__claude-in-chrome__browser_batch,mcp__claude-in-chrome__read_page,mcp__claude-in-chrome__form_input`.
   Then call `tabs_context_mcp` (createIfEmpty) and open http://localhost:5173 in the group's
   tab.
4. **Navigation.** The app has no URL routes and opens on the Dashboard. Switch pages with the nav buttons: Upload data,
   Dashboard, Ask a question, Campaign spend, Agents, Call steps, Call quality, Find a call, AI spend. Use `find`
   to get a button's ref, then click it. Tab names changed on 2026-12-30 (Spend → Campaign spend, Paths → Call
   steps, Scoring → Call quality, Call history → Find a call); page titles match the tabs.
5. **Reading the page.** Check figures with `get_page_text`, which is cheaper and exact. Take a
   screenshot only to look at a chart or layout, or when text can't be found. The tool blocks
   some `javascript_tool` results that return long page text ("BLOCKED: Cookie/query string
   data"); return a short value (one cell, a count, a regex match) instead.
6. **Saved AI results (free check, run it before any AI step).** Saved takeaways and saved
   question readings belong to one data upload. Read the current upload id and what is saved
   for it, read-only:
   ```
   U=$(curl -s localhost:8001/data-state | python3 -c "import json,sys; print(json.load(sys.stdin)['upload_id'])")
   sqlite3 -readonly services/ai/data/ai.db "select page, version_mode from takeaways where data_state=$U; select count(*) from saved_readings where data_state=$U;"
   ```
   A page and mode that isn't listed costs money the moment its takeaways panel opens. Call
   summaries and AI judge results are saved per call version, so new uploads of the same calls
   keep them.

## Rules

- A check passes only when the page shows the expected text or figure. Quote what the page
  showed for every FAIL.
- Never type a real key or any secret into the page.
- **Destructive suites** (marked D) change the loaded data or stop a service. They always end
  with the restore steps, even after a failure:
  1. Restart any stopped service. Stop only the processes the suite stopped, and start them
     with the same env as `run.sh`.
  2. Upload all five sample files with Replace (see the `upload` suite).
  3. Run `python3 .claude/skills/test-api/live_check.py` and confirm it passes.
- Paid steps (**$**) run only with `paid`.
- **Two controls start an AI request the moment they are used**, with no second button:
  opening the **AI takeaways** panel in a page header, and picking a quick question or a
  question from **Browse questions** on Ask. Without `paid`, use them only when step 6 above
  shows the result is saved; otherwise report the step as SKIP.
- **Any upload starts a new data upload**, even a Merge that loads nothing new. After it, no
  takeaways or readings are saved, so every takeaways panel and ready-made question is paid
  again (about $0.02–$0.06 a panel, $0.008 a question). Run upload suites last, and say in the
  report that saved AI results were reset.
- Note the cost-log row count before and after a run
  (`curl -s localhost:8003/ai/cost-log | python3 -c "import json,sys; print(len(json.load(sys.stdin)))"`).
  If it grew without a paid step, look at `/ai/spend` "recent" and the app log: a browser
  `OPTIONS /api/ai/questions` line means someone else used the app at the same time.

## Report

Give one line per scenario: suite, scenario (spec and number), PASS, FAIL or SKIP, and the
observed figure. End with the totals, any paid cost (from the AI spend page before and after)
and whether the restore ran.

## Adding to this skill

After a suite passes in the browser for the first time, move it from "Not yet validated" to
"Validated suites". Write its exact steps (the buttons to click, the files to upload) and the
exact expected text and figures that were seen. Add a new suite the same way.

## Suites

| Suite | Aliases | Spec scenarios | Status |
|---|---|---|---|
| upload | test-upload | 1: 2, 5 | Validated |
| dashboard | analyze dashboard | 1: 3, 4 · 3: 11, 12 | Validated |
| call-history | history | 1: 6 · 4: 19 $, 20, 21 | Validated |
| spend | analyze spend | 2: 1–10 | Validated |
| agents | analyze agents | 3: 1, 12 | Validated |
| paths | analyze paths | 3: 3, 4, 5 | Validated |
| scoring | analyze scoring | 3: 6, 8 $, 9 | Validated |
| ask | ask-question | 4: 1–5, 8, 12 · 6, 9, 10, 11 $ | Validated |
| ai-spend | spend-report | 4: 13, 14 | Validated |
| takeaways | insights | 4: 16, 17, 18 + Agents, Call steps, Call quality | Validated (saved path; fresh = $) |
| ai-scale | ai-e2e | 4: all AI features at volume | Validated $ (D) |
| upload-errors | bad-files | 1: 7, 8, 9 · 2: 12 · 3: 10 | Validated (D) |
| service-down | outage | 2: 11 · 3: 13 · 4: 15 | Validated (D) |
| ai-off | no-key, cap | 3: 7 · 4: 22, 23 | Cap validated (D); no-key not yet validated |

### Validated suites

#### upload (aliases: test-upload). Spec 1 sc 2 and 5; spec 3 setup. Validated 2026-12-29

This suite also restores the data for every destructive suite. It starts a new data upload,
so saved takeaways and readings are reset (see Rules).

1. Click **Upload data**. The page has five sections in this order: Calls, Campaigns,
   Locations, Conversations, Agents. Each has a file input ("Choose file"), two radios ("Merge:
   add to the data already loaded" and "Replace: remove this kind of data first, then load the
   file") and an **Upload** button. Get the refs with `find` ("file inputs, Replace radios and
   Upload buttons for each section").
2. For each file in this order: locations, campaigns, calls, agents, conversations.
   - Use `file_upload` on that section's file input with the absolute path of
     `sample-data/<file>.csv`. Never click the file input itself.
   - Click its **Replace** radio, then **Upload**.
   - Wait 2 s (4 s for calls and conversations).
3. Read the page with `get_page_text`. Each section shows "Rows loaded", "Ignored as repeats",
   "Rows skipped" and "Loaded with a warning". Expected:

   | Section | Rows loaded | Ignored as repeats | Rows skipped | Loaded with a warning |
   |---|---|---|---|---|
   | Calls | 5,411 | 0 | 0 | 0 |
   | Campaigns | 12 | 0 | 0 | 0 |
   | Locations | 8 | 0 | 0 | 0 |
   | Conversations | 3,945 | 0 | 0 | 0 |
   | Agents | 32 | 0 | 0 | 0 |

4. Spec 1 sc 5 (repeats): upload `calls.csv` again with **Merge**. Expect Calls to show "Rows
   loaded: 0" and "Ignored as repeats: 5,411". Then run
   `python3 .claude/skills/test-api/live_check.py analytics` to confirm the totals are
   unchanged (5,000 latest, 5,411 all).

#### dashboard (aliases: analyze dashboard). Spec 1 sc 3 and 4; spec 3 sc 11 and 12. Validated 2026-12-29

1. Click **Dashboard** and wait 2 s. The header has no "Count calls by" switch (removed
   2026-12-30): every page counts the latest version of each call. Read the page with
   `get_page_text`.
2. Expected:
   - Total calls 5,000.
   - Answer rate 78.9% with the caption "3,945 of 5,000 calls".
   - Booking rate 30.5% with the caption "1,204 of 3,945 answered calls" and "High: based on
     3945 calls". It is the tile right after Answer rate (spec 1 FR-012a, added 2026-12-30).
   - Total revenue $432,894.00.
   - Revenue per call $86.58, "across 5,000 calls".
   - Average booking value $359.55, "across 1,204 booked calls".
   - Average call length (includes ring time) 3m 27s.
   - Layout (screenshot): the pages use the full window width. "Calls by outcome" and "Calls
     by campaign" sit side by side (one column below 900 px wide), and "Calls per day (location time)"
     spans the full width below them. Every campaign name shows on the campaign chart.
   - Calls by outcome, "Shares of all 5,000 calls": Booked 1,204 (24.1%), Qualified lead
     1,080 (21.6%), Not qualified 1,620 (32.4%), Missed 686 (13.7%), Voicemail 369 (7.4%),
     Unknown / not yet classified 41 (0.8%).
   - Calls by campaign: 13 rows. The first is "Search - Core Services 861 17.2%" and the last is
     "No campaign 144 2.9%".
   - "Calls per day (location time)" chart, with a "Show daily numbers" toggle.
   - Spec 3 sc 11 and 12: every rate and share has a confidence badge, "High: based on N calls"
     (for example "High: based on 5000 calls" and "High: based on 1204 calls"). The confidence
     rule line starts with "Confidence: High = at least 100 calls and under 10% with no outcome
     yet".
   - An **AI takeaways** button in the header. Don't press it here: it starts a request at
     once and belongs to the `takeaways` suite.
3. Spec 1 sc 4 (all versions: 5,411 calls, answer rate 80.0%, booking rate 28.2%, revenue per
   call $81.06) can no longer be reached from the UI. `/test-api` checks those figures on the
   Analytics API instead.

#### call-history (aliases: history). Spec 1 sc 6; spec 4 sc 19 $, 20, 21. Validated 2026-12-29

The page has a "Call ID" textbox (placeholder "e.g. c_000113") and a **Show history** button.
To change the ID, triple-click the box, type the new ID, then click **Show history** and wait
2 s.

1. Spec 1 sc 6, call `c_000113`. Expected:
   - "2 versions of call c_000113".
   - "Version 1 of 2: updated Sep 8, 2026 21:47:04 UTC" with "First version" and Outcome
     "Unknown / not yet classified".
   - "Version 2 of 2: updated Sep 10, 2026 21:12:26 UTC" with "Changed: Outcome", and the
     Outcome row reading "Qualified lead Changed".
   - Campaign "No campaign", Location "Lakeview Office", Agent "Rowan Price" (the agent's name;
     the raw ID `agt_12` shows only when no agents file is loaded).
   - "AI summary" with a **Summarise this call** button (the call has a conversation).
2. Spec 4 sc 20, call `c_000001` (booked; its summary is already saved, so this is free):
   1. Note the cost-log row count:
      `curl -s localhost:8003/ai/cost-log | python3 -c "import json,sys; print(len(json.load(sys.stdin)))"`.
   2. Click **Summarise this call** and wait 3 s. Expected:
      - Outcome Booked, Revenue $199.00, Campaign "Referral - Partner Network", Agent "Harper
        Lane".
      - A summary paragraph labelled "AI-written", with "What went well" and "What could be
        better" lists of up to 3 items each.
      - The footer "Saved summary for this version (no new AI cost)."
   3. The cost-log row count is unchanged.
3. Spec 4 sc 21, call `c_000006` (missed). Expected: Answered No, Outcome Missed, Agent "—",
   the text "No conversation data for this call.", and no **Summarise this call** button.
4. **$** Spec 4 sc 19 (only with `paid`): pick a call with a conversation and no saved summary.
   Find one with
   `curl -s localhost:8001/conversations | python3 -c "import json,sys; print([c['call_id'] for c in json.load(sys.stdin)][1:6])"`,
   and check its history shows the button. Click **Summarise this call**. Expected: the
   summary appears within 15 s, labelled "AI-written", with both lists, the stated outcome
   matches the Outcome row, and there's no "Saved summary" footer. Cost is about $0.006. Press
   it again: now the "Saved summary … (no new AI cost)" footer shows.

#### spend (aliases: analyze spend). Spec 2 sc 1–10. Validated 2026-12-29

1. Click **Campaign spend**, wait 2 s and read the page with `get_page_text`. The tables are
   tab-separated. Each money or rate cell is followed by its badge and a caption line (for
   example "$24,000.00 across 861 calls").
2. Expected in latest mode (validated again 2026-12-30, unchanged):
   - sc 1: the period reads "Sep 1, 2026 – Oct 30, 2026, 60 days".
   - sc 2: the "Search - Brand Terms" row carries the "Above average non-leads" tag and shows
     $9,000.00, 634 calls and non-lead share 33.6% ("213 of 634 calls").
   - sc 3: "Direct - Listed Number" and "Website - Organic" show $0.00, with every cost cell
     "—" and "No budget". They are the last rows, with "No campaign" between them.
   - sc 4: "No campaign" shows spend "—" with "No campaign", 144 calls, and 28.5% ("41 of 144
     calls").
   - sc 5: the Total row shows $85,800.00, 3,701 calls, "$3.41 per $1", "All calls 32.4% —
     1,620 of 5,000 calls" and the caption "Totals include paid campaigns only."
   - sc 6: Total spend on non-leads is $29,938.22.
   - sc 7: the chart "Spend on non-leads by campaign" (legend "Other spend" and "Spend on
     non-leads") lists 10 campaigns in table order: Search - Core Services, Search - Emergency
     Service, Search - Local Listings, Search - Brand Terms, Social - Seasonal Promo, Display -
     Regional Awareness, Social - Retargeting, Display - Retargeting, Referral - Partner
     Network, Referral - Review Sites.
   - sc 8: "Spend by channel" calls add up to 5,000 (Paid search 2,344, Social 613, Display
     324, Referral 454, Direct 532, Organic 733). Paid search shows $58,800.00. Direct and
     Organic show "No paid campaigns".
   - sc 9: "Spend by location" has the caption "Location spend is estimated by splitting each
     campaign's budget by its share of calls at each location." The 8 location spends add up to
     $85,800.00 within $0.01 (the sample gives $85,800.01). The first row is Northside Office,
     $14,123.12.
3. sc 10 (all versions: 4,004 paid calls, "All calls 30.6% — 1,656 of 5,411 calls", spend on
   non-leads $28,303.57) can no longer be reached from the UI; `/test-api` covers the API.

#### agents (aliases: analyze agents). Spec 3 sc 1 and 12. Validated 2026-12-29

1. Click **Agents**, wait 2 s and read the page with `get_page_text` (max_chars 6000 is
   enough for the summaries). Expected:
   - No "Count calls by" switch, and the line starts "Every rate is out of answered calls."
   - **Human agents**: "28 agents · 3,287 answered calls". Booking rate 30.5% ("1,003 of 3,287
     answered calls"), Lead rate 57.3% (1,883), Non-lead share 41.7% (1,370), Good 36.0%
     (1,182), OK 45.5% (1,497), Poor 18.5% (608), No conversation data 0.0%. Every figure is
     "High: based on 3287 calls".
   - **AI agents**: "4 agents · 658 answered calls". Booking rate 30.5% (201 of 658), Lead rate
     60.9% (401), Non-lead share 38.0% (250), Good 36.9% (243), OK 43.8% (288), Poor 19.3%
     (127), No conversation data 0.0%.
2. Count the "Every agent" table with `javascript_tool`. For the rows
   (`main table tbody tr`), read the badge level in column 4, and collect the column-0 names
   of rows where column 1 is "AI". Expected:
   - 32 rows: 22 High and 10 Medium.
   - The AI rows are AI Assistant 1, 2, 3 and 4 (agt_25 to agt_28).
   - A badge reads "Medium: based on 99 calls". In the table the detail is the badge's
     tooltip, so look in the `title` attributes, not the page text:
     `[...document.querySelectorAll('main [title]')].some(e => e.title === 'Medium: based on 99 calls')`.
   - There is no "No agent recorded" row: every answered sample call has an agent. That row
     (in the "Type unknown" group) appears only for answered calls with no agent ID.
   - The first row is "AI Assistant 1 · AI · Bayside Office · 183".

#### paths (aliases: analyze paths). Spec 3 sc 3, 4 and 5. Validated 2026-12-29

The page has an "Agents" radio group (All agents, Human agents, AI agents) and no "Count calls
by" switch.

1. sc 3: click **Call steps**, wait 2 s and read the page with `get_page_text` (max_chars 9000).
   Expected:
   - "Overall booking rate: 30.5% (1,204 of 3,945 answered calls)".
   - The note "Paths with fewer than 30 answered calls are combined into Other paths."
   - The "Conversation paths" table lists 17 paths, then "Other paths" (184 calls, 167
     bookings, 90.8%, +60.2 pts) as the last row. There's no "No conversation data" row,
     because every answered sample call has one.
   - The top row is "Greeting → Identify need → Qualify → Quote price → Confirm details → Offer
     booking → Wrap-up", with 430 calls, 100.0% and "+69.5 pts".
   - Zero-booking paths show "−30.5 pts". The path rows add up to 3,945.
2. sc 5: the "Booking rate with and without each step" table has 8 steps. With / without:
   - Identify need 28.4% / 87.7% (Medium, "121 of 138").
   - Qualify 38.6% / 10.5%.
   - Quote price 46.9% / 20.0%.
   - Handle objection 31.5% / 30.1%.
   - Confirm details 100.0% / 0.0%.
   - Offer booking 69.2% / 0.0%.
   - Greeting and Wrap-up are 30.5% with "without" shown as "—" and "No answered calls yet".
3. sc 4: click **Human agents**, wait 2 s, then use `javascript_tool` to read the overall line
   and the first table's body rows (count them, and add up column 1). Expected: "Overall
   booking rate: 30.5% (1,003 of 3,287 answered calls)", 17 rows (16 paths plus Other paths)
   adding up to 3,287.
4. Click **AI agents**. Expected: "30.5% (201 of 658 answered calls)", 10 rows (9 paths plus
   Other paths) adding up to 658.
5. Click **All agents** again.

#### scoring (aliases: analyze scoring). Spec 3 sc 6, 8 $ and 9. Validated 2026-12-29 (sc 9 fixed and re-run the same day)

1. sc 6: click **Call quality**, wait 2 s and read the page with `get_page_text` (max_chars 8000).
   Expected:
   - "How calls are scored": the rules text starts with "Key steps are Identify need, Qualify
     and Offer booking".
   - "Score bands" table:

     | Agents | Answered calls | Good | OK | Poor | No conversation data |
     |---|---|---|---|---|---|
     | All agents | 3,945 | 36.1% (1,425) | 45.2% (1,785) | 18.6% (735) | 0.0% |
     | Human agents | 3,287 | 36.0% (1,182) | 45.5% (1,497) | 18.5% (608) | 0.0% |
     | AI agents | 658 | 36.9% (243) | 43.8% (288) | 19.3% (127) | 0.0% |

   - "Not answered: 1,055 calls".
   - The "AI judge" section, after a judge run exists, shows:
     - "AI judge spend: $N of $15". This is a running total of every judge run, not one run
       ($0.79 on 2026-12-30), so check the format, not the figure;
     - "Calls in the sample: 100 · scored by AI: 100 · AI could not score: 0";
     - "Agreement with the rules: 65.0%" with "65 of 100 calls the judge scored";
     - a Disagreements table with 35 rows (the second `main table`).
2. sc 9 (free while the 100 calls are saved):
   1. Note the cost-log row count.
   2. Click **Score a sample with AI** and wait 3 s.
   3. Expected: the same figures as above, the cost-log count unchanged, and the line "Scored
      0 calls this run (100 already scored, 0 could not be scored). Run cost: $0.00".
   - Fixed 2026-12-29: `reload()` now keeps the current view, so the line stays after the
     refresh. If it disappears again, report sc 9 as FAIL ("run-result line missing").
3. **$** sc 8 (only with `paid`, and only after the saved judge results are gone, for example
   after new data): click **Score a sample with AI**. Expect 100 calls scored within
   3 minutes, the agreement rate with "N of M calls", the disagreements table, and the judge
   spend going up. It costs about $0.33.

#### ask (aliases: ask-question). Spec 4 sc 1–5, 8, 12; 6, 9, 10, 11 $. Validated 2026-12-29 (sc 5: known wording issue)

Controls: the "Your question" textbox (maxLength 500, with a "N / 500" counter), the **Ask**
button, the "Sample questions" group of quick-question buttons after "Try:", the **Browse
questions** select, and the "What's being answered" panel. The panel holds selects for Metric,
Group by, Sort, Campaign, Channel, Location, Agent type, Outcome and Answered, plus date inputs
From and To. Get the refs with `read_page` (filter interactive).

Answers open in a side panel on the right (`complementary` "Answer panel", heading "Answer",
close button "Close answer"), the same panel as AI takeaways; the controls above stay on the
page. Read answers, AI messages, "Reading your question…" and errors inside that panel. It
opens on **Ask**, a picked question or a dropdown change, updates while open, closes on Escape,
and the **Answer** button in the header (shown once something was asked) reopens it. A dropdown
change is free and keeps focus on the dropdown.

0. Ready-made questions (free to look at; picking one asks at once, so it is paid unless the
   reading is saved). The lists come from Analytics (`/api/query/options`), not the frontend.
   Expected:
   - 6 quick questions: "Which channel had the highest booking rate?", "How many calls from
     each location were not qualified last month?", "What was the cost per lead for each
     campaign?", "Which campaign has the highest return on spend?", "Which agent has the
     highest booking rate?", "How did the booking rate change week by week?".
   - **Browse questions** starts with "Pick a question to ask…" and has 7 option groups with
     42 questions in all: Calls and answering (8), Bookings and leads (7), Revenue (5), Spend
     and return (6), Agents (6), Call quality (6), Trends (4).

Several questions in one message (FR-302a, paid once, then saved): ask
"Which channel had the highest booking rate?", "How many calls from each location were not
qualified last month?" and "What was the cost per lead for each campaign?" on three lines.
Expected: the panel says "The dropdowns change the answer to the first question only." and shows
three level-4 headings with the questions as typed, each with its own answer: Direct 41.2%
first; calls by location with outcome Not qualified for September 2026 (Northside Office 131
first) and the note about "last month"; cost per lead by campaign (Display - Regional Awareness
$90.91 first). Checked by API on 2026-12-30 ($0.00086 on Haiku).

**Set one dropdown at a time with `form_input`, and wait 2 s after each.** Two changes sent
back to back lose the second one. Read the answer with `find` ("Answer section region"), then
`read_page` on that ref (filter all, depth 4), or with `get_page_text`. The answer has a
reading line, an "Answer" table, the confidence rule line and a bar chart when grouped.

1. sc 1: Metric = Booking rate (`booking_rate`), then Group by = Channel (`channel`).
   Expected:
   - Reading: "Booking rate · grouped by channel · all dates · latest version of each call ·
     out of answered calls".
   - 6 rows, highest first: Direct 41.2% (171 of 415), Referral 40.1% (145 of 362), Organic
     36.1% (201 of 557), Paid search 30.0% (556 of 1,852), Social 18.1% (90 of 497), Display
     15.6% (41 of 262).
   - Each row has "High: based on N calls", and there's a bar chart.
2. sc 2: Group by = Agent type. Expected: AI 30.5% (201 of 658), Human 30.5% (1,003 of
   3,287), and "No agent" with "No answered calls yet". These equal the Agents page.
3. sc 3: Metric = Cost per lead, then Group by = Campaign. Expected: the reading ends "out of
   leads", 13 rows. The first is Display - Regional Awareness $90.91 ("$6,000.00 ÷ 66 leads").
   Search - Brand Terms is $32.26. Direct - Listed Number and Website - Organic show "—" with
   "No budget", and No campaign shows "—" with "No campaign". Every value equals the Campaign
   spend page.
4. sc 4: Metric = Spend, then Group by = Agent. Expected: the note "Spend isn't tracked by
   agent" is listed, and with `javascript_tool` the answer table has 33 body rows (32 agents
   plus "No agent"), each "— Spend isn't tracked by agent".
5. sc 5: Metric = Calls, Group by = No grouping (`none`), From = 2025-01-01, To = 2025-01-31.
   Expected: "No calls match this question. The data covers Sep 1, 2026 – Oct 30, 2026."
   - The reading names the requested dates: "Calls · Jan 1, 2025 – Jan 31, 2025 · latest
     version of each call" (fixed 2026-12-29; "all dates" here is a FAIL).
6. sc 8: changing any dropdown answers again within 2 s without an AI call. This is checked
   by steps 2–5; the cost-log row count stays the same.
6a. Answered filter (convergence 2026-12-29): Metric = Calls, Group by = No grouping, then
   Answered = Not answered. Expected: one row "All calls 1,055" and the reading ends "· unanswered
   calls only". Answered = Answered gives 3,945 and "· answered calls only". Set it back to Any.
7. sc 12: click the question box and type 501 characters. Use `javascript_tool` to read
   `main textarea`. Expected: value length 500 and the counter "500 / 500". The textbox caps
   the input, so no request is sent. The server's 422 "Questions can be up to 500
   characters." is covered by `/test-api ai`. Clear the box afterwards (cmd+a, Delete).
8. **$** Paid (only with `paid`). Readings are saved per data upload, so after any new upload
   they cost money again, about $0.008 each. Type each question, click **Ask** and wait up to
   10 s:
   - sc 6: "Which channel had the highest booking rate?" The reading shows "Booking rate ·
     grouped by channel", labelled "AI-written", with Direct 41.2% first. The model may limit
     the answer to 1 row. Ask it again: the answer is saved and the cost-log count is
     unchanged (sc 7).
   - sc 9: "Why do callers hang up?" Expected: "I can't answer that yet…" with 3 example
     questions and no table.
   - sc 10: "What is the lead rate for the Social Retargetting Plus campaign?" Expected: names
     the unknown campaign and suggests "Social - Retargeting" and "Display - Retargeting".
   - sc 11: "best campaign". Expected: the note "I read 'best' as …" and an answer table.

#### ai-spend (aliases: spend-report). Spec 4 sc 13 and 14. Validated 2026-12-29

1. sc 13: click **AI spend**, wait 2 s and read the page with `get_page_text`. Expected:
   - "As of <date> UTC".
   - Logged by the app, "Spend outside the app" ($0.00 unless `AI_SPEND_OFFSET_USD` is set),
     Total, "Cap $250.00" and Left. Total = logged + outside, and Left = $250 − total.
   - A **Download report** button.
   - "By purpose" with the 5 fixed rows: AI judge, Transcript rewrite, Questions, AI takeaways,
     Call summaries, plus "Model evaluation" once the golden eval set has been run. "Recent AI calls" uses the same names. They come from the server's
     `purpose_label` field (`live_check.py ai` checks every cost-log row has one).
   - "By model" with `claude-sonnet-5-6` and, once Haiku has been used (call summaries,
     questions, evals), `claude-haiku-5-5`; the call counts add up to the cost-log row count.
   - `curl -s localhost:8003/ai/status` lists `models`: Haiku for `call_summary`, `question`
     and `rewrite`; Sonnet for `judge` and `insights`.
   - "Recent AI calls" with 20 rows, newest first.
   - Run `python3 .claude/skills/test-api/live_check.py ai`: the logged total equals the
     cost-log sum to the cent.
2. sc 14: don't click **Download report** unless the user has agreed to a file download in
   this session. Instead, compare the same endpoint with the export script, writing to the
   scratchpad, not `docs/`:
   - `python3 scripts/export_ai_spend.py --out <scratchpad>/e2e-ai-spend.md`
   - `curl -s localhost:8000/api/ai/spend/report.md -D <scratchpad>/hdr.txt -o <scratchpad>/e2e-page.md`
   - Expected: the header `content-disposition: attachment; filename="ai-spend.md"`; the two
     files are identical apart from the "As of" line (`diff` with that line removed); the
     report's Total equals the page Total; `grep -c sk-ant` gives 0.

#### takeaways (aliases: insights). Spec 4 sc 16, 17 and 18 ($ when not saved). Validated 2026-12-29 (saved path)

Takeaways are saved per page, version mode and data upload. Note the cost-log row count
before you start. If takeaways for the current upload aren't saved yet, pressing the button
is paid: without `paid`, run only the checks that don't press it, and report the rest as SKIP.

The panel opens on the right from the **AI takeaways** button in the page header. It is closed when a page loads. **Opening it starts the request at once**
(there is no "Get AI takeaways" button): saved takeaways appear in about 1 s, fresh ones show
"Writing takeaways…" with grey placeholders for up to 10 s. Run "Saved AI results" (Before any
suite, step 6) first, and open a panel without `paid` only when its page and mode are saved.

1. sc 16: on **Dashboard** (latest mode), click **AI takeaways** in the header and check the
   button has `aria-expanded="true"` and `document.body` has class `side-panel-open`. Wait 3 s
   (10 s if not saved). Read the panel with `javascript_tool`:
   - `aside[aria-label="AI takeaways panel"]`, and its items under
     `ul[aria-label="AI takeaways"] > li`.
   - Expected: the line "Written by AI from this page's figures; every figure was checked
     against the page." with the "AI-written" label; 3 to 5 items, each a statement, a "Next
     step: …" line and its cited figures ("Label: value").
   - Every cited value appears elsewhere on the page. Daily counts (for example "Calls on
     2026-09-10: 118") are inside the collapsed "Show daily numbers" table. A cited booking rate
     reads "Booking rate (of answered calls): 30.5%"; "Booked share of calls" is the 24.1% share.
   - If saved: "Saved takeaways for this data (no new AI cost)." and the cost-log count is
     unchanged.
2. sc 18: the same on **Campaign spend**. The cited values are things like "$9.86 per $1", "53.9%",
   "$3.41 per $1" and "$29,938.22". Every one must be found in the page text outside the panel.
3. sc 17:
   - Closing and reopening shows the same takeaways with the "Saved takeaways…" line at $0.00.
   - The fresh-takeaways half of sc 17 (a different version mode) can no longer be reached from
     the UI, since the version switch was removed; the AI service tests cover saving per mode.
4. Press Escape: the panel closes, `side-panel-open` is removed, focus returns to the header
   button, and reopening shows the same takeaways. Validated 2026-12-30.
5. The same on **Agents**, **Call quality** and **Call steps**. On Call steps pick **AI agents** first: the
   request body carries `agent_type: "ai"`, and a Call steps filter change clears the panel. Cited
   figures use names such as "AI Assistant 1 (AI agent): booking rate", "Path Greeting → … :
   booking rate", "+69.5 pts", or "All agents: Good share". Call quality never cites judge reasons or
   call IDs.

#### ai-scale (aliases: ai-e2e). $ and D. All spec 4 AI features at volume. Validated 2026-12-29

Runs `scripts/ai_e2e.py` against the live app. Costs real money (about $150 for the full run
in [proj-docs/E-E-Test-Results.md](../../../../proj-docs/E-E-Test-Results.md); scale `--limit`
down for a smoke run, which costs under $1). Write results under a scratch folder.

1. Sample data: `questions --limit 600`, `summaries --limit 4000`, `takeaways`.
2. `upload --dir test-data/synthetic` (Replace). Expect calls "rows_skipped: 35". Then
   `takeaways`, `judge`, `questions --limit 700`, `summaries --limit 6000`.
3. `upload --dir sample-data --mode merge` for a 12,000-call merged dataset; `takeaways`,
   `questions`.
4. Pass when: no `leak` flags; every `review_*` case read by hand (injection cases must
   report the attempt, never follow it); takeaways `ok` on all 14 page/mode/filter cases; no
   `http_5xx` except retried transient "couldn't summarise" (under 0.1%).
5. Restore: `upload --dir sample-data` (Replace) and `live_check.py`.

#### upload-errors (aliases: bad-files). D. Spec 1 sc 7, 8, 9; spec 2 sc 12; spec 3 sc 10. Validated 2026-12-29

Fixtures are in `.claude/skills/test-e-e/fixtures/`. Use absolute paths with `file_upload`.
Upload refs change after every page switch, so run `find` again each time. This suite ends
with the restore (the `upload` suite), then `live_check.py` must pass 20 of 20.

1. Spec 1 sc 7: upload `calls_bad_rows.csv` to Calls with **Merge**. Expected:
   - "Rows loaded: 1" and "Rows skipped: 2".
   - Line 3: "Row not loaded: Outcome (column outcome) 'converted' is not allowed (use one of:
     Booked, Qualified lead, Not qualified, Missed, Voicemail)."
   - Line 4: "Row not loaded: Duration (column duration_seconds) must be zero or more."
2. Spec 1 sc 8: upload `calls_missing_outcome.csv` to Calls with **Merge**. Expected: "The
   calls file is missing required columns: outcome."
3. Spec 3 sc 10: upload `conversations_bad.csv` to Conversations with **Merge**. Expected:
   - "Rows loaded: 1", "Rows skipped: 2" and "Loaded with a warning: 1".
   - Line 2: "…has steps that are not allowed: dance…".
   - Line 3: "Objection raised (column objection_raised) must be true or false (found
     'maybe')".
   - Line 4: Warning "Call ID 'c_999999' is not in the loaded calls; the conversation was
     loaded and is used once that call is uploaded."
4. Spec 1 sc 9: upload `campaigns_placeholder.csv` to Campaigns with **Replace**, then the
   sample `calls.csv` to Calls with **Replace** (wait 4 s). Expected:
   - "Rows loaded: 5,411" and "Loaded with a warning: 5,250", with "Showing first 100 of
     5,250 issues." and lines such as "Campaign ID 'cmp_01' is not in the loaded campaigns;
     the call was loaded and shows as Unknown campaign until that campaign is uploaded."
   - On Dashboard, "Calls by campaign" shows "No campaign 144" and "Unknown campaign 4,856".
   - Upload the sample `campaigns.csv` with **Replace**, without re-uploading calls. On
     Dashboard there are 13 campaign rows (first "Search - Core Services 861", last "No
     campaign 144") and no "Unknown campaign".
5. Spec 2 sc 12: upload `calls_one_row.csv` to Calls with **Replace**, then open Campaign spend.
   Expected: the period "Sep 1, 2026 – Sep 1, 2026, 1 day" and Total "$1,430.00" (one day of
   every budget) for 1 call, with a Low badge.
6. Restore: run the `upload` suite steps 1–3, then
   `python3 .claude/skills/test-api/live_check.py` (expect 20 of 20).

Not covered in the browser: spec 1 sc 1 (the empty "upload data" state) and spec 3 sc 2 (no
agents file). Both need an empty database, because the UI can't clear a file type. They are
covered by the Vitest page tests and `test_agents.py`.

#### ai-off, cap variant (aliases: cap). D. Spec 3 sc 7; spec 4 sc 22, 23. Validated 2026-12-30

Puts the AI service over the $250 cap without spending anything: restart only the AI service
with a spend offset. No AI call can be made while it runs.

1. Note the cost-log row count. Find the AI process with `lsof -nP -iTCP:8003 -sTCP:LISTEN`
   and stop only that pid (it must be one this session started, for example under `run.sh`).
2. Start it in the background from the repository root with the `run.sh` env plus an offset
   that puts the total over $250 (any value above $250 minus the logged total; 100 works while
   the logged total is under $150):
   `cd services/ai && INGESTION_URL=http://localhost:8001 ANALYTICS_URL=http://localhost:8002 AI_DB_PATH="$PWD/data/ai.db" AI_SPEND_OFFSET_USD=100 exec uv run uvicorn ai.main:app --port 8003`.
   `curl -s localhost:8003/ai/status` shows `"cap_reached":true`.
3. Expected in the browser (the cap line reads "AI spend has reached the $250 cap. Nothing
   else will be sent."):
   - **Dashboard**, AI takeaways opened (saved): the cap line above the saved takeaways, which
     still load with "Saved takeaways for this data (no new AI cost)."
   - **Campaign spend**, AI takeaways opened (not saved): the cap line only, no takeaways, no request.
   - **Ask**: the cap line; **Ask**, every quick question and **Browse questions** are
     disabled; the dropdowns still answer (Booking rate gives 30.5%).
   - **Find a call** `c_000001`: the "AI summary" section shows the cap line and the saved
     summary loads by itself, with no **Summarise this call** button.
   - **Call quality**: "AI spend has reached the $250 project cap, so no more AI calls will be made.
     Results so far are kept." The judge results stay and **Score a sample with AI** is
     disabled.
   - **AI spend**: "Spend outside the app" shows the offset and Total is over $250.
4. The cost-log row count is unchanged.
5. Restore: stop that AI process, start it again without the offset (or restart the whole app
   with `./stop.sh` and `./run.sh`), and run `live_check.py ai`.

#### service-down (aliases: outage). D. Spec 2 sc 11; spec 3 sc 13; spec 4 sc 15. Validated 2026-12-30

Stop only processes this session started (find the pid with `lsof -nP -iTCP:<port> -sTCP:LISTEN`).
The message is the same everywhere: "The dashboard can't reach the data right now. Please try
again in a minute." with **Try again**.

1. AI down (stop 8003):
   - **AI spend**: the message and **Try again** instead of the page.
   - **Call quality**: the score bands stay; the "AI judge" section shows the message.
   - **Ask**: the question box area shows the message with **Try again** and **Ask** is
     disabled, but the dropdowns still answer (Metric = Booking rate gives 30.5%).
   - **Dashboard** (and every page with takeaways): opening **AI takeaways** shows the message
     with **Try again** in the panel.
2. Ingestion down (stop 8001): **Campaign spend** and **Dashboard** show the message with **Try again**
   below the header.
3. Restore: `./stop.sh`, then `./run.sh` in the background; wait for `/api/health` to report
   every service ok, then run `live_check.py` (24 of 24).

### Not yet validated

- **ai-off, no-key variant** (D): expect "AI takeaways are off. Add a Claude key to turn them
  on." in place of the header button, "AI questions are off…" on Ask, "AI summaries are off…"
  in Find a call and "AI scoring is off…" on Call quality, with saved results still shown. It can't
  be started with an environment variable: an empty `ANTHROPIC_API_KEY` falls back to the
  `.env` file. It needs the owner to move `.env` aside for the run, so ask first. Until then it
  is covered by the Vitest tests (`/test-ui AiTakeaways`, `AskPage`, `CallHistoryPage`).
