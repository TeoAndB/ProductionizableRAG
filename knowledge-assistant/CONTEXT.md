# Knowledge Assistant - the pipelines and the shared factory

Four pipelines share one factory and one Poetry project. They run in order:

| Order | Pipeline | Delivers | Status |
|---|---|---|---|
| 1 | [ingestion](pipelines/ingestion/CONTEXT.md) | running stores, schema, labelled docs, chunks, vectors in Postgres, golden set | complete 2026-12-06: all 6 checks pass (03 and 06 signed by the tech lead) |
| 2 | [core-ai-service](pipelines/core-ai-service/CONTEXT.md) | FastAPI `/ask` with cited, access-filtered answers, tracing, evals | complete 2026-12-07: 01-08 signed by the tech lead (milestone M3) |
| 3 | [deployment](pipelines/deployment/CONTEXT.md) | secure single-user hosting on the laptop (login, hardening, Tailscale, `host.sh`, D29), CI on GitHub and a pull-based deployer (D30); later operations and more users | 01-05 built and checked 2026-12-07, awaiting the tech lead's sign-off (`pipelines/deployment/RUN_SUMMARY.md`) |
| 4 | [observability](pipelines/observability/CONTEXT.md) | the Langfuse dashboard "Assistant operations" (D31); tracing itself is core stage 06 | complete 2026-12-08: 03_dashboard signed by the tech lead |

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
| [dashboard.md](_shared/dashboard.md) | the Langfuse dashboard: what each widget counts and how to read it, saved views |

## Product (new each run)

Each stage's `output/` (`report.md`, `check.md`, artifacts), plus `data/manifest.yaml`,
`eval/golden_set.yaml`, and the code under `src/` and `infra/` the stages write.

Status is whatever exists: a stage is complete when its `output/` holds `report.md` and a `check.md`
whose first line is `pass` (or `provisional: awaiting human review` for a person check not yet signed).
