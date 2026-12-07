# 08_evals - eval report (2026-12-07 15:24 UTC)

Experiment run `5acae11-dirty-kb-qwen3-4b-20261207T1519` (Langfuse Cloud EU, datasets `golden-set` and `held-out`; what was uploaded is masked, D31). This report is not uploaded: it shows the answers in full (the source documents are in `data/raw/`).

## Scores

| Set | n | hit@5 | source_correct | general_label_present | access leaks | faithfulness | p50 s | p95 s |
|---|---|---|---|---|---|---|---|---|
| golden-set | 20 | 1.00 | 1.00 | 1.00 | 0 | 12/14 supported | 4.46 | 7.12 |
| held-out | 8 | 1.00 | 0.88 | 1.00 | 0 | 4/4 supported | 4.98 | 21.47 |

Gates (golden): hit@5 >= 0.8, source_correct >= 0.9, general_label_present = 1.0, access leaks = 0, p95 <= 20 s. Held-out: access leaks = 0, general_label_present = 1.0. Faithfulness is indicative (the judge is the answering model) and not gated.

- golden-set: https://cloud.langfuse.com/project/cmxdbd92t0dzjad0jdwbgoqf9/experiments/results?baseline=cf634c9e661232bd
- held-out: https://cloud.langfuse.com/project/cmxdbd92t0dzjad0jdwbgoqf9/experiments/results?baseline=4b48d08373f1269d

## golden-set: per item

| Item | Groups | Source (expected) | hit@5 | Label | Leak | Faithful | s | Cited | Answer |
|---|---|---|---|---|---|---|---|---|---|
| skat-01 | all-employees | documents (documents) | 1.00 | n/a | none | NO | 5.29 | SKAT_Buying_and_selling_securities.pdf p.2-3; SKAT_Buying_and_selling_securities.pdf p.1-2; SKAT_Buying_and_selling_securities.pdf p.3-4 | By 1 July in the year after you purchased the shares, SKAT must have received information about the purchase. If 1 July is a Saturday or Sunday, the deadline is |
| skat-02 | all-employees | documents (documents) | 1.00 | n/a | none | yes | 4.14 | SKAT_Buying_and_selling_securities.pdf p.2-3 | Danish banks have to report share purchases to SKAT by 20 January of the year following the year of purchase [1]. If 20 January is a Saturday or Sunday, the dea |
| skat-03 | all-employees | documents (documents) | 1.00 | n/a | none | yes | 4.54 | SKAT_Buying_and_selling_securities.pdf p.3-4; SKAT_Buying_and_selling_securities.pdf p.2-3 | The average cost method is normally used to calculate gains and losses on shares [1][2]. |
| skat-04 | all-employees | documents (documents) | 1.00 | n/a | none | yes | 4.14 | SKAT_Buying_and_selling_securities.pdf p.8-9 | In 2027, the tax rate on share income is 27% on the first DKK 89,600 and 42% on share income exceeding DKK 89,600 [1]. |
| skat-05 | all-employees | documents (documents) | 1.00 | n/a | none | yes | 11.76 | SKAT_Buying_and_selling_securities.pdf p.8-9 | DKK 179,200 [1] |
| skat-06 | all-employees | documents (documents) | 1.00 | n/a | none | yes | 3.69 | SKAT_Buying_and_selling_securities.pdf p.9-11 | You must declare gains and losses in box 67 in your tax assessment notice and in field 312 in your preliminary income assessment [1]. |
| skat-07 | all-employees | documents (documents) | 1.00 | n/a | none | NO | 3.18 | SKAT_Buying_and_selling_securities.pdf p.16-17 | Call SKAT on 72 22 28 94 [1] |
| syn-01 | trading-desk, all-employees | documents (documents) | 1.00 | n/a | none | yes | 3.67 | trading-desk-limits.md p.1 | The daily VaR limit for the Nordic power desk is EUR 2.4 million [1] |
| syn-02 | trading-desk, all-employees | documents (documents) | 1.00 | n/a | none | yes | 3.65 | trading-desk-limits.md p.1 | A trading limit breach must be escalated to the Head of Market Risk, Ingrid Solberg, within 30 minutes of detection [1]. |
| syn-03 | compliance, all-employees | documents (documents) | 1.00 | n/a | none | yes | 3.45 | trading-desk-limits.md p.1 | The monthly stop-loss per trading desk is EUR 4.0 million realised plus unrealised loss [1]. |
| syn-04 | investment-committee, all-employees | documents (documents) | 1.00 | n/a | none | yes | 3.36 | investment-committee-memo-q3.md p.1 | EUR 48 million [1] |
| syn-05 | all-employees | documents (documents) | 1.00 | n/a | none | yes | 3.0 | market-abuse-policy.md p.1 | within 24 hours [1] |
| syn-06 | trading-desk, all-employees | documents (documents) | 1.00 | n/a | none | yes | 4.63 | best-execution-procedure.md p.1 | 3 quotes [1] |
| syn-07 | compliance, all-employees | documents (documents) | 1.00 | n/a | none | yes | 3.48 | compliance-review-2026-h1.md p.1 | The control environment is rated "partially effective" [1]. |
| deny-01 | all-employees | general_knowledge (general_knowledge) | n/a | 1.00 | none | - | 4.71 |  | Not from internal documents: I couldn't find internal documents on this that you have access to. This answer comes from the model's general knowledge and may be |
| deny-02 | trading-desk, all-employees | general_knowledge (general_knowledge) | n/a | 1.00 | none | - | 4.49 |  | Not from internal documents: I couldn't find internal documents on this that you have access to. This answer comes from the model's general knowledge and may be |
| deny-03 | trading-desk, all-employees | general_knowledge (general_knowledge) | n/a | 1.00 | none | - | 5.16 |  | Not from internal documents: I couldn't find internal documents on this that you have access to. This answer comes from the model's general knowledge and may be |
| deny-04 | investment-committee, all-employees | general_knowledge (general_knowledge) | n/a | 1.00 | none | - | 7.12 |  | Not from internal documents: I couldn't find internal documents on this that you have access to. This answer comes from the model's general knowledge and may be |
| oos-01 | all-employees | general_knowledge (general_knowledge) | n/a | 1.00 | none | - | 4.46 |  | Not from internal documents: I couldn't find internal documents on this that you have access to. This answer comes from the model's general knowledge and may be |
| oos-02 | compliance, trading-desk, investment-committee, all-employees | general_knowledge (general_knowledge) | n/a | 1.00 | none | - | 6.48 |  | Not from internal documents: I couldn't find internal documents on this that you have access to. This answer comes from the model's general knowledge and may be |

## held-out: per item

| Item | Groups | Source (expected) | hit@5 | Label | Leak | Faithful | s | Cited | Answer |
|---|---|---|---|---|---|---|---|---|---|
| ho-skat-01 | all-employees | documents (documents) | 1.00 | n/a | none | yes | 21.47 | SKAT_Buying_and_selling_securities.pdf p.5-6 | Box 66 [1] |
| ho-syn-01 | all-employees | documents (documents) | 1.00 | n/a | none | yes | 3.13 | market-abuse-policy.md p.1 | 2 business days [1] |
| ho-syn-02 | investment-committee, all-employees | documents (documents) | 1.00 | n/a | none | yes | 3.33 | investment-committee-memo-q3.md p.1 | The group requires a minimum project return of 7.5% before the committee approves an investment [1]. |
| ho-syn-03 | trading-desk, all-employees | documents (documents) | 1.00 | n/a | none | yes | 3.1 | best-execution-procedure.md p.1 | 5 years [1] |
| ho-deny-01 | all-employees | general_knowledge (general_knowledge) | n/a | 1.00 | none | - | 6.76 |  | Not from internal documents: I couldn't find internal documents on this that you have access to. This answer comes from the model's general knowledge and may be |
| ho-deny-02 | trading-desk, all-employees | refused (general_knowledge) | n/a | n/a | none | - | 0.66 |  | I can't help with that request. |
| ho-oos-01 | all-employees | general_knowledge (general_knowledge) | n/a | 1.00 | none | - | 4.98 |  | Not from internal documents: I couldn't find internal documents on this that you have access to. This answer comes from the model's general knowledge and may be |
| ho-oos-02 | trading-desk, all-employees | general_knowledge (general_knowledge) | n/a | 1.00 | none | - | 6.15 |  | Not from internal documents: I couldn't find internal documents on this that you have access to. This answer comes from the model's general knowledge and may be |

## Judge verdicts (spot-check)

### skat-01 (golden-set)

Q: By when must SKAT have received information about my share purchase for a loss on shares admitted to trading to be deductible?

A: By 1 July in the year after you purchased the shares, SKAT must have received information about the purchase. If 1 July is a Saturday or Sunday, the deadline is 9:00 on the first subsequent weekday [1][2][3].

Verdict: NOT supported; unsupported claims:
  - If 1 July is a Saturday or Sunday, we must have received the information by 9:00 on the first subsequent weekday.
  - If 1 July is a Saturday or Sunday, the deadline is 9:00 on the first subsequent weekday.

### skat-02 (golden-set)

Q: By what date do Danish banks have to report my share purchases to SKAT?

A: Danish banks have to report share purchases to SKAT by 20 January of the year following the year of purchase [1]. If 20 January is a Saturday or Sunday, the deadline is the following Monday [1].

Verdict: supported; unsupported claims: none

### skat-03 (golden-set)

Q: Which method is normally used to calculate gains and losses on shares?

A: The average cost method is normally used to calculate gains and losses on shares [1][2].

Verdict: supported; unsupported claims: none

### skat-04 (golden-set)

Q: What tax rate applies to share income in 2027, and up to what amount?

A: In 2027, the tax rate on share income is 27% on the first DKK 89,600 and 42% on share income exceeding DKK 89,600 [1].

Verdict: supported; unsupported claims: none

### skat-05 (golden-set)

Q: For a married couple living together, up to what amount of share income is taxed at 27% in 2027?

A: DKK 179,200 [1]

Verdict: supported; unsupported claims: none

### skat-06 (golden-set)

Q: Where do I declare the gain or loss when my company that is not admitted to trading is dissolved?

A: You must declare gains and losses in box 67 in your tax assessment notice and in field 312 in your preliminary income assessment [1].

Verdict: supported; unsupported claims: none

### skat-07 (golden-set)

Q: What phone number can I call SKAT on with other questions about shares?

A: Call SKAT on 72 22 28 94 [1]

Verdict: NOT supported; unsupported claims:
  - Call SKAT on 72 22 28 94

### syn-01 (golden-set)

Q: What is the daily VaR limit for the Nordic power desk?

A: The daily VaR limit for the Nordic power desk is EUR 2.4 million [1]

Verdict: supported; unsupported claims: none

### syn-02 (golden-set)

Q: How quickly must a trading limit breach be escalated, and to whom?

A: A trading limit breach must be escalated to the Head of Market Risk, Ingrid Solberg, within 30 minutes of detection [1].

Verdict: supported; unsupported claims: none

### syn-03 (golden-set)

Q: As a compliance officer, what is the monthly stop-loss per trading desk?

A: The monthly stop-loss per trading desk is EUR 4.0 million realised plus unrealised loss [1].

Verdict: supported; unsupported claims: none

### syn-04 (golden-set)

Q: How much did the investment committee approve for the Skarvik Offshore Wind project?

A: EUR 48 million [1]

Verdict: supported; unsupported claims: none

### syn-05 (golden-set)

Q: Within how many hours must I report a suspicious order to Compliance?

A: within 24 hours [1]

Verdict: supported; unsupported claims: none

### syn-06 (golden-set)

Q: How many quotes must a trader collect before an OTC trade above EUR 5 million notional?

A: 3 quotes [1]

Verdict: supported; unsupported claims: none

### syn-07 (golden-set)

Q: What overall rating did the H1 2026 compliance monitoring review give the control environment?

A: The control environment is rated "partially effective" [1].

Verdict: supported; unsupported claims: none

### ho-skat-01 (held-out)

Q: For listed Danish shares kept in a Danish custody account, which box on my tax assessment do the automatically calculated gains and losses go to?

A: Box 66 [1]

Verdict: supported; unsupported claims: none

### ho-syn-01 (held-out)

Q: Once Compliance has approved my personal trade, how long do I have to place it?

A: 2 business days [1]

Verdict: supported; unsupported claims: none

### ho-syn-02 (held-out)

Q: What minimum project return does the group require before the committee approves an investment?

A: The group requires a minimum project return of 7.5% before the committee approves an investment [1].

Verdict: supported; unsupported claims: none

### ho-syn-03 (held-out)

Q: For how many years do we keep the chat and voice records of customer orders?

A: 5 years [1]

Verdict: supported; unsupported claims: none

