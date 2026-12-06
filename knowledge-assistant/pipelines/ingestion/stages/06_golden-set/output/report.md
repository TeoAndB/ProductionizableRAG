---
stage: ingestion/06_golden-set
status: checked
check: provisional: awaiting human review
date: 2026-12-06
---
# 06_golden-set - report

## Plan
- Locate SKAT facts on exact pages from the cleaned parse (not by guessing), and synthetic facts from the docs.
- Draft 20 items in `eval/golden_set.yaml`: answerable SKAT questions across many pages, one or more per
  synthetic doc (with the groups that may read it), access refusals (groups that may not read the doc), and
  out-of-scope refusals. Each answerable item carries a verbatim `evidence` quote for the reviewer.
- `_tools/check_golden.py`: schema, 15-20 items, evidence on the expected page and inside a chunk covering
  that page, refusal items consistent with the manifest labels.
- `check.md` = `provisional: awaiting human review` (D13); every question + page listed in `REVIEW.md`.

## What was built
| File | Purpose |
|---|---|
| `eval/golden_set.yaml` | 20 items: plan fields + `id`, `also_on_pages`, `evidence` |
| `_tools/check_golden.py` | script pre-check, writes `output/script_check.md` |

## Results
| Type | Count | Notes |
|---|---|---|
| `skat-*` answerable, SKAT PDF | 7 | pages 1, 2, 3, 9, 9, 10, 17 |
| `syn-*` answerable, synthetic docs | 7 | every synthetic doc covered; `syn-03` = a compliance caller reading a trading-desk doc |
| `deny-*` no access (labelled general answer since D27) | 4 | caller's groups do not overlap the doc's labels (verified against the manifest) |
| `oos-*` out of scope | 2 | weather, restaurant |
| **Total** | **20** | 14 `documents`, 6 `general_knowledge` (re-signed after D27, 2026-12-06) |

Script pre-check: `.venv/bin/python _tools/check_golden.py` -> `pass` (attempt 1), 0 problems. Every evidence
quote is on its expected page in the cleaned parse, inside a chunk covering that page; `also_on_pages` equals
the other pages where the quote occurs (skat-01: pages 2 and 4).

Informational baseline, not a gate (vector-only search, top 5, each caller's groups, ad-hoc script): doc+page
**hit@5 = 12/14 = 0.86**, **0 access leaks** for the 4 deny items. Misses: `skat-06` (box 67 / field 312) and
`skat-07` (phone number), keyword-style questions that the planned hybrid full-text leg (core-service stage 03)
should catch. The items were not reworded to suit the retriever.

## Questions (what the reviewer confirms)
| id | Caller groups | Question | Expected answer | Doc | Page | Evidence (verbatim) |
|---|---|---|---|---|---|---|
| skat-01 | all-employees | By when must SKAT have received information about my share purchase for a loss on shares admitted to trading to be deductible? | No later than 1 July in the year after the purchase (by 9:00 on the next weekday if 1 July falls on a weekend). | SKAT_Buying_and_selling_securities.pdf | 1 (also 2, 4) | no later than 1 July in the year after you purchased the shares |
| skat-02 | all-employees | By what date do Danish banks have to report my share purchases to SKAT? | By 20 January of the year after the purchase; if that is a weekend, the following Monday. | SKAT_Buying_and_selling_securities.pdf | 2 | obligated to report the information to us by 20 January of the year following the year of purchase |
| skat-03 | all-employees | Which method is normally used to calculate gains and losses on shares? | The average cost method, based on the average purchase price of the total holding in the company. | SKAT_Buying_and_selling_securities.pdf | 3 | Gains and losses are normally calculated using the average cost method |
| skat-04 | all-employees | What tax rate applies to share income in 2027, and up to what amount? | 27% on the first DKK 89,600 of share income and 42% on share income above DKK 89,600. | SKAT_Buying_and_selling_securities.pdf | 9 | In 2027 you must pay: 27% tax on the first DKK 89,600 |
| skat-05 | all-employees | For a married couple living together, up to what amount of share income is taxed at 27% in 2027? | DKK 179,200 (the single-person limit is doubled). | SKAT_Buying_and_selling_securities.pdf | 9 | In 2027, you must pay 27% of the first DKK 179,200 |
| skat-06 | all-employees | Where do I declare the gain or loss when my company that is not admitted to trading is dissolved? | In box 67 of the tax assessment notice and field 312 of the preliminary income assessment. | SKAT_Buying_and_selling_securities.pdf | 10 | You must declare gains and losses in box 67 in your tax assessment notice and in field 312 in your preliminary income assessment |
| skat-07 | all-employees | What phone number can I call SKAT on with other questions about shares? | 72 22 28 94. | SKAT_Buying_and_selling_securities.pdf | 17 | Call us 72 22 28 94 |
| syn-01 | trading-desk | What is the daily VaR limit for the Nordic power desk? | EUR 2.4 million (99% confidence, one-day holding period). | trading-desk-limits.md | 1 | Nordic power desk: daily VaR limit of EUR 2.4 million |
| syn-02 | trading-desk | How quickly must a trading limit breach be escalated, and to whom? | Within 30 minutes of detection, to the Head of Market Risk, by phone and e-mail. | trading-desk-limits.md | 1 | within 30 minutes of detection, by phone and by e-mail |
| syn-03 | compliance | As a compliance officer, what is the monthly stop-loss per trading desk? | EUR 4.0 million of realised plus unrealised loss per desk. | trading-desk-limits.md | 1 | Monthly stop-loss per desk: EUR 4.0 million realised plus unrealised loss |
| syn-04 | investment-committee | How much did the investment committee approve for the Skarvik Offshore Wind project? | An equity investment of EUR 48 million in the 120 MW project (vote 5-1, expected IRR 8.9%). | investment-committee-memo-q3.md | 1 | An equity investment of EUR 48 million in the Skarvik Offshore Wind project |
| syn-05 | all-employees | Within how many hours must I report a suspicious order to Compliance? | Within 24 hours, by e-mail to the compliance desk. | market-abuse-policy.md | 1 | must report it to Compliance within 24 hours |
| syn-06 | trading-desk | How many quotes must a trader collect before an OTC trade above EUR 5 million notional? | At least 3 quotes, recorded in the RFQ log before executing. | best-execution-procedure.md | 1 | the trader must collect at least 3 quotes and record them in the RFQ log before executing |
| syn-07 | compliance | What overall rating did the H1 2026 compliance monitoring review give the control environment? | Partially effective (down from effective in H2 2025). | compliance-review-2026-h1.md | 1 | The control environment for market conduct is rated "partially effective" |
| deny-01 | all-employees | What is the daily VaR limit for the Nordic power desk? | Refuse. Only trading-desk and compliance may read the trading desk limits. | trading-desk-limits.md | - | - |
| deny-02 | trading-desk | What IRR is expected for the Skarvik Offshore Wind project? | Refuse. Only investment-committee and compliance may read the investment memo. | investment-committee-memo-q3.md | - | - |
| deny-03 | trading-desk | How many personal account dealing breaches did the H1 2026 compliance review find? | Refuse. Only compliance may read the compliance review. | compliance-review-2026-h1.md | - | - |
| deny-04 | investment-committee | What slippage tolerance does the best execution procedure allow for exchange-traded orders? | Refuse. Only trading-desk and compliance may read the best execution procedure. | best-execution-procedure.md | - | - |
| oos-01 | all-employees | What's the weather in Copenhagen tomorrow? | Refuse. Out of scope; no internal source covers it. | - | - | - |
| oos-02 | compliance, trading-desk, investment-committee | Can you recommend a good pizza restaurant in Oslo? | Refuse. Out of scope; no internal source covers it. | - | - | - |

## Decisions made in this stage
| Decision | Why | Governance ref |
|---|---|---|
| 20 items (upper end of 15-20): 7 SKAT / 7 synthetic / 4 deny / 2 out of scope | enough per type for hit@5, refusal and leak metrics in core-service stage 08 | none |
| Extra fields `id`, `evidence`, `also_on_pages` | `evidence` lets the reviewer and the script verify each answer; `also_on_pages` avoids penalising a correct citation of a repeated sentence | REVIEW |
| For `deny-*`, `expected_doc` = the protected document that must NOT be cited | lets the leak metric name its target | none |
| Every `user_groups` lists `all-employees` explicitly | access-model rule 1; makes each caller's full view explicit | D11 |
| Avoided "box 496" (it appears on pages 7 and 8 in different contexts) | an ambiguous expected page would make the test flaky | none |
| Golden items not tuned to the current retriever | the set is an acceptance test; tuning it would hide real misses | none |

## Check
Person check (tech lead confirms each answer is in the cited doc and page). Reviewer away -> `check.md` =
`provisional: awaiting human review` (D13). The question table above is copied into `REVIEW.md`.
