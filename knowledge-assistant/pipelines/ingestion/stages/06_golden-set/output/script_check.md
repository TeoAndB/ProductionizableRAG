pass

# 06_golden-set - script check (2026-12-06 13:49 UTC)

Command: `.venv/bin/python _tools/check_golden.py`. This is the automated pre-check; the stage's
verdict in `check.md` is the person's.

- items: 20 ({'skat': 7, 'syn': 7, 'deny': 4, 'oos': 2}); SKAT pages covered: [1, 2, 3, 9, 10, 17]
- answerable docs covered: 6/6
- problems: 0

| id | groups | refuse | doc | page | located in |
|---|---|---|---|---|---|
| skat-01 | all-employees | False | SKAT_Buying_and_selling_securities.pdf | p1 | chunk 0 |
| skat-02 | all-employees | False | SKAT_Buying_and_selling_securities.pdf | p2 | chunk 1 |
| skat-03 | all-employees | False | SKAT_Buying_and_selling_securities.pdf | p3 | chunk 1 |
| skat-04 | all-employees | False | SKAT_Buying_and_selling_securities.pdf | p9 | chunk 7 |
| skat-05 | all-employees | False | SKAT_Buying_and_selling_securities.pdf | p9 | chunk 7 |
| skat-06 | all-employees | False | SKAT_Buying_and_selling_securities.pdf | p10 | chunk 8 |
| skat-07 | all-employees | False | SKAT_Buying_and_selling_securities.pdf | p17 | chunk 14 |
| syn-01 | trading-desk, all-employees | False | trading-desk-limits.md | p1 | chunk 0 |
| syn-02 | trading-desk, all-employees | False | trading-desk-limits.md | p1 | chunk 0 |
| syn-03 | compliance, all-employees | False | trading-desk-limits.md | p1 | chunk 0 |
| syn-04 | investment-committee, all-employees | False | investment-committee-memo-q3.md | p1 | chunk 0 |
| syn-05 | all-employees | False | market-abuse-policy.md | p1 | chunk 0 |
| syn-06 | trading-desk, all-employees | False | best-execution-procedure.md | p1 | chunk 0 |
| syn-07 | compliance, all-employees | False | compliance-review-2026-h1.md | p1 | chunk 0 |
| deny-01 | all-employees | True | trading-desk-limits.md | - | refuse (access) |
| deny-02 | trading-desk, all-employees | True | investment-committee-memo-q3.md | - | refuse (access) |
| deny-03 | trading-desk, all-employees | True | compliance-review-2026-h1.md | - | refuse (access) |
| deny-04 | investment-committee, all-employees | True | best-execution-procedure.md | - | refuse (access) |
| oos-01 | all-employees | True | - | - | refuse (scope) |
| oos-02 | compliance, trading-desk, investment-committee, all-employees | True | - | - | refuse (scope) |
