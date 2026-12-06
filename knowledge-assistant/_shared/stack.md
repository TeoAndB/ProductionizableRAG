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
| config files | `pyyaml` |
| dev | `pytest`, `ruff`, `mypy` |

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

The exact image digests used in a run are recorded in `pipelines/ingestion/stages/01_infra/output/report.md`.
GPU reservation lives in a separate override, `infra/compose.gpu.yml`, used only when the NVIDIA
Container Toolkit works (see `models.md`, Host profile).

## Host (development laptop)

7.5 GB RAM, RTX 3050 4 GB VRAM, Linux, Docker 28 + Compose v2. Other desktop apps use most of the RAM,
so compose memory limits are mandatory and no other heavy containers run alongside.
