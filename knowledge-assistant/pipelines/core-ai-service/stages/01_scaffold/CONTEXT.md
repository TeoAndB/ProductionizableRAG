# 01_scaffold - the service skeleton: FastAPI app, health, container

One job: a containerized FastAPI service that starts, reports the health of its dependencies, and serves Swagger.
No retrieval, no models, no `/ask` yet.

## Inputs
- Reference (every run): `_shared/stack.md`
- Reference (every run): `_shared/coding-standards.md`
- Reference (every run): `src/rag/common/settings.py`, `src/rag/common/db.py` (reused, not duplicated)
- Reference (once): course `../production-agentic-rag-course/src/main.py` (app factory + lifespan) and its
  `Dockerfile` (multi-stage build)

Do NOT load: the ingestion stages, `eval/`, `data/`, the LangGraph or Langfuse parts of the plan.

## Process
1. If an input is missing or empty, stop and say which.
2. Add only the dependencies this stage uses to `pyproject.toml` (`fastapi`, `uvicorn[standard]`, `httpx`); later
   stages add theirs. Run `poetry lock` and `poetry install`.
3. `src/rag/service/main.py`: `create_app()` factory with a lifespan that opens the shared SQLAlchemy engine;
   `src/rag/service/health.py`: `GET /api/v1/health/live` (process up) and `GET /api/v1/health` (database +
   pgvector, LiteLLM liveliness; 200 when all ok, 503 otherwise, each check with a short timeout).
4. Multi-stage `Dockerfile` (builder installs Poetry and the main dependencies into `/app/.venv`; final
   `python:3.12-slim` runs as a non-root user, 1 uvicorn worker) and `.dockerignore` (no `.env`, no data).
5. `infra/compose.yml`: service `api`, port `127.0.0.1:8000`, `depends_on` healthy `postgres` and `litellm`,
   secrets by `${...}` interpolation from `.env`, memory limit, healthcheck on `/api/v1/health/live`.
6. `tests/api/test_health.py` with faked checks (no containers needed).

## Outputs
- `report.md` -> `output/` (plan first, then what was built, image size, memory, timings)
- `check.md` -> `output/`

## Check
Run `.venv/bin/python _tools/check_api_up.py`: ruff clean, API tests pass, `docker compose up -d --build api`
reaches healthy, `/api/v1/health` = 200 with both checks ok, `/openapi.json` and `/docs` load, the container runs
as non-root with the memory limit and a 127.0.0.1-only port, and stopping LiteLLM turns `/api/v1/health` into a
fast 503 (then LiteLLM is restarted). Writes `check.md`. Then the **tech lead signs off** the stage.
