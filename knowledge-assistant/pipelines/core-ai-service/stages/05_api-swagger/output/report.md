---
stage: core-ai-service/05_api-swagger
status: signed
check: pass (script); signed off by the tech lead 2026-12-06
date: 2026-12-06
---
# 05_api-swagger - report

## Plan
- `POST /api/v1/ask` and `GET /api/v1/topics` on the stage 04 graph, in the running `api` container.
- Groups read in one place (`get_caller_groups()`), and **closed by default**: outside `APP_ENV=dev` the header is
  ignored and a request without a login gets 401. Deployment stage `01_secure-hosting` (D29) adds the login.
- Protect the laptop's GPU: a cap on graphs running at once.

## What was built
| File | Purpose |
|---|---|
| `src/rag/service/ask.py` | `POST /ask` (`AskRequest` -> `AskResponse`), `GET /topics`; error mapping; 3 Swagger examples |
| `src/rag/service/auth.py` | `get_caller_groups()`: dev = `X-User-Groups` header; otherwise the session's groups or 401 |
| `src/rag/service/retrieval.py` | + `visible_titles(groups)` (same access filter, same module) |
| `src/rag/service/main.py` | compiles the graph once at startup; `create_app(..., ask_fn, topics_fn)` for tests; new API description |
| `src/rag/common/settings.py` | + `ask_max_concurrent` (2), `ask_queue_timeout_s` (30 s) |
| `tests/api/test_ask.py` | 11 tests, fake graph: answer, header groups, **401 outside dev even with the header**, 422 cases, 503 for models / database / busy, slot released after errors, topics, OpenAPI |
| `_tools/check_ask.py` | the stage check (rebuilds the container, then live HTTP) |

`AskRequest{question: 3-1000 chars}` (unknown fields rejected). `AskResponse{answer, answer_source, citations[n,
document_title, source_path, page_start, page_end, snippet], model_used, timings_ms{per step, total}, trace_id}`.

| Status | When |
|---|---|
| 200 | an answer: `documents`, `general_knowledge` (D27 label) or `refused` |
| 401 | outside dev, not logged in |
| 422 | question shorter than 3 or longer than 1000 characters, unknown field, missing body |
| 503 | models unavailable, database unavailable, or more than 2 questions running and a third waited 30 s |
| 500 | anything unexpected: a generic message, details only in the server log |

## Results (live, 2026-12-06 21:15 UTC; container rebuilt with LangGraph)
- Check **pass, 12/12**.
- SKAT tax question -> `documents`, cites the SKAT PDF (2.7 s). Trading-desk VaR question with the group ->
  `documents`, "EUR 2.4 million [1]" (2.1 s); without the group -> labelled general answer, no citations, no figure
  (4.7 s). Weather -> labelled general answer (4.3 s).
- `/topics`: 2 documents for all-employees, 4 with trading-desk, 3 with investment-committee, 6 with compliance:
  the governance section 11 table. (The first run failed because the check script expected 3 for trading-desk; the
  API was right, the expectation was fixed.)
- The `api` container uses **150 MiB of its 512 MiB** with LangGraph loaded and the graph compiled.
- Tests: 57 pass (46 before + 11). Ruff clean.
- Swagger: `http://127.0.0.1:8000/docs` on the laptop, with the 3 examples and the `X-User-Groups` field.

## Decisions made in this stage
| Decision | Why | Governance ref |
|---|---|---|
| No `top_k` in the request (the plan had 1-20) | the 4096-token context holds about 5 chunks; 20 would overflow the grading prompt, and a large value is an easy way to overload the GPU | plan stage 05 (deviation) |
| Outside dev, the groups header is ignored and no login = 401 | closed by default: a mistake in deployment cannot expose every group's documents | D29 |
| At most 2 graphs at once, a third waits up to 30 s, then 503 "busy" | the GPU answers one model call at a time; queuing without limit would let one person tie up the laptop | D29 |
| `timings_ms` per step instead of the plan's `{retrieval, generation, total}` | more useful and a superset; stage 06 traces the same steps | none |
| Citations carry `page_start`/`page_end` instead of one `page` | chunks can span pages | none |
| The graph is compiled once at startup | building it per request would add latency for nothing | none |

## Check
Command: `.venv/bin/python _tools/check_ask.py` -> `check.md` first line `pass` (12/12).

## For the next stage
- Deployment stage `01_secure-hosting` (D29): set `request.state.user_groups` from the login session, set
  `APP_ENV` to something other than `dev` in hosted mode, turn off `/docs` there, put a chat page in front.
- Core stage 06 (tracing) can use `trace_id` and `timings_ms`.
