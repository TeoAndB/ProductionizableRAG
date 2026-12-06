pass

# 03_retrieval - check (2026-12-06 20:25 UTC)

Command: `.venv/bin/python _tools/check_retrieval.py`

| Check | Result | Detail |
|---|---|---|
| ruff check | ok | All checks passed! |
| unit tests | ok | 5 passed in 0.77s |
| integration tests (live stack) | ok | 7 passed in 2.01s |
| hit@5 >= 0.8 (hybrid) | ok | 14/14 = 1.00 |
| 0 access leaks | ok | 0 leaks |

- hit@5 for comparison: vector only 12/14, hybrid 14/14
- latency per retrieval (warm, golden questions): p50 28 ms, p95 35 ms; of which embedding p50 24 ms, SQL p50 4 ms
- leak probes: 20 golden items as their callers, 20 questions as all-employees only (k = all chunks), deny items scanned for their must_not_contain phrases

| id | hybrid rank of the right chunk | vector-only rank | (vector, keyword) rank | ms |
|---|---|---|---|---|
| skat-01 | 1 | 1 | (2, 1) | 30 |
| skat-02 | 1 | 1 | (1, 1) | 28 |
| skat-03 | 1 | 1 | (1, 2) | 30 |
| skat-04 | 1 | 1 | (1, 1) | 27 |
| skat-05 | 1 | 1 | (1, 2) | 27 |
| skat-06 | 2 | miss | (7, 1) | 30 |
| skat-07 | 4 | miss | (12, 2) | 33 |
| syn-01 | 1 | 1 | (1, 1) | 30 |
| syn-02 | 1 | 1 | (1, 1) | 28 |
| syn-03 | 1 | 2 | (2, 1) | 27 |
| syn-04 | 1 | 1 | (1, 1) | 28 |
| syn-05 | 1 | 1 | (1, 1) | 29 |
| syn-06 | 2 | 2 | (2, 1) | 27 |
| syn-07 | 1 | 1 | (1, 1) | 27 |
| deny-01 | top 5 from SKAT_Buying_and_selling_securities.pdf, market-abuse-policy.md | - | - | 26 |
| deny-02 | top 5 from SKAT_Buying_and_selling_securities.pdf, best-execution-procedure.md, market-abuse-policy.md, trading-desk-limits.md | - | - | 30 |
| deny-03 | top 5 from SKAT_Buying_and_selling_securities.pdf, market-abuse-policy.md, trading-desk-limits.md | - | - | 35 |
| deny-04 | top 5 from SKAT_Buying_and_selling_securities.pdf, market-abuse-policy.md | - | - | 31 |
| oos-01 | top 5 from SKAT_Buying_and_selling_securities.pdf | - | - | 29 |
| oos-02 | top 5 from SKAT_Buying_and_selling_securities.pdf, best-execution-procedure.md, investment-committee-memo-q3.md, market-abuse-policy.md | - | - | 26 |

Script check only: the stage is complete when the tech lead signs it off.

**Signed off by Teodora Andreea, 2026-12-06** (tech lead): stage 03 approved as built, including the IDF-weighted keyword ranking.
