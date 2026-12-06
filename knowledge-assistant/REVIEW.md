# REVIEW - what the tech lead must check after the autonomous run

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
