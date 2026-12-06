pass

# 05_embed-load - check (2026-12-06 13:47 UTC)

Command: `.venv/bin/python _tools/check_load.py`

| Check | Result | Detail |
|---|---|---|
| count(chunks) = 20 JSONL lines | ok | db=20 |
| count(documents) = 6 JSONL docs | ok | db=6 |
| 0 null embeddings, dim 768 | ok | nulls=0 dims=[768] |
| per-doc chunk counts and access_groups match | ok | 6/6 docs |
| second load: counts + document ids unchanged | ok | docs 6->6, chunks 20->20, ids same=True, succeeded runs 1->2, reload 9.2s (succeeded) |
| smoke: 'deadline for SKAT to receive information abou' -> SKAT_Buying_and_selling_securities.pdf in top 3 | ok | SKAT_Buying_and_selling_securities.pdf#1 (0.265), SKAT_Buying_and_selling_securities.pdf#0 (0.302), SKAT_Buying_and_selling_securities.pdf#8 (0.331) |
| smoke: 'What is the daily VaR limit for the Nordic po' -> trading-desk-limits.md in top 3 | ok | trading-desk-limits.md#0 (0.234), compliance-review-2026-h1.md#0 (0.386), investment-committee-memo-q3.md#0 (0.418) |
| smoke: 'How many quotes must a trader collect for lar' -> best-execution-procedure.md in top 3 | ok | best-execution-procedure.md#0 (0.337), trading-desk-limits.md#0 (0.351), market-abuse-policy.md#0 (0.379) |
| access: groups=[all-employees] never returns trading-desk-limits.md | ok | 16 visible hits, top: market-abuse-policy.md, leaked=0 |
| access: all-employees filter exposes only all-employees chunks | ok | visible=16, restricted visible=0 |
