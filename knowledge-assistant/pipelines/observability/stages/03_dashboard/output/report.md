---
stage: observability/03_dashboard
status: signed
check: pass
date: 2026-12-08
---
# 03_dashboard - report

## Plan
- Stages 01-02 of the plan were built in core-ai-service `06_tracing` (D31 accepted with that change); this stage
  only adds the dashboard.
- Make the traces groupable without content: an `answer.<outcome>` event per request, ERROR on 503s (busy
  rejections traced too), WARNING on failed citation checks.
- Spec in `_shared/dashboard.md`; widgets in code (`_tools/dashboard.py`), built through Langfuse's dashboards API.
- Check: run this branch in a temporary container beside the hosted one, ask known questions, and compare the
  dashboard's own queries with what was sent.

## What was built
| File | Purpose |
|---|---|
| `src/rag/service/tracing.py` | `answer.<outcome>` event per trace; `fail()` (root ERROR, `error:<why>` tag); `rejected()` for busy 503s; `validate_citations` WARNING |
| `src/rag/service/ask.py` | a busy 503 calls `tracing.rejected(...)` |
| `tests/unit/graph/test_tracing.py`, `tests/api/test_ask.py` | 7 new tests: events, levels, error outcomes, busy trace, no-op when off |
| `_shared/dashboard.md` | the spec: what each widget counts, how to read it, 4 saved views (by hand), known gaps |
| `_tools/dashboard.py` | the 12 widgets in code; idempotent build of "Assistant operations"; `--dry-run` |
| `_tools/check_dashboard.py` | the stage check |
| `pipelines/observability/` | pipeline and stage contracts |

## Results
- Dashboard **Assistant operations** (12 widgets) in Langfuse Cloud EU, project `knowledge-assistant`:
  https://cloud.langfuse.com/project/cmxdbd92t0dzjad0jdwbgoqf9/dashboards/cmxf3fatp010kad0ef8508obq
- Live run (release `4ba6477-dirty`, environment `dev`): 7 questions sent, the widgets counted 7; outcomes
  documents 3, general_knowledge 2, refused 1, busy 1, all as sent; Errors (503) = 1.
- Latency of this run: request p50 3.7 s, p95 13.8 s (target <= 20 s); step p95: guardrail 7.8 s, retrieve 3.1 s,
  grade 1.9 s, generate 1.9 s, answer_general 1.8 s. All 5 answers from `ollama_chat/kb-qwen3-4b` (no fallback).
- Last 7 days (before this stage): 106 questions, p95 15.3 s, 0 fallbacks, eval scores for 5 releases.
- Tests: 149 pass offline; ruff and mypy clean. A re-run of the builder updates in place (1 dashboard, 12 widgets).

## Decisions made in this stage
| Decision | Why | Governance ref |
|---|---|---|
| The agent builds the dashboard through Langfuse's dashboards API (`unstable` in SDK 5.3) instead of the tech lead by hand | the plan's preferred branch when an API exists; reproducible and checked | D31 |
| Outcome events `answer.<outcome>` and levels added to the traces | grouping by `tags` gives whole arrays (groups + source), and `level` was always DEFAULT, so answer sources and errors could not be charted | D31 (no content: names only) |
| Busy 503s are traced (a root `ask` + `answer.busy`) | the plan's "Errors: 503s (busy, models down)" | D31 |
| The check runs this branch in a temporary container on :8001, never restarting the hosted `api` | the hosted container is the live phone link, managed by the deployer (D30) | D30 |
| Saved views are documented, set up by hand | Langfuse has no API for saved table views | none |
| Live widgets show `dev` + `hosted` only; tokens show every environment | eval runs (`sdk-experiment`) are not usage, but their tokens are real GPU load | none |

## Check
Command: `.venv/bin/python _tools/check_dashboard.py` -> `check.md` first line: `pass` (24/24, attempt 1).
Signed off by the tech lead (Teodora Andreea) on 2026-12-08, after reviewing the dashboard on the laptop.

## For the next stage
The new trace events reach the hosted app only after `langfuse-dashboard` is merged to `main` and the deployer
deploys it; until then hosted traces have no `answer.*` events, so "Answer outcomes" and "Errors" count dev
traffic only. The dashboards API is `unstable`: if a Langfuse update breaks `_tools/dashboard.py`, the spec
still says how to rebuild it by hand.
