# Core AI Service pipeline - from loaded vectors to a cited, access-filtered `/ask` API

The flow in one line: **scaffold the service -> route models with retry and fallback -> search with the access
filter -> answer with a checked graph -> expose `/ask` in Swagger -> trace it -> test it in CI -> prove it on the
golden set.**

Starts after ingestion is complete (all six checks pass, signed 2026-12-06). Plan of record:
`../plans/core_ai_service_icm_plan.md` (repo root). Runtime orchestration is LangGraph inside the service; ICM
orchestrates the build.

| Stage | Job | Check |
|---|---|---|
| [01_scaffold](stages/01_scaffold/CONTEXT.md) | FastAPI app, settings, health endpoints, Dockerfile, compose `api` | script `_tools/check_api_up.py` |
| [02_model-gateway](stages/02_model-gateway/CONTEXT.md) | LiteLLM chat aliases (D19), retries, fallbacks, app LLM client | script `_tools/check_fallback.py` (fallback drill) |
| [03_retrieval](stages/03_retrieval/CONTEXT.md) | hybrid search (vector + IDF-weighted keywords, RRF) + access filter | script `_tools/check_retrieval.py` (golden hit@5, leak probes) |
| [04_agent-graph](stages/04_agent-graph/CONTEXT.md) | LangGraph steps, prompts, structured outputs, D27 answer sources | script `_tools/check_graph.py` + **person** reviews prompts |
| [05_api-swagger](stages/05_api-swagger/CONTEXT.md) | `/ask`, `/topics`, schemas, Swagger examples; then deployment `01_secure-hosting` (D29) | script `_tools/check_ask.py` |
| [06_tracing](stages/06_tracing/CONTEXT.md) | Langfuse trace per `/ask`, a span per step, masked at the source (D31) | script `_tools/check_traces.py` (live traces, masking, outage drill) |
| [07_tests-ci](stages/07_tests-ci/CONTEXT.md) | pytest suite with a coverage floor, ruff, mypy, pre-commit (GitHub Actions moved to deployment `04_ci`, D30, 2026-12-07) | script `_tools/check_tests.py` |
| [08_evals](stages/08_evals/CONTEXT.md) | golden and held-out sets through the live `/ask`, scored, as a masked Langfuse experiment (milestone M3) | script `_tools/run_evals.py` + **person** confirms thresholds, reviews held-out, spot-checks the judge |

A stage's contract (`stages/NN_*/CONTEXT.md`) is written when the stage starts, from the plan's stage section. Paths
are relative to the workspace root (`knowledge-assistant/`), where every command runs.

**Done and signed:** a stage is complete when `output/check.md` starts with `pass` **and** the tech lead has signed it
off. After sign-off the agent records the stage in `../project_governance.md` and commits
`stage(core-ai-service/NN): <summary>` (instruction of 2026-12-06).
