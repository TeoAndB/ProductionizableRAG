# 03_dashboard - "Assistant operations": how the assistant behaves, at a glance

One job: a Langfuse dashboard that shows question volume (dev and hosted), latency of the request and of each
step, answer sources, the model that answered (fallbacks), errors, tokens and the eval scores per release, with
numbers that match what was asked. Design: D31. Branch `langfuse-dashboard`.

## Inputs
- Working (this run): `pipelines/core-ai-service/stages/06_tracing/output/check.md` (traces exist and are masked)
- Reference (every run): `../plans/langfuse_dashboard_icm_plan.md` (sections 1, 3 `03_dashboard`),
  `../project_governance.md` (D31)
- Reference (every run): `src/rag/service/tracing.py`, `src/rag/service/ask.py`, `_shared/access-model.md`
  ("What leaves the laptop"), `_shared/models.md` (the primary model and its fallbacks)

Do NOT load: the ingestion stages, the login and hosting code, `host.sh`, the eval sets.

## Process
1. If an input is missing or empty, stop and say which.
2. What the dashboard groups by must exist on every trace, with no content: an event `answer.<outcome>` per
   request (`documents`, `general_knowledge`, `refused`; at level ERROR `busy`, `models_unavailable`,
   `kb_unavailable`, `error`), the root `ask` ERROR on a 503 (busy rejections are traced too), and the
   `validate_citations` span WARNING when a citation check fails. Tests with the in-memory exporter.
3. `_shared/dashboard.md`: the spec, one home for what each widget counts and how to read it, the saved views
   (by hand: no API) and the known gaps.
4. `_tools/dashboard.py`: the widgets in code (the spec's machine form), built idempotently through Langfuse's
   dashboards API (`unstable` in SDK 5.3) into the dashboard "Assistant operations"; prints its link.
5. The hosted `api` is never restarted by this stage: the new code goes live through the merge to `main` and the
   deployer (deployment `05_cd`).

## Outputs
- `report.md` -> `output/`
- `check.md` -> `output/`

## Check
`.venv/bin/python _tools/check_dashboard.py`: ruff and the unit/API tests; the spec and the builder name the same
widgets; keys present (never printed), EU host, auth. Then this branch's image runs as a temporary container on
127.0.0.1:8001 (dev mode, one answer slot) beside the hosted one: 5 known questions (SKAT -> documents; weather
-> general; VaR as `trading-desk` -> documents; VaR as an employee -> general; unsafe -> refused) and 2 at once
(one 503 busy). The dashboard's own widget queries, narrowed to this run's release, count exactly what was sent
(questions, outcomes per `answer_source`, the 503), with every step's p50/p95 and the model of every answer. The
dashboard is built with every widget, every widget's query runs, the temporary container is gone and the hosted
one was not restarted. **Person:** the tech lead opens the dashboard on the laptop and on the phone, checks the
widgets against the spec, saves the 4 views, and signs off.
