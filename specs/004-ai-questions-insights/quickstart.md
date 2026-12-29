# Quickstart: Custom Questions, AI Spend Report and AI Insights

This guide proves spec 4 works end to end. Contracts: [contracts/](./contracts/). Shapes and
rules: [data-model.md](./data-model.md).

Run and test commands are as before:

- `./run.sh` starts the four services and the UI.
- `make test` runs every suite.
- `./stop.sh` stops everything and frees the ports.

## Setup

1. Upload the sample files with "Replace" (as in
   [spec 3's quickstart](../003-agent-analysis-scoring/quickstart.md)):
   `locations.csv`, `campaigns.csv`, `calls.csv`, `agents.csv`, `conversations.csv`.
2. For the AI scenarios, put `ANTHROPIC_API_KEY=...` in the repository's `.env` (gitignored).
   Without it, every scenario marked "no key" still works.
3. Paid scenarios (marked **$**) spend real money. They run only with the owner's approval.
   Their cost appears on the AI spend page.

## Validation scenarios

| # | Scenario | Expected |
|---|----------|----------|
| 1 | Open "Ask a question" with no key | The question box says AI questions are off. The reading panel's dropdowns work: Booking rate × Channel gives one row per channel with "N of M answered calls" and a badge |
| 2 | Dropdowns: Booking rate, grouped by agent type, latest | Human and AI rates equal the Agents page summaries |
| 3 | Dropdowns: Cost per lead, grouped by campaign | Each row equals the Spend page's campaign row |
| 4 | Dropdowns: Spend, grouped by agent | Every row shows a dash and "Spend isn't tracked by agent" |
| 5 | Dropdowns: a date range outside the data | "No calls match this question" naming the data's date range |
| 6 | **$** Ask "Which channel had the highest booking rate?" | Reading "Booking rate · grouped by channel · … · latest version of each call · out of answered calls"; rows sorted highest first; numbers equal scenario 1. Answer within 10 s |
| 7 | Ask the same question again | Same answer; `cached`; AI spend unchanged |
| 8 | Change the grouping to location in the reading panel | New answer within 2 s; no new cost-log row |
| 9 | **$** Ask "Why do callers hang up?" | "I can't answer that yet" plus 3 example questions; no numbers |
| 10 | **$** Ask about a campaign that doesn't exist | Names the unknown campaign and up to 3 closest names; no numbers |
| 11 | **$** Ask "best campaign" | A note such as "I read 'best' as booking rate"; answer shown |
| 12 | Type 501 characters | Refused: "Questions can be up to 500 characters." No AI call |
| 13 | Open "AI spend" (no key is fine) | Total = logged + outside spend; $250 cap; amount left; by purpose and by model tables; 20 most recent calls. Figures equal the sum of `/ai/cost-log` to the cent. Loads within 2 s |
| 14 | Press "Download report"; run `make ai-spend` | Both give the same markdown; `docs/ai-spend.md` matches the page to the cent and contains no key |
| 15 | Stop the AI service, open AI spend and Ask | AI spend shows "can't be loaded right now" with "Try again". Ask's dropdowns still answer. Other pages unaffected |
| 16 | **$** Dashboard: "Get AI takeaways" | 3 to 5 takeaways labelled AI-written. Each lists figures that appear on the page at its rounding |
| 17 | Press it again; switch version mode | Repeat is saved ($0.00). The other version mode makes fresh takeaways (**$**) |
| 18 | **$** Spend page: "Get AI takeaways" | As 16, citing Spend page figures |
| 19 | **$** Call history: a booked call → "Summarise this call" | Summary, "What went well" and "What could be better", labelled AI-written, within 15 s; outcome stated correctly |
| 20 | Summarise the same call again | Saved summary; $0.00 |
| 21 | Call history: a call with no conversation | No button; "No conversation data for this call." |
| 22 | No key: Dashboard, Spend, Call history | Buttons replaced by "AI takeaways are off…" / "AI summaries are off…"; everything else works |
| 23 | Set a tiny cap (`AI_SPEND_OFFSET_USD=249.99`), press any AI button | "AI spend has reached the $250 cap…". Saved takeaways and summaries still show. Dropdowns still answer |
| 24 | **$** 20-question reading set (SC-301) | At least 18 of 20 read correctly the first time; every number equals the reference |
| 25 | Total spec 4 AI spend after scenarios 6–24 | Under $10 (SC-307), shown by purpose on the AI spend page |
| 26 | A marketer asks a question and reads the answer unaided (SC-309) | Done within 2 minutes (**needs a person**) |

## Results (T068, T069 — 2026-12-29)

Run on the sample data (5,411 calls, Sep 1 – Oct 30, 2026) with `claude-sonnet-5-6`, through the
gateway and the AI service. The UI wording for scenarios 1, 15 and 22 was checked through the API
responses plus the frontend tests, not in a browser.

**Scenario 24 (SC-301): 19 of 20 read correctly; cost $0.15.** The 20 questions and expected
readings are in `services/ai/tests/question_set.json`. Run them with
`python3 scripts/check_question_set.py`. The one miss: "Compare the booking rate of human and AI
agents." The model also filtered agent types to human and AI, which leaves out calls with an
unknown agent type. Its answer rows are right, but the reading differs from the expected one.

| # | Result | Notes |
|---|--------|-------|
| 1 | Pass | 6 channel rows, "N of M answered calls", confidence badge. No-key text: see 22 |
| 2 | Pass | Human 30.5% (1,003 of 3,287), AI 30.5% (201 of 658), equal to the Agents page groups |
| 3 | Pass | 13 of 13 campaign cost-per-lead figures equal the Spend page |
| 4 | Pass | Every value empty; note "Spend isn't tracked by agent" |
| 5 | Pass | "No calls match this question. The data covers Sep 1, 2026 – Oct 30, 2026." |
| 6 | Pass | Live reading took about 1.4 s (first asked in the scenario 24 run). The model read "the highest" as 1 row: Direct, 41.2%, the top row of scenario 1 |
| 7 | Pass | `cached`, $0.00, same answer |
| 8 | Pass | Location grouping answered in 0.23 s; no new cost-log row |
| 9 | Pass | "I can't answer that yet…" with a plain reason and 3 examples; no numbers |
| 10 | Pass after fix | First run: the model returned "unsupported" for an unknown campaign name, so no suggestions appeared. Fixed by adding a prompt rule to copy unknown names as written (test `test_prompt_tells_model_to_pass_unknown_names_through`). Rerun: "Social Retargetting Plus" now lists "Social - Retargeting" and "Display - Retargeting"; a name with no close match lists none. A small typo ("Brnad Termz") was corrected by the model to the real campaign |
| 11 | Pass | Note "I read 'best' as highest booking rate." |
| 12 | Pass | 422 "Questions can be up to 500 characters."; no AI call |
| 13 | Pass | Loads in 0.02 s; total $1.52 = cost-log sum to the cent; 5 purposes, 1 model, 20 recent |
| 14 | Pass | Download and `make ai-spend` give the same markdown apart from the "As of" time; no key |
| 15 | Pass | AI service stopped: AI endpoints return 502 "can't reach…"; dropdown query, Dashboard and Spend data return 200 |
| 16 | Pass | 5 checked takeaways in 7.8 s, $0.027 |
| 17 | Pass | Repeat saved ($0.00); "all versions" made fresh takeaways ($0.025) |
| 18 | Pass | 4 checked takeaways in 6.5 s, $0.062 |
| 19 | Pass | Booked call `c_000001` summarised in 2.8 s, $0.006 |
| 20 | Pass | Saved summary; $0.00 |
| 21 | Pass | `c_000006`: `has_conversation` false; summary request 404 |
| 22 | Pass | AI service with no key: questions, takeaways and summaries return 409 with "…are off. Add a Claude key…". Saved takeaways and summaries still show. Nothing logged |
| 23 | Pass | AI service with `AI_SPEND_OFFSET_USD=249.99`: new requests return 409 with the cap message. Saved results still show. Nothing logged |
| 24 | Pass | 19 of 20 (see above) |
| 25 | Pass | Spec 4 AI spend $0.32: questions $0.20, takeaways $0.11, summaries $0.01. Well under $10 (SC-307) |
| 26 | Open | Needs a person (SC-309) |

The AI spend breakdown at the end of the run is in `docs/ai-spend.md`.

## Automated checks

- **Tests**: `make test` covers:
  - the query engine against `tests/query_reference.py` and the existing page views;
  - name matching;
  - the takeaway figure check at every rounding;
  - the three caches;
  - the spend report and its markdown;
  - key-off, cap and down paths;
  - the absence of the caller hash, the tracking number and the key in prompts, responses and
    the report;
  - the new pages and components.

  No test calls the real model.
- **OpenAPI**: `make openapi` then `make typegen` gives no drift.
- **Secrets**: the secret scan finds no key in tracked files, the diff, `docs/ai-spend.md` or the
  run logs.
