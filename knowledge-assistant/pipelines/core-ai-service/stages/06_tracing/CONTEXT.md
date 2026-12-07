# 06_tracing - one Langfuse trace per question, masked before it leaves the laptop

One job: every `/ask` becomes a Langfuse trace with one span per graph step, the model that actually answered,
tokens and latencies, without restricted document content leaving the laptop and without ever slowing or breaking
`/ask`. Design: D31 (accepted 2026-12-06, tracing stays in this stage). Branch `core-ai-service-tracing-and-evals`.

## Inputs
- Working (this run): `pipelines/core-ai-service/stages/05_api-swagger/output/report.md`
- Reference (every run): `../plans/core_ai_service_icm_plan.md` (stage 06), `../plans/langfuse_dashboard_icm_plan.md`
  (sections 1, 3: `01_langfuse-project` settings and `02_instrumentation`, which this stage builds)
- Reference (every run): `_shared/access-model.md`, `_shared/coding-standards.md`, `_shared/stack.md`
- Reference (every run): `src/rag/service/graph/workflow.py`, `src/rag/service/ask.py`, `src/rag/service/auth.py`,
  `src/rag/service/retrieval.py`, `src/rag/common/settings.py`, `infra/compose.yml` (the `api` service)

Do NOT load: the ingestion stages, the deployment pipeline (login, `host.sh`), stage 07-08 work, the dashboard.

## Process
1. If an input is missing or empty, stop and say which.
2. The tech lead creates the Langfuse Cloud **EU** project `knowledge-assistant` (2FA on, no other members, public
   sharing off) and pastes `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` into `.env`. The agent never asks for the
   keys in chat and never prints them. The agent adds a random `TRACE_SALT` to `.env` if it is missing.
3. Settings and wiring: `.env.example`, `settings.py` (`langfuse_*`, `trace_salt`, `trace_restricted_content=false`,
   `git_sha`), compose `api` passes them by name; `GIT_SHA` is a build argument; the Langfuse SDK is added with
   Poetry and pinned in the lock file.
4. `src/rag/service/tracing.py`: a no-op when keys or salt are missing; otherwise one trace per `/ask`
   (`user_id` = HMAC of the caller with `TRACE_SALT`; tags = groups and `answer_source`; `environment`;
   `release` = `GIT_SHA`), one span per graph step, a generation per model call (alias asked, alias and model that
   answered, tokens, latency, fallbacks). The response's `trace_id` is the Langfuse trace id.
5. **Masking at the source**: a chunk whose groups are not only `all-employees` is written as
   `[restricted: <title>, p.<n>]`; the prompt and answer of any step or request that used one are masked the same
   way. A `mask` backstop on the client replaces any payload that still carries raw `<excerpt>` text from a
   restricted document. LiteLLM's own Langfuse callback stays off.
6. **Outage-safe**: export in the background with a short timeout; a failed export is logged, never raised.
7. Tests (no containers, no network): spans recorded through an in-memory exporter; tracing off without keys.

## Outputs
- `report.md` -> `output/`
- `check.md` -> `output/`

## Check
Run `.venv/bin/python _tools/check_traces.py`: ruff and the unit/API tests; rebuilds and restarts the `api`
container; then live, 3 questions (SKAT from documents; the weather, a general answer; the VaR question as
`trading-desk`, restricted), and fetches the 3 traces through the Langfuse public API: every step span present with
a latency; the generation has the model used and tokens; nowhere in the restricted trace "2.4 million", and its
chunks shown as `[restricted: ...]`; `user_id` is not a login or group name; `environment` and `release` set.
Drill: `LANGFUSE_HOST` pointed at an unreachable address, `/ask` still 200 with at most 1 s added; host restored.
Writes `check.md`. Then the **tech lead signs off** the stage.
