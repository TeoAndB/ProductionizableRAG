pass

# 03_dashboard - check (2026-12-08 19:29 UTC)

Command: `.venv/bin/python _tools/check_dashboard.py` (live: a temporary `api` container from this branch on port 8001, Langfuse Cloud EU; the hosted container is not touched).

| Check | Result | Detail |
|---|---|---|
| ruff check | ok | All checks passed! |
| unit and API tests (answer events, levels) | ok | 149 passed in 7.73s |
| spec and builder name the same widgets | ok | 12 widgets |
| Langfuse keys and salt in .env (values not shown) | ok | set |
| host is Langfuse Cloud EU | ok | https://cloud.langfuse.com |
| the keys authenticate | ok | auth_check ok |
| this branch's image built (separate tag) | ok | knowledge-assistant-api:dashboard-check, GIT_SHA=4ba6477-dirty |
| temporary container up, tracing on | ok | ka-dashboard-check on :8001, release 4ba6477-dirty |
| /ask SKAT -> documents | ok | 200, documents, 15.17 s |
| /ask weather -> general_knowledge | ok | 200, general_knowledge, 5.15 s |
| /ask VaR as trading-desk -> documents | ok | 200, documents, 3.75 s |
| /ask VaR as an employee -> general_knowledge | ok | 200, general_knowledge, 10.48 s |
| /ask unsafe -> refused | ok | 200, refused, 0.94 s |
| two at once with one slot: one answered, one 503 busy | ok | 200, 503 {'detail': 'busy: too many questions, try again'} |
| widget 'Questions' = questions sent | ok | 7 of 7 |
| widget 'Answer outcomes' = answer_source counts sent | ok | {"answer.documents": 3, "answer.general_knowledge": 2, "answer.busy": 1, "answer.refused": 1} |
| widget 'Errors (503)' counts the busy rejection | ok | 1 |
| widget 'Latency per step' has every step, with p50/p95 | ok | answer_general p95 1804, ask p95 13754, generate p95 1946, grade p95 1890, guardrail p95 7762, retrieve p95 3127, validate_citations p95 1 |
| p95 request latency of this run <= 20 s | ok | p50 3741 ms, p95 13753.999999999996 ms |
| widget 'Model that wrote the answer' covers every answer | ok | {"ollama_chat/kb-qwen3-4b": 5} |
| temporary container and image removed | ok | ka-dashboard-check |
| hosted container not restarted | ok | knowledge-assistant-api-1 |
| dashboard 'Assistant operations' built with every widget | ok | 12 tiles; https://cloud.langfuse.com/project/cmxdbd92t0dzjad0jdwbgoqf9/dashboards/cmxf3fatp010kad0ef8508obq |
| every widget's query runs (last 7 days) | ok | 12 ok |

Script check only. **Person:** open the dashboard on the laptop and on the phone, check the widgets against `_shared/dashboard.md`, save the 4 views listed there, and sign the stage off.
