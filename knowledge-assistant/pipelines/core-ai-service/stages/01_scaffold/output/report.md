---
stage: core-ai-service/01_scaffold
status: signed
check: pass (script); signed off by the tech lead 2026-12-06
date: 2026-12-06
---
# 01_scaffold - report

## Plan
- Add `fastapi`, `uvicorn[standard]` and `httpx` to the main dependencies. LangGraph, Langfuse and the rest of the
  plan's list come with the stages that use them, so the image and the lock file only grow when needed.
- `src/rag/service/main.py`: `create_app()` + lifespan (shared engine from `rag.common.db`, disposed on shutdown);
  module-level `app` for uvicorn. Settings stay in `rag.common.settings` (one home); add `app_env` and
  `app_version`.
- `src/rag/service/health.py`: `/api/v1/health/live` (no dependencies, used by the container healthcheck) and
  `/api/v1/health` (database + pgvector version, LiteLLM `/health/liveliness`, 3 s timeout each; 503 if any fails).
- `Dockerfile` (multi-stage, Poetry 2.5.2 like the host, `--only main --no-root`, non-root uid 10001, 1 worker)
  and `.dockerignore`.
- Compose service `api`: secrets passed by name from `.env` (not the whole file), `POSTGRES_HOST=postgres`,
  `LITELLM_BASE_URL=http://litellm:4000`, 512 MB limit, `127.0.0.1:8000`.
- Check: `_tools/check_api_up.py` (ruff, pytest `tests/api`, build + health + Swagger + container hardening +
  a LiteLLM-down drill), writing `check.md`.

## What was built
| File | Purpose |
|---|---|
| `src/rag/service/main.py` | `create_app(settings, health_checks)` factory + lifespan (engine opened at start, disposed at stop); `app` for uvicorn |
| `src/rag/service/health.py` | `GET /api/v1/health/live` (liveness) and `GET /api/v1/health` (readiness: database + pgvector, LiteLLM); Pydantic response models; 503 with a readable detail when a dependency is down |
| `src/rag/common/settings.py` | + `app_env` (`dev` = header groups allowed later, D21/D23), `app_version`, `health_timeout_s` |
| `src/rag/common/db.py` | engine gets `connect_timeout=5`, so a down database fails fast instead of hanging a health check |
| `tests/api/test_health.py` | 4 tests with fake checks: liveness without dependencies, 200 when all ok, 503 + detail on failure, OpenAPI routes and version |
| `Dockerfile`, `.dockerignore` | multi-stage image: Poetry 2.5.2 builder, `python:3.12-slim` final, non-root `app` (uid 10001), 1 worker; context excludes `.env`, data, docs |
| `infra/compose.yml` | service `api`: `depends_on` healthy postgres + litellm, env by name, `127.0.0.1:8000`, 512 MB, healthcheck on `/health/live` |
| `.env.example` (+ local `.env`) | `APP_ENV=dev` |
| `pyproject.toml`, `poetry.lock` | + fastapi 0.165.2, uvicorn 0.55.0 (standard), httpx 0.29.0; ruff skips the vendored `_tools/links.py` |
| `_tools/check_api_up.py` | the stage check (below) |
| `pipelines/core-ai-service/CONTEXT.md`, `stages/01_scaffold/CONTEXT.md` | the pipeline catalog and this stage's contract |

## Results
- Check passed on the **first attempt** (`.venv/bin/python _tools/check_api_up.py`, 2026-12-06 19:50 UTC).
- Image `knowledge-assistant-api:local`: **211 MiB**; build + start **48 s** (first build, cold cache); container
  healthy **11 s** after start.
- Memory: the API idles at **80 MiB** of its 512 MiB limit.
- `/api/v1/health`: **123 ms** (database + pgvector 0.8.7 in 26 ms, LiteLLM in 73 ms).
- Drill: with LiteLLM stopped, `/api/v1/health` answered **503 in 24 ms** with `litellm: ConnectError`; after
  `compose start litellm` it was healthy again in 32 s and `/health` returned 200.
- Image contents: only `/app/.venv` and `/app/src`; no `.env`; user `app`. Inside the container
  `POSTGRES_HOST=postgres`, `LITELLM_BASE_URL=http://litellm:4000`, `APP_ENV=dev`.
- Tests: 10 pass (6 ingestion unit + 4 API). One warning from Starlette: it is deprecating `httpx` inside its
  `TestClient`. Harmless now; revisit in stage 07 (tests and CI).
- Links: 38 files, 0 broken.

## Decisions made in this stage
| Decision | Why | Governance ref |
|---|---|---|
| Each stage adds only the dependencies it uses (fastapi, uvicorn, httpx now; LangGraph in 04, Langfuse in 06) instead of the plan's full list in stage 01 | smaller image and lock diffs that can be reviewed per stage | none (stage-level) |
| Two health endpoints: `/health/live` (container healthcheck, no dependencies) and `/health` (readiness, all dependencies) | a LiteLLM restart must not mark the API container unhealthy; maps to liveness/readiness probes on Container Apps | none |
| Settings extended in `rag.common.settings` instead of a new `service/config.py` | one home for connection details, shared with ingestion | none |
| Compose passes the service only the variables it needs, by name | least privilege: the container does not see `OLLAMA_PULL_MODELS` or anything added to `.env` later | none |
| Check script in Python (`check_api_up.py`) instead of the plan's `check_api_up.sh` | same style as every other `_tools/` check; writes `check.md` | none |
| The image still contains the ingestion libraries (pypdf, python-docx, typer): one shared main dependency set | about 10 MiB; splitting into a Poetry group is not worth it yet | none |

## Check
Command: `.venv/bin/python _tools/check_api_up.py` -> `check.md` first line: `pass` (12/12 checks, attempt 1).
The script uses the GPU compose override because Docker has the `nvidia` runtime (D24).

## For the next stage
- `create_app()` accepts fake settings and checks, so later API tests need no containers.
- Model routing (02) adds the chat aliases to `infra/litellm/config.yaml` and `src/rag/common/llm.py`; the
  readiness check can then add a `models` probe if useful.
- Start the stack with `docker compose -f infra/compose.yml -f infra/compose.gpu.yml --env-file .env up -d`; the
  API is at `http://127.0.0.1:8000/docs`.
