# REVIEW - what the tech lead must check after the autonomous run

**Status: all signed by the tech lead on 2026-12-06** (stage 03 labels, stage 04 spot-check, stage 06 golden set, all
as drafted). Kept as the record of what was reviewed.

Written during the autonomous ingestion run of 2026-12-06 (reviewer away, decision D13). Each item is a
person check the plan requires. Nothing here is signed yet: the matching `check.md` files say
`provisional: awaiting human review`. After reviewing, replace that first line with
`pass, approved by <name> <date>` or `fail: <why>`.

## 1. Stage 03: access labels (GDPR/RBAC decision)

Where: [03 report](pipelines/ingestion/stages/03_inventory/output/report.md), labels in `data/labels.yaml`.
Sign in: `pipelines/ingestion/stages/03_inventory/output/check.md`.

Approve or change every row. "**read**" = callers holding that group retrieve the document; every
caller also holds `all-employees`.

| Document | Dept | Synthetic | `all-employees` | `trading-desk` | `investment-committee` | `compliance` | sha256 (12) |
|---|---|---|---|---|---|---|---|
| `data/raw/SKAT_Buying_and_selling_securities.pdf`<br>Buying and selling shares and securities | tax | no | **read** | - | - | - | `93ec2b8b22cb` |
| `data/raw/synthetic/best-execution-procedure.md`<br>Best Execution Procedure for the Trading Desk | trading | yes | - | **read** | - | **read** | `f7f6b8f9547c` |
| `data/raw/synthetic/compliance-review-2026-h1.md`<br>Compliance Monitoring Review H1 2026 | compliance | yes | - | - | - | **read** | `6cb76a15d6ca` |
| `data/raw/synthetic/investment-committee-memo-q3.md`<br>Investment Committee Memo Q3 2026 | finance | yes | - | - | **read** | **read** | `fe6872dc8bb4` |
| `data/raw/synthetic/market-abuse-policy.md`<br>Market Abuse and Personal Dealing Policy | compliance | yes | **read** | - | - | - | `142f56f6de08` |
| `data/raw/synthetic/trading-desk-limits.md`<br>Trading Desk Risk Limits 2026 | market-risk | yes | - | **read** | - | **read** | `61bcd4b11aec` |
Questions to decide while reviewing:
- Is the SKAT PDF (public tax guidance) right for `all-employees`, department `tax`?
- Should `market-abuse-policy.md` (applies to all staff) stay readable by everyone? (agent: yes)
- Should `compliance-review-2026-h1.md` be `compliance` only, hidden even from the trading desk it
  criticises? (agent: yes, it names internal control failures)
- If a label changes: edit `data/labels.yaml`, run `.venv/bin/python _tools/build_manifest.py`, then re-run
  stages 04 and 05 (their checks re-verify the groups).

## 2. Stage 04: spot-check 5 chunks for broken text

Where: [spot_check.md](pipelines/ingestion/stages/04_parse-chunk/output/spot_check.md) (5 chunks, seed 42),
agent notes in the [04 report](pipelines/ingestion/stages/04_parse-chunk/output/report.md).
The script check passed, so `check.md` says `pass`; this read is the plan's extra person step.
Look for: split words, leftover headers/footers, garbled characters, wrong page ranges. Known and accepted
by the agent: the page-1 breadcrumb line in SKAT chunk 0, markdown `##`/`**` kept in synthetic chunks.
If you find a problem: fix `src/rag/ingestion/parse.py`, re-run stage 04, then stage 05.

## 3. Stage 06: golden set (acceptance test for the Core AI Service)

Where: `eval/golden_set.yaml`, [06 report](pipelines/ingestion/stages/06_golden-set/output/report.md),
script pre-check in `pipelines/ingestion/stages/06_golden-set/output/script_check.md` (pass).
Sign in: `pipelines/ingestion/stages/06_golden-set/output/check.md`.

For each row confirm: the answer is right, it is on that page of that document (open the PDF at the page),
the caller's groups make sense, and refusals really should refuse. "Caller groups" omits `all-employees`,
which every caller holds.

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

Also decide: are 2 out-of-scope items enough, and should the set include a question whose answer spans two
documents (none does now)?

## 4. Decisions taken without you (accept or reverse)

See `RUN_SUMMARY.md`, "Decisions made without you", and D12-D17 in `../project_governance.md`.
