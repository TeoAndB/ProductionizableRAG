# Knowledge Assistant - the pipelines and the shared factory

Two pipelines share one factory and one Poetry project. They run in order:

| Order | Pipeline | Delivers | Status |
|---|---|---|---|
| 1 | [ingestion](pipelines/ingestion/CONTEXT.md) | running stores, schema, labelled docs, chunks, vectors in Postgres, golden set | built 2026-12-06; 03 and 06 await human review ([REVIEW.md](REVIEW.md)) |
| 2 | core-ai-service | FastAPI `/ask` with cited, access-filtered answers, tracing, evals | planned, not scaffolded (plan: `../plans/core_ai_service_icm_plan.md`) |

Ingestion stage 01 brings up the infrastructure (PostgreSQL + pgvector, Ollama, LiteLLM proxy) that the
core service reuses.

## Factory (stable, every run): `_shared/`

| File | One home for |
|---|---|
| [stack.md](_shared/stack.md) | Python, Poetry, libraries, container images, ports, memory limits |
| [db-schema.md](_shared/db-schema.md) | tables, columns, vector dim, indexes: the data contract |
| [models.md](_shared/models.md) | LiteLLM aliases, Ollama tags, embedding dim, host profile (GPU/CPU) |
| [access-model.md](_shared/access-model.md) | groups, what each may read, how filtering works |
| [chunking.md](_shared/chunking.md) | chunk size, overlap, page tracking, cleaning rules |
| [coding-standards.md](_shared/coding-standards.md) | ruff, typing, Pydantic, secrets, idempotency |
| [azure-mapping.md](_shared/azure-mapping.md) | local component to Azure target |

## Product (new each run)

Each stage's `output/` (`report.md`, `check.md`, artifacts), plus `data/manifest.yaml`,
`eval/golden_set.yaml`, and the code under `src/` and `infra/` the stages write.

Status is whatever exists: a stage is complete when its `output/` holds `report.md` and a `check.md`
whose first line is `pass` (or `provisional: awaiting human review` for a person check not yet signed).
