# 05_api-swagger - the `/ask` endpoint

One job: expose the answer graph as `POST /api/v1/ask` (and `GET /api/v1/topics`) in the running `api` container,
with the caller's groups read in exactly one place, clear errors, and ready-to-click Swagger examples.

## Inputs
- Working (this run): `pipelines/core-ai-service/stages/04_agent-graph/output/report.md`
- Reference (every run): `../plans/core_ai_service_icm_plan.md` (stage 05, "Answer sources")
- Reference (every run): `_shared/access-model.md` (where groups come from), `_shared/coding-standards.md`
- Reference (every run): `src/rag/service/main.py`, `src/rag/service/graph/__init__.py`, `src/rag/service/retrieval.py`
- Reference (every run): `infra/compose.yml` (the `api` service)

Do NOT load: the ingestion stages, Langfuse (stage 06), the deployment pipeline's work (login, `host.sh`).

## Process
1. If an input is missing or empty, stop and say which.
2. `src/rag/service/auth.py`: `get_caller_groups()`, the only place groups are read. `APP_ENV=dev`: the
   `X-User-Groups` header (default `all-employees`). Any other environment: the header is ignored, and a request
   without a logged-in session gets 401 (deployment stage `01_secure-hosting` adds the session).
3. `src/rag/service/ask.py`: `POST /ask` (`AskRequest` -> `AskResponse`, D27 `answer_source`), `GET /topics`
   (titles the caller may read); at most `ask_max_concurrent` graphs at once, otherwise 503 "busy";
   `LLMUnavailableError` and database outages -> 503; 3 Swagger examples.
4. `create_app()` builds the graph once at startup; tests inject a fake `ask_fn` and `topics_fn`.
5. `tests/api/test_ask.py` (no containers).

## Outputs
- `report.md` -> `output/`
- `check.md` -> `output/`

## Check
Run `.venv/bin/python _tools/check_ask.py`: ruff and API tests; rebuilds and restarts the `api` container; then over
HTTP on `127.0.0.1:8000`: a SKAT question answered from documents with citations; the trading-desk question with the
group answered from its document, and without the group a labelled general answer without the restricted figure; the
weather question a labelled general answer; `/topics` per group matches governance section 11; invalid input -> 422;
the examples and the header documented in OpenAPI; the container stays under its memory limit. Writes `check.md`.
Then the **tech lead signs off** the stage.
