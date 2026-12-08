# Knowledge Assistant - entry file

ICM workspace for the Case C internal RAG assistant: local documents go in, a PostgreSQL + pgvector
knowledge base (and later a Core AI Service answering cited questions) comes out. Local only, no Azure, no API keys.

Form: Umbrella (one entry, one shared factory, pipelines under `pipelines/`). Ingestion is complete;
core-ai-service is complete (01-08 signed, milestone M3); deployment (hosting and CI/CD) is being built.

## Where things live

| Folder / file | What it holds |
|---|---|
| [CONTEXT.md](CONTEXT.md) | the pipelines, their order, the shared factory |
| [pipelines/ingestion/](pipelines/ingestion/CONTEXT.md) | run this first: infra, schema, inventory, chunks, load, golden set (complete) |
| [pipelines/core-ai-service/](pipelines/core-ai-service/CONTEXT.md) | the `/ask` service: scaffold, models, retrieval, graph, API, tracing, CI, evals |
| [pipelines/deployment/](pipelines/deployment/CONTEXT.md) | hosting and CI/CD: login, hardening, Tailscale link, GitHub Actions, the laptop deployer |
| [pipelines/observability/](pipelines/observability/CONTEXT.md) | the Langfuse dashboard "Assistant operations" (stage 03; tracing is core stage 06) |
| `_shared/` | factory: stack, schema, models, access model, chunking, standards, Azure mapping, dashboard |
| `_templates/` | blank starters (stage report) |
| `_tools/` | `links.py` and the stage check scripts |
| `data/raw/` | verbatim source docs, never edited; `data/manifest.yaml` labels them |
| `infra/` | Docker Compose, LiteLLM config, DB init SQL |
| `src/rag/` | Python package (Poetry): `common/` shared, `ingestion/` CLI, `service/` FastAPI app, `eval/` scoring and masking for the eval runner |
| `eval/` | golden and held-out question sets, the faithfulness judge prompt |
| [../project_governance.md](../project_governance.md) | governance: instruction log, decisions, risks (lives at the repo root) |

## Route by what just happened

| If | Go to | Then stop at |
|---|---|---|
| continuing the build | [deployment](pipelines/deployment/CONTEXT.md) (plan `../plans/secure_hosting_icm_plan.md`) or, on branch `langfuse-dashboard`, [observability](pipelines/observability/CONTEXT.md) (plan `../plans/langfuse_dashboard_icm_plan.md`): first stage without a signed pass | the stage's check |
| a stage's script check passes | show the result to the tech lead and **wait for sign-off** | the sign-off |
| the tech lead signs a stage off | record it in [../project_governance.md](../project_governance.md), commit, then next stage | the commit |
| a `check.md` says `fail` or `BLOCKED.md` exists | that stage; fix, re-run the check | the stage's check |
| asked for status | `pipelines/*/stages/*/output/check.md` | report what exists |
| a new instruction from the tech lead | [../project_governance.md](../project_governance.md) section 1 | the log entry |

## Conventions

- Run every command from this folder (`knowledge-assistant/`). Paths in contracts are relative to it,
  so one path form serves both `## Inputs` and commands (`links.py` resolves root-relative paths).
- `check.md` first line: `pass`, `fail: <why>`, or `provisional: awaiting human review` (person checks
  done by an agent while the reviewer is away; see `REVIEW.md` when it exists).
- Secrets live only in `.env` (gitignored); `.env.example` lists the names.

## The one rule

Nothing moves to the next stage until the last one's check passes.
