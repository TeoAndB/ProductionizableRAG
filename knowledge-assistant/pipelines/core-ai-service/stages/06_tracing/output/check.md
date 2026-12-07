pass

# 06_tracing - check (2026-12-07 13:49 UTC)

Command: `.venv/bin/python _tools/check_traces.py` (live: the rebuilt `api` container and Langfuse Cloud EU).

| Check | Result | Detail |
|---|---|---|
| ruff check | ok | All checks passed! |
| unit and API tests (tracing with an in-memory exporter) | ok | 61 passed in 2.52s |
| Langfuse keys and salt in .env (values not shown) | ok | set |
| host is Langfuse Cloud EU | ok | https://cloud.langfuse.com |
| masking on (TRACE_RESTRICTED_CONTENT=false) | ok |  |
| the keys authenticate | ok | auth_check ok |
| api image rebuilt | ok | GIT_SHA=b325cb1-dirty;  Image knowledge-assistant-api:local Built |
| api container restarted and healthy | ok |  Container knowledge-assistant-api-1 Started |
| tracing on in the container | ok | startup log line |
| /ask SKAT -> documents | ok | 200, documents, 2.21 s, trace 3be18b52299c… |
| /ask weather -> general_knowledge | ok | 200, general_knowledge, 3.58 s, trace 001097793451… |
| /ask VaR as trading-desk -> documents | ok | 200, documents, 1.71 s, trace 9a3173e3e96a… |
| trace SKAT: every step span, each with a latency | ok | ask, generate, generate.model, grade, grade.model, guardrail, guardrail.model, retrieve, validate_citations |
| trace SKAT: generations carry model and tokens | ok | 3 generations, models ['ollama_chat/kb-qwen3-4b'] |
| trace SKAT: user_id is a hash | ok | 66dee2… |
| trace SKAT: environment and release set | ok | dev, b325cb1-dirty |
| trace weather: every step span, each with a latency | ok | answer_general, answer_general.model, ask, grade, grade.model, guardrail, guardrail.model, retrieve, rewrite, rewrite.model |
| trace weather: generations carry model and tokens | ok | 5 generations, models ['ollama_chat/kb-qwen3-4b'] |
| trace weather: user_id is a hash | ok | 66dee2… |
| trace weather: environment and release set | ok | dev, b325cb1-dirty |
| trace VaR as trading-desk: every step span, each with a latency | ok | ask, generate, generate.model, grade, grade.model, guardrail, guardrail.model, retrieve, validate_citations |
| trace VaR as trading-desk: generations carry model and tokens | ok | 3 generations, models ['ollama_chat/kb-qwen3-4b'] |
| trace VaR as trading-desk: user_id is a hash | ok | 66dee2… |
| trace VaR as trading-desk: environment and release set | ok | dev, b325cb1-dirty |
| trace VaR as trading-desk: no '2.4 million' anywhere | ok | 28274 characters scanned |
| trace VaR as trading-desk: chunks shown as [restricted: ...] | ok | marker present |
| drill: Langfuse unreachable -> /ask 200, at most 1 s slower | ok | before 2.21 s, during 2.18 s, statuses [200, 200] |
| host restored, tracing on again | ok | https://cloud.langfuse.com |
| api memory below its limit | ok | 132 MiB of 512 MiB |

Script check only: the stage is complete when the tech lead signs it off.

**Signed off by Teodora Andreea, 2026-12-07** (tech lead): stage 06 approved as built.
