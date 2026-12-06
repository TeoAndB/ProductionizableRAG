---
stage: ingestion/03_inventory
status: checked
check: provisional: awaiting human review
date: 2026-12-06
---
# 03_inventory - report

## Plan
- Draft 5 synthetic finance markdown docs in `data/raw/synthetic/` for a fictional Nordic energy trading
  company, each with the SYNTHETIC banner, frontmatter, and 5+ unique checkable facts (amounts, dates, codes).
- One per access pattern: trading desk (x2), investment committee, all employees, compliance only.
- Write `data/labels.yaml` (the access decision) and `_tools/build_manifest.py` (generate + `--verify`).
- Generate `data/manifest.yaml`, run the script pre-check, write the docs x groups table here and in
  `REVIEW.md`, and set `check.md` to `provisional: awaiting human review` (D13).

## What was built
| File | Purpose |
|---|---|
| `data/raw/synthetic/*.md` (5) | synthetic finance docs, fictional company "Halvfjord Energy Trading A/S", SYNTHETIC banner, frontmatter |
| `data/labels.yaml` | the access decision per raw file (department, groups, language): the one human-edited home |
| `data/manifest.yaml` | generated: path, title, source_type, department, access_groups, sha256, language, is_synthetic |
| `_tools/build_manifest.py` | generates the manifest; `--verify` is the script pre-check |

## Docs x access groups (what the reviewer approves)
"**read**" = callers holding that group may retrieve the document. Every caller also holds `all-employees`
(`_shared/access-model.md`, rule 1), so a trading-desk user also reads the two all-employees docs.

| Document | Dept | Synthetic | `all-employees` | `trading-desk` | `investment-committee` | `compliance` | sha256 (12) |
|---|---|---|---|---|---|---|---|
| `data/raw/SKAT_Buying_and_selling_securities.pdf`<br>Buying and selling shares and securities | tax | no | **read** | - | - | - | `93ec2b8b22cb` |
| `data/raw/synthetic/best-execution-procedure.md`<br>Best Execution Procedure for the Trading Desk | trading | yes | - | **read** | - | **read** | `f7f6b8f9547c` |
| `data/raw/synthetic/compliance-review-2026-h1.md`<br>Compliance Monitoring Review H1 2026 | compliance | yes | - | - | - | **read** | `6cb76a15d6ca` |
| `data/raw/synthetic/investment-committee-memo-q3.md`<br>Investment Committee Memo Q3 2026 | finance | yes | - | - | **read** | **read** | `fe6872dc8bb4` |
| `data/raw/synthetic/market-abuse-policy.md`<br>Market Abuse and Personal Dealing Policy | compliance | yes | **read** | - | - | - | `142f56f6de08` |
| `data/raw/synthetic/trading-desk-limits.md`<br>Trading Desk Risk Limits 2026 | market-risk | yes | - | **read** | - | **read** | `61bcd4b11aec` |

## Results
- 6 documents: 1 real (SKAT PDF, 17 pages, public Danish Tax Agency guidance), 5 synthetic markdown docs
  (260-371 words each).
- Unique checkable facts planted (used by stages 05-06): VaR limit EUR 2.4 million and escalation within
  30 minutes (`trading-desk-limits.md`); Skarvik EUR 48 million, 120 MW, IRR 8.9% vs hurdle 7.5%, vote 5-1
  (`investment-committee-memo-q3.md`); STOR report within 24 hours, 30-day holding period, gifts over
  EUR 100 (`market-abuse-policy.md`); 3 quotes above EUR 5 million, slippage 0.15%, records 5 years
  (`best-execution-procedure.md`); rating "partially effective", 12 PAD breaches, VaR EUR 2.9 million on
  14 March 2026 (`compliance-review-2026-h1.md`).
- Pre-check: `.venv/bin/python _tools/build_manifest.py --verify` -> `verify: 6 manifest entries, 0 problems`.

## Decisions made in this stage
| Decision | Why | Governance ref |
|---|---|---|
| 5th synthetic doc `compliance-review-2026-h1.md` labelled `[compliance]` only | the plan allowed 4-5 docs; this one tests the compliance-only label, which no other doc exercises | D13 / review |
| Labels in `data/labels.yaml`; `manifest.yaml` generated | one human-edited home for the RBAC decision; hashes and titles computed, never typed | invariant 9 |
| Departments: market-risk, finance, compliance (x2), trading, tax | from each document's stated owner | review |
| Fictional company and people, marked "(fictional)" | no real organisation or person is impersonated in synthetic data | none |
| `--verify` also enforces "restricted doc must list `compliance`" | access-model rule 3 is implemented in labels, so a script guards it | D11 |

## Check
Person check (tech lead approves every label). Reviewer away -> `check.md` = `provisional: awaiting human
review` (D13). The docs x groups table above is copied to `REVIEW.md`. Script pre-check: pass.

## For the next stage
- `data/manifest.yaml` lists 6 docs; stage 04 must produce >= 1 chunk per entry with these exact groups.
- If the reviewer changes a label: edit `data/labels.yaml`, re-run `build_manifest.py`, then stages 04-05.
