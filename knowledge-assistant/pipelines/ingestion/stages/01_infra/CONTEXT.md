# 01_infra - bring up the shared containers

One job: run PostgreSQL + pgvector, Ollama and the LiteLLM proxy locally, with the `embed` alias working.

## Inputs
- Reference (every run): `_shared/stack.md`
- Reference (every run): `_shared/models.md`

Do NOT load: the core-ai-service plan beyond its LiteLLM section, the course repo, later stages.

## Process
1. If an input is missing or empty, stop and say which.
2. Detect the host profile (`models.md`): `nvidia-smi` and `docker run --rm --gpus all ubuntu nvidia-smi`.
   Record the result in the report.
3. Write `infra/compose.yml` (project `knowledge-assistant`):
   - `postgres`: `pgvector/pgvector:pg16`, volume `postgres_data`, healthcheck `pg_isready`,
     mounts `infra/db/init/` into `/docker-entrypoint-initdb.d` (stage 02 fills it).
   - `ollama`: `ollama/ollama`, volume `ollama_models`, `OLLAMA_NUM_PARALLEL=1`, `OLLAMA_MAX_LOADED_MODELS=1`.
   - `ollama-init`: one-shot, pulls `OLLAMA_PULL_MODELS` from `.env`, then exits.
   - `litellm`: `ghcr.io/berriai/litellm:main-stable`, mounts `infra/litellm/config.yaml`, port 4000.
   - Memory limits from `stack.md`. GPU reservation only in `infra/compose.gpu.yml`.
4. Write `infra/litellm/config.yaml` with the `embed` alias only (chat aliases: core-service stage 02).
5. Write `.env.example` (names + placeholders) and a local `.env` (gitignored).
6. Run `docker compose -f infra/compose.yml --env-file .env up -d postgres ollama ollama-init litellm`
   (GPU profile: add `-f infra/compose.gpu.yml` after the first `-f`; see `_shared/models.md`).
7. Create the Poetry project skeleton needed by the check (`pyproject.toml`, `poetry.toml`, `src/rag/`),
   then `poetry install`.

## Outputs
- `report.md` -> `output/` (profile, services, ports, image digests, `docker stats` RAM per container)

## Check
Run `.venv/bin/python _tools/check_infra.py`: `pg_isready` passes, `CREATE EXTENSION vector` works,
LiteLLM `/health` is OK, one `embed` call returns 768 floats. Writes `output/check.md`.
