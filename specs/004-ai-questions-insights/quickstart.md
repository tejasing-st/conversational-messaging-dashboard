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
