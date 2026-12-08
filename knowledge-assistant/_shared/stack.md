# Stack - languages, libraries, images, ports, limits

One home for what the project runs on. Decisions behind it: D1-D11 in `../../project_governance.md`.

## Python

- Python 3.12, managed with **Poetry 2.x** (D9). `poetry.toml` keeps the venv in `knowledge-assistant/.venv`.
- Exact versions are pinned by `poetry.lock`; the ranges below are the intent.

| Use | Library |
|---|---|
| models, validation, settings | `pydantic` 2, `pydantic-settings` 2 |
| database | `sqlalchemy` 2, `psycopg[binary]` 3, `pgvector` (SQLAlchemy `Vector` type) |
| parsing | `pypdf` (BSD, D10), `python-docx` |
| model calls | `openai` SDK pointed at the LiteLLM proxy (OpenAI-compatible), `tenacity` for retry |
| CLI | `typer` |
| API | `fastapi`, `uvicorn[standard]`, `httpx` (core-ai-service stage 01) |
| Answer graph | `langgraph` 1.2 (brings `langchain-core`; core-ai-service stage 04) |
| Tracing | `langfuse` 5.3 (OpenTelemetry-based; core-ai-service stage 06, D31): traces to Langfuse Cloud EU, masked in `src/rag/service/tracing.py`; off without keys |
| config files | `pyyaml` |
| dev | `pytest`, `pytest-cov`, `ruff`, `mypy`, `pre-commit` (core-ai-service stage 07; see `coding-standards.md`) |

Package layout: `src/rag/common/` (settings, db models + session, embeddings client: shared with the
future service), `src/rag/ingestion/` (`cli.py`, `parse.py`, `chunk.py`, `load.py`).
CLI entry point: `ingest = "rag.ingestion.cli:app"`.

## Containers (`infra/compose.yml`, project name `knowledge-assistant`)

| Service | Image | Host port | Memory limit | Volume |
|---|---|---|---|---|
| `postgres` | `pgvector/pgvector:pg16` | 5432 | 512 MB | `postgres_data` |
| `ollama` | `ollama/ollama:latest` | 11434 | 3 GB (CPU profile) | `ollama_models` |
| `ollama-init` | `ollama/ollama:latest` (one-shot pull, exits) | - | 256 MB | `ollama_models` |
| `litellm` | `ghcr.io/berriai/litellm:main-stable` | 4000 | 1.5 GB (idles at ~965 MB) | - |
| `api` | `knowledge-assistant-api:local`, built from `Dockerfile` (core-ai-service stage 01; 211 MiB) | 8000 | 512 MB (idles at ~80 MB) | - |

Hosted mode (`./host.sh`, deployment stages 01-02) adds `infra/compose.hosted.yml`: the `api` runs with
`APP_ENV=hosted`, the `rag_reader` database account, a read-only filesystem, a 16 MB `noexec` `/tmp`, no Linux
capabilities, `no-new-privileges` and at most 128 processes; every service gets `no-new-privileges`. Every host
port stays on `127.0.0.1`; the phone reaches only the `api`, through `tailscale serve` (stage 03).

The exact image digests used in a run are recorded in `pipelines/ingestion/stages/01_infra/output/report.md`.
GPU reservation lives in a separate override, `infra/compose.gpu.yml`, used only when the NVIDIA
Container Toolkit works (see `models.md`, Host profile).

## Host (development laptop)

7.5 GB RAM, RTX 3050 4 GB VRAM, Ubuntu 24.04, Docker Engine 29.10 + Compose v5.8 (from Docker's `noble`
apt repository, D25), NVIDIA Container Toolkit 1.20 (D24). Other desktop apps use most of the RAM,
so compose memory limits are mandatory and no other heavy containers run alongside.

## Inspecting the database (optional, host only)

DBeaver Community (`sudo snap install dbeaver-ce`), a desktop SQL client with PostgreSQL drivers. It runs
on the host, not in compose, so it adds no container RAM. Connect to `localhost:5432` with the database,
user and password from `.env` (`POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`). Only `postgres`
needs to be running: `docker compose -f infra/compose.yml --env-file .env up -d postgres`.
Rejected: pgAdmin 4 (a web app with a heavier install; as a container it would cost about 200 MB RAM).
