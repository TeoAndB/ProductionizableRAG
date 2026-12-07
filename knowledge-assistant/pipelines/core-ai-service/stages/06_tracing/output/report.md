---
stage: core-ai-service/06_tracing
status: signed
check: pass (script); signed off by the tech lead 2026-12-07
date: 2026-12-07
---
# 06_tracing - report

## Plan
- One Langfuse Cloud EU trace per `/ask`: a root span `ask`, a span per graph step, and a generation per model call
  (alias asked for, model that answered, tokens, latency). The D31 design, accepted with tracing kept in this stage.
- Mask restricted content **before** it reaches the SDK. Store the caller only as a salted hash. Keep LiteLLM's
  own Langfuse callback off.
- Tracing never breaks or slows `/ask`: a no-op without keys or salt, background export with a 2 s timeout, and
  every SDK call guarded.
- Check: offline tests with an in-memory exporter, then live traces fetched back from Langfuse, and an outage drill.

## What was built
| File | Purpose |
|---|---|
| `src/rag/service/tracing.py` | `Tracing` (`from_settings`, `request`, `step`, `wrap_chat`, `shutdown`), masking (`mask` hook, per-request scope), `user_id` HMAC |
| `src/rag/service/graph/workflow.py` | `_timed` opens a step span; `Deps.tracing`; chat wrapped once per graph; `ask(..., tracing, caller_id)` returns `trace_id` |
| `src/rag/service/retrieval.py` | `RetrievedChunk.access_groups` (already selected by the SQL); `is_restricted()` (empty counts as restricted) |
| `src/rag/service/auth.py`, `ask.py`, `main.py` | `get_caller_id()`; the response's `trace_id` is the Langfuse trace id; tracing built once at startup and flushed on shutdown |
| `src/rag/common/settings.py`, `.env.example`, `infra/compose.yml`, `Dockerfile` | `LANGFUSE_*`, `TRACE_SALT`, `TRACE_RESTRICTED_CONTENT`, `GIT_SHA` (build argument -> `release`) |
| `infra/litellm/config.yaml` | the comment now says the Langfuse callback stays off (D31) |
| `tests/unit/graph/test_tracing.py` | 11 tests with the real SDK and an in-memory exporter |
| `_tools/check_traces.py` | the stage check |
| `_shared/access-model.md`, `_shared/stack.md` | "What leaves the laptop"; the `langfuse` 5.3 line |

Dependency: `langfuse` 5.3.0 (brings the OpenTelemetry SDK and OTLP exporter), pinned in `poetry.lock`.

## Results
- Live (container, Langfuse Cloud EU), 3 questions: SKAT `documents` in 2.2 s, weather `general_knowledge` in 3.6 s,
  VaR as trading-desk `documents` in 1.7 s. Each trace has every step span with a latency and 3-5 generations
  (`ollama_chat/kb-qwen3-4b`, with input/output tokens). `user_id` is a 16-character hash. Environment is `dev`,
  release `b325cb1-dirty`. Tags are the groups plus `source:<answer_source>`.
- Masking: the restricted trace (28,274 characters, every field of every observation) has no "2.4 million" and
  shows its chunk as `[restricted: ...]`. Public chunk text (SKAT) is kept.
- Outage drill (`LANGFUSE_HOST` unreachable): `/ask` 200, 2.18 s against 2.21 s before. Host restored, tracing on.
- `api` memory 132 MiB of 512 MiB (150 MiB at stage 05). Warm `/ask` time unchanged (2.07 s for the VaR question
  with tracing off).
- Tests: 68 pass in total (11 new).

## Decisions made in this stage
| Decision | Why | Governance ref |
|---|---|---|
| Tracing stays in core 06; the D31 instrumentation is built here, and the dashboard stays in the Langfuse plan | the tech lead's choice, 2026-12-06 | D31 |
| Own spans and generations instead of LangGraph's `CallbackHandler` and LiteLLM's callback | they would export prompts with restricted chunks before we could mask them | D31 |
| Mask at the source (`mask` hook with a per-request scope) instead of `mask_otel_spans` | the hook runs on the request's thread, so it knows which chunks the request saw; export-time masking runs on a worker thread without that context | D31 |
| Derived text (a reply written from restricted chunks) is replaced whole | it cannot be found by search-and-replace | D31 |
| Outside a request, any payload holding `<excerpt` is withheld | fail closed if a future code path traces a prompt | D31 |
| A chunk with no labels counts as restricted | fail closed | none |
| Our own OpenTelemetry `TracerProvider`, not the global one | no global state; tests stay isolated | none |
| Traces are read back through `api.observations.get_many` | SDK v5 has no `api.trace.get`; observations are the real-time read path | none |

## Check
Command: `.venv/bin/python _tools/check_traces.py` -> `check.md` first line: `pass` (attempt 3).
Attempts 1 and 2 failed on the check script itself, not on tracing. Attempt 1 called `api.trace.get`, which SDK v5
does not have. Attempt 2 read snake_case field names, and the container was not recreated because the image was
unchanged. Fixed with the camelCase `.dict()` and `--force-recreate`. The masking rows passed in attempt 2 already.

## For the next stage
- Stage 07 (pytest, ruff, pre-commit; GitHub Actions moved to deployment `04_ci`, D30): `test_tracing.py` needs no
  network, but it imports `test_graph.py` from the same folder (pytest's rootdir import mode).
- Stage 08 (evals) can attach scores to these traces by `trace_id` (returned by `/ask`) in the same Langfuse project.
- Hosted mode: `get_caller_id()` reads `request.state.user_name`, which the hosting login must set.
