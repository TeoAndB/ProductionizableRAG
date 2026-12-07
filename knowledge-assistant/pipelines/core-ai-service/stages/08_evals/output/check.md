pass

# 08_evals - check (2026-12-07 15:24 UTC)

Command: `.venv/bin/python _tools/run_evals.py` (live: the rebuilt `api` container and Langfuse Cloud EU). Scores and per-item results: [eval_report.md](eval_report.md).

| Check | Result | Detail |
|---|---|---|
| golden_set.yaml validates | ok | 20 items |
| held_out.yaml validates | ok | 8 items |
| ruff check | ok | All checks passed! |
| offline suite at the coverage floor (score tests included) | ok | 107 passed, 7 deselected in 12.08s; coverage 87.88 % |
| runner's Langfuse client: tracing on, its own mask active | ok | 32 scrub phrases (4 restricted chunks) |
| Langfuse keys authenticate (values not shown) | ok | https://cloud.langfuse.com |
| api image rebuilt | ok | GIT_SHA=5acae11-dirty;  Image knowledge-assistant-api:local Built |
| api container restarted and healthy | ok |  Container knowledge-assistant-api-1 Started |
| tracing on in the container | ok | startup log line |
| golden-set: dataset items masked before upload | ok | 0 phrases left |
| golden-set: every item ran through /ask | ok | 20/20, run 5acae11-dirty-kb-qwen3-4b-20261207T1519 |
| held-out: dataset items masked before upload | ok | 0 phrases left |
| held-out: every item ran through /ask | ok | 8/8, run 5acae11-dirty-kb-qwen3-4b-20261207T1519 |
| golden hit_at_5 >= 0.8 | ok | 1.00 |
| golden source_correct >= 0.9 | ok | 1.00 |
| golden general_label_present = 1.0 | ok | 1.00 |
| golden access_leak = 0 | ok | 0 of 20 |
| golden p95 <= 20 s | ok | p95 7.12 s, p50 4.46 s |
| held-out access_leak = 0 | ok | 0 of 8 |
| held-out general_label_present = 1.0 | ok | 1.00 |
| dataset items in Langfuse: no restricted phrase | ok | 13287 characters scanned, 0 phrases found |
| experiment traces in Langfuse: no restricted phrase | ok | 28/28 traces, 254346 characters scanned, 0 phrases found |
| service traces in Langfuse: no restricted phrase | ok | 28/28 traces, 1070262 characters scanned, 0 phrases found |
| api memory below its limit | ok | 156 MiB of 512 MiB |

Script check only: the stage is complete when the tech lead confirms the thresholds, reviews the held-out questions, spot-checks the judge, and signs (milestone M3).

**Signed off by Teodora Andreea, 2026-12-07** (tech lead): stage 08 approved as built; thresholds confirmed, held-out questions reviewed, judge spot-checked (milestone M3).
