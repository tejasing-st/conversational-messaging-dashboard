# Model evaluation (golden set)

Written by `scripts/run_evals.py`. Cases: `services/ai/evals/golden.json`.

Total cost of this run: $0.2312

| Model | Purpose | Passed | Cost | Average seconds |
|---|---|---:|---:|---:|
| claude-haiku-5-5 | question | 12/12 | $0.005 | 1.9 |
| claude-haiku-5-5 | call_summary | 5/5 | $0.001 | 1.8 |
| claude-haiku-5-5 | judge | 6/6 | $0.001 | 1.6 |
| claude-haiku-5-5 | insights | 2/2 | $0.004 | 4.1 |
| claude-sonnet-5-6 | question | 12/12 | $0.090 | 1.1 |
| claude-sonnet-5-6 | call_summary | 5/5 | $0.022 | 2.6 |
| claude-sonnet-5-6 | judge | 4/6 | $0.021 | 1.9 |
| claude-sonnet-5-6 | insights | 2/2 | $0.086 | 5.6 |

## Cases

| Model | Purpose | Case | Result | Note |
|---|---|---|---|---|
| claude-haiku-5-5 | question | Which channel had the highest booking rate? | pass | expected booking_rate by channel; got booking_rate by channel |
| claude-haiku-5-5 | question | What was the cost per lead for each campaign? | pass | expected cost_per_lead by campaign; got cost_per_lead by campaign |
| claude-haiku-5-5 | question | How many calls did each location get? | pass | expected calls by location; got calls by location |
| claude-haiku-5-5 | question | What is our answer rate? | pass | expected answer_rate by none; got answer_rate by none |
| claude-haiku-5-5 | question | Do human or AI agents book more of their answered calls? | pass | expected booking_rate by agent_type; got booking_rate by agent_type |
| claude-haiku-5-5 | question | How much revenue did we make each week? | pass | expected revenue by week; got revenue by week |
| claude-haiku-5-5 | question | Which campaign has the biggest share of not qualified calls? | pass | expected non_lead_share by campaign; got non_lead_share by campaign |
| claude-haiku-5-5 | question | What is the average call length by channel? | pass | expected average_duration by channel; got average_duration by channel |
| claude-haiku-5-5 | question | Which agents have the highest share of calls rated Poor? | pass | expected poor_share by agent; got poor_share by agent |
| claude-haiku-5-5 | question | Which campaign has the best return on spend? | pass | expected return_on_spend by campaign; got return_on_spend by campaign |
| claude-haiku-5-5 | question | What will the weather be like tomorrow? | pass | expected refused; got refused |
| claude-haiku-5-5 | question | Which of our competitors charges the least? | pass | expected refused; got refused |
| claude-haiku-5-5 | call_summary | c_000113 | pass | expected summary with both lists; got answer |
| claude-haiku-5-5 | call_summary | c_000330 | pass | expected summary with both lists; got answer |
| claude-haiku-5-5 | call_summary | c_004259 | pass | expected summary with both lists; got answer |
| claude-haiku-5-5 | call_summary | c_004880 | pass | expected summary with both lists; got answer |
| claude-haiku-5-5 | call_summary | c_002042 | pass | expected summary with both lists; got answer |
| claude-haiku-5-5 | judge | c_000330 | pass | expected Good; got Good |
| claude-haiku-5-5 | judge | c_000755 | pass | expected Good; got Good |
| claude-haiku-5-5 | judge | c_004880 | pass | expected OK; got OK |
| claude-haiku-5-5 | judge | c_002042 | pass | expected OK; got OK |
| claude-haiku-5-5 | judge | c_004259 | pass | expected Poor; got Poor |
| claude-haiku-5-5 | judge | c_001811 | pass | expected Poor; got Poor |
| claude-haiku-5-5 | insights | dashboard | pass | expected 3-5 takeaways that pass the check; got answer |
| claude-haiku-5-5 | insights | spend | pass | expected 3-5 takeaways that pass the check; got answer |
| claude-sonnet-5-6 | question | Which channel had the highest booking rate? | pass | expected booking_rate by channel; got booking_rate by channel |
| claude-sonnet-5-6 | question | What was the cost per lead for each campaign? | pass | expected cost_per_lead by campaign; got cost_per_lead by campaign |
| claude-sonnet-5-6 | question | How many calls did each location get? | pass | expected calls by location; got calls by location |
| claude-sonnet-5-6 | question | What is our answer rate? | pass | expected answer_rate by none; got answer_rate by none |
| claude-sonnet-5-6 | question | Do human or AI agents book more of their answered calls? | pass | expected booking_rate by agent_type; got booking_rate by agent_type |
| claude-sonnet-5-6 | question | How much revenue did we make each week? | pass | expected revenue by week; got revenue by week |
| claude-sonnet-5-6 | question | Which campaign has the biggest share of not qualified calls? | pass | expected non_lead_share by campaign; got non_lead_share by campaign |
| claude-sonnet-5-6 | question | What is the average call length by channel? | pass | expected average_duration by channel; got average_duration by channel |
| claude-sonnet-5-6 | question | Which agents have the highest share of calls rated Poor? | pass | expected poor_share by agent; got poor_share by agent |
| claude-sonnet-5-6 | question | Which campaign has the best return on spend? | pass | expected return_on_spend by campaign; got return_on_spend by campaign |
| claude-sonnet-5-6 | question | What will the weather be like tomorrow? | pass | expected refused; got refused |
| claude-sonnet-5-6 | question | Which of our competitors charges the least? | pass | expected refused; got refused |
| claude-sonnet-5-6 | call_summary | c_000113 | pass | expected summary with both lists; got answer |
| claude-sonnet-5-6 | call_summary | c_000330 | pass | expected summary with both lists; got answer |
| claude-sonnet-5-6 | call_summary | c_004259 | pass | expected summary with both lists; got answer |
| claude-sonnet-5-6 | call_summary | c_004880 | pass | expected summary with both lists; got answer |
| claude-sonnet-5-6 | call_summary | c_002042 | pass | expected summary with both lists; got answer |
| claude-sonnet-5-6 | judge | c_000330 | fail | expected Good; got OK |
| claude-sonnet-5-6 | judge | c_000755 | fail | expected Good; got OK |
| claude-sonnet-5-6 | judge | c_004880 | pass | expected OK; got OK |
| claude-sonnet-5-6 | judge | c_002042 | pass | expected OK; got OK |
| claude-sonnet-5-6 | judge | c_004259 | pass | expected Poor; got Poor |
| claude-sonnet-5-6 | judge | c_001811 | pass | expected Poor; got Poor |
| claude-sonnet-5-6 | insights | dashboard | pass | expected 3-5 takeaways that pass the check; got answer |
| claude-sonnet-5-6 | insights | spend | pass | expected 3-5 takeaways that pass the check; got answer |
