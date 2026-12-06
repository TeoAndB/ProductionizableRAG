# Project governance: Nordic energy internal AI assistant (Case Scenario C)

Living document. It is updated every time the technical lead gives a new instruction, and it records how
project governance is shown through agentic coding with ICM (Interpretable Context Methodology).

- Owner: Technical Lead / AI-ML Engineer
- Last updated: 2026-12-06
- Plans: [Core AI Service plan](plans/core_ai_service_icm_plan.md) · [Knowledge ingestion plan](plans/knowledge_ingestion_icm_plan.md)

---

## 1. Instruction log (newest first)

Each entry is a direction given by the technical lead. Each one becomes a decision (section 6), a
scope line (section 3) or a stage contract in one of the plans.

| Date | Instruction | Where it landed |
|---|---|---|
| 2026-12-06 | Execute the ingestion plan autonomously as an ICM pipeline (icm-architect, Build mode), scaffold to stage 06, while the tech lead is away (~3 h). Decide defaults and write each down. Branch `ingestion-run`, one commit per passed stage, never push. Stop and write `BLOCKED.md` after 3 failed attempts; never weaken a check. Person checks (03, 06) become `provisional: awaiting human review` + `REVIEW.md`. CPU fallback if the GPU toolkit fails. Keep RAM in check; never prune foreign Docker volumes. `project_governance.md` stays at the repo root. | `knowledge-assistant/`, D12-D16, `knowledge-assistant/RUN_SUMMARY.md` |
| 2026-12-06 | `project_governance.md` stays at the repo root (not moved into `knowledge-assistant/`); the workspace links to it as `../project_governance.md`. | D14 |
| 2026-12-05 | Plan only, do not implement. Write one ICM plan for the Core AI Service and one for ingesting `knowledge_docs` into PostgreSQL. Take inspiration from `production-agentic-rag-course`. | `plans/` |
| 2026-12-05 | No Azure subscription. Build locally and do not use Azure services. Azure is described only as the target-state mapping. | D1, `_shared/azure-mapping.md` (planned) |
| 2026-12-05 | Use ICM for the agentic coding. | Section 7, both plans |
| 2026-12-05 | No LLM API keys. Host the LLM locally. A trusted free online API is acceptable as an extra. | D3, D4 |
| 2026-12-05 | Containerize the project as a **Core AI Service**. | D2 |
| 2026-12-05 | PostgreSQL + pgvector as the vector store, containerized. | D5 |
| 2026-12-05 | Swagger UI where questions can be asked about a topic. | Core plan, stage 05 |
| 2026-12-05 | Team: a data integrations platform engineer (sources → golden-source PostgreSQL) and an infrastructure engineer (AD roles). | Section 4 |
| 2026-12-05 | Seed the database with example data from the financial trading & investments domain. | Ingestion plan, stage 03 |
| 2026-12-05 | Stack: FastAPI + uvicorn, Pydantic, LangGraph, LiteLLM (routing/proxy for local models, retry + fallback), Langfuse (tracing + evals), Pytest, Poetry. | D6–D10 |
| 2026-12-05 | Plan how to host and containerize a local model behind an endpoint, with retry and fallback. | Core plan, stage 02 |
| 2026-12-05 | Trace answer time, retrieval time, model-call time and which model was called. | Core plan, stage 06 |

---

## 2. Context and constraints

**Business goals (from the case):** answer questions from internal content and operational data, give
traceable and cited answers, respect access boundaries, and stay secure, cost-efficient and maintainable.

**Constraints of this deliverable:**

| Constraint | Consequence |
|---|---|
| No Azure subscription | Everything runs in Docker Compose on a laptop. Each local component maps 1:1 to an Azure service (section 8). |
| No paid LLM API keys | Local models via Ollama behind a LiteLLM proxy. An optional free-tier cloud model is only the last fallback. |
| Laptop: 7.5 GB RAM, 4 GB VRAM (RTX 3050) | Small models only (≤ 3B params, 4-bit). Langfuse runs on Langfuse Cloud (free tier, EU region), not self-hosted. No OpenSearch or Airflow. |
| Client deadline | The tech lead delegates source integration and identity work (section 4) and builds the Core AI Service vertical slice personally. |

---

## 3. Scope

**In scope (this deliverable, built by the tech lead with agentic coding):**
- A containerized **Core AI Service**: FastAPI, a Swagger `/docs` page and `POST /api/v1/ask`.
- PostgreSQL + pgvector in a container, populated once from local example documents (trading & investments).
- Hybrid retrieval (vector + PostgreSQL full-text) with an **access-group filter** that stands in for role-based access.
- LangGraph flow: guardrail → retrieve → grade → (rewrite) → generate with citations.
- LiteLLM proxy in front of local Ollama models, with retries, timeouts and a fallback chain.
- Langfuse tracing (end-to-end latency, retrieval latency, LLM latency, model used) and Langfuse dataset evals.
- Pytest suite, Poetry dependency management, CI pipeline definition.

**Out of scope here (owned by team members in a real project, see section 4):**
- Connectors for Confluence, SharePoint, Word and file shares, plus incremental sync.
- Microsoft Entra ID (formerly Azure AD) app registrations, group design and token validation in production.
- Operational data from Azure SQL / Data Lake. Planned as a phase-3 tool (read-only SQL views behind a LangGraph tool).

---

## 4. Team and responsibilities

As technical lead I cannot do everything myself before the client deadline. In a real project I would
first gather the team:

| Role | Responsibility | Key deliverable |
|---|---|---|
| **Technical Lead / AI-ML Engineer** (me) | Architecture, Core AI Service, LLM orchestration, evals, quality gates, stakeholder reporting | Running Core AI Service, architecture document, eval report |
| **Data Integrations Platform Engineer** | Collect every source (PDFs, Word, Confluence, SharePoint) into a **golden-source database in PostgreSQL**, with metadata: owner, department, sensitivity, access groups, version and hash | Ingestion connectors and golden-source tables that follow the shared schema |
| **Infrastructure Engineer** | Entra ID (AD) roles and groups, the mapping from groups to document access groups, network isolation, secrets (Key Vault), environments | Group → access-group mapping and identity integration for the service |

*Suggested additions (not part of the original instruction, flagged for decision):* a business Product
Owner from the client to prioritise use cases and accept results, and the client's DPO / security
officer to sign off on GDPR (data classification, retention of prompts and traces).

**Why a golden source in PostgreSQL with pgvector and no separate vector database:** at this scale
PostgreSQL with pgvector easily handles 10,000 documents. Even if those documents split into
100,000–500,000 text chunks, pgvector with an HNSW index stays fast and runs comfortably on a modest
database instance. One database also means one backup and one security model, and metadata (access
groups, departments) lives in the same row as the vector. Access filtering is then a plain SQL `WHERE`
clause, not a sync problem between two stores.

**Interfaces between team members:**
- The data engineer writes into the `documents` / `chunks` tables defined in `_shared/db-schema.md`.
  That schema is the contract, and the tech lead owns changes to it.
- The infrastructure engineer delivers the group claim names. The service only needs a list of groups
  per request, which `_shared/access-model.md` maps to `access_groups`.

---

## 5. Phases, milestones, deliverables, success criteria (Part 2 answer)

| Phase | Duration (indicative) | Milestone | Deliverables | Success criteria |
|---|---|---|---|---|
| **0. Discovery & mobilisation** | 1–2 weeks | M0: scope signed | Use-case list, source inventory, data classification, team & RACI, risk register, architecture draft | Client PO and DPO approve scope. Top 3 user questions per department collected as the first golden set. |
| **1. Foundation** | 2 weeks | M1: platform ready | Environments (dev/test/prod), IaC, CI/CD, PostgreSQL + pgvector, model gateway (LiteLLM), Langfuse, identity groups | Pipeline deploys to dev automatically. Health checks are green. Secrets are only in the vault. |
| **2. Ingestion MVP** | 2–3 weeks | M2: golden source populated | Connectors for the first 2 sources, chunking + embedding pipeline, access labels per document | 100% of in-scope docs have an owner and access groups. Re-runs are idempotent (no duplicates). |
| **3. Core AI Service MVP** | 3 weeks | M3: pilot-ready assistant | `/ask` API + UI, citations, access filtering, tracing, evals | Retrieval hit@5 ≥ 0.8 and citation faithfulness ≥ 0.9 on the golden set. **0 access leaks** in the access test suite. p95 latency within the agreed target. |
| **4. Pilot** | 3–4 weeks | M4: go / no-go | Pilot with 1–2 departments, feedback loop (thumbs up/down to Langfuse), cost report | ≥ 70% positive feedback. Cost per answer within budget. No P1 security findings. |
| **5. Scale & operate** | ongoing | M5: production | More sources, operational-data tool (Azure SQL), runbooks, on-call, model update process | SLOs met. A monthly eval regression report exists. Content owners are onboarded. |

**This local deliverable equals phases 1–3 in miniature.** The two ICM plans are the work breakdown, and
each stage check works as a mini quality gate.

---

## 6. Decision log

| # | Decision | Rationale | Alternatives rejected |
|---|---|---|---|
| D1 | Run locally in Docker Compose, keep an Azure mapping document | No subscription. Containers port directly to Azure Container Apps / AKS. | Azure free trial (risk of cost and a credit card dependency) |
| D2 | One Core AI Service container (FastAPI + uvicorn) | Single deployable unit, simple to operate | Separate microservices per node (too much for an MVP) |
| D3 | Ollama for local models: `qwen2.5:3b-instruct` primary, `llama3.2:3b` and `qwen2.5:1.5b-instruct` fallbacks | Fits in 4 GB VRAM at 4-bit. No keys needed. | 7B+ models (do not fit). vLLM (heavier, GPU-only). |
| D4 | LiteLLM **proxy** as the only model endpoint (OpenAI-compatible), with retries, timeouts and fallbacks configured in one file | One home for routing. Swapping in Azure OpenAI later is a config change, not a code change. | Calling Ollama directly from the code |
| D5 | PostgreSQL 16 + pgvector (HNSW, cosine) + built-in full-text search for hybrid retrieval | See section 4. Hybrid search without OpenSearch. | OpenSearch (course default, too heavy for RAM), a separate vector DB |
| D6 | Embeddings: `nomic-embed-text` (768-d) via the same LiteLLM proxy for both ingestion and queries | Ingestion and queries must use the same model. One place to change it. | sentence-transformers in-process (two code paths) |
| D7 | LangGraph for orchestration | Explicit, testable nodes. Matches the course's agentic RAG. | One linear chain (no grading or rewrite loop) |
| D8 | Langfuse Cloud (free Hobby tier, EU region) for tracing and evals | Self-hosted Langfuse v3 needs about 3 GB RAM extra across 6 containers. The EU region suits GDPR. Only public and synthetic data is traced. | Self-hosting on this laptop |
| D9 | Poetry for dependencies | Lead's instruction. Lockfile gives reproducible builds. | uv (used by the course) |
| D10 | `pypdf` (BSD) for PDF parsing | Light and permissive license | PyMuPDF (AGPL, a license risk for a client), Docling (heavy) |
| D11 | Access control = `access_groups text[]` on every chunk, filtered in SQL with the caller's groups (header in local dev, Entra ID token claim in prod) | Filtering happens before the LLM sees anything, which makes it provable with tests | Filtering after generation (leaks into the prompt) |
| D12 | **CPU host profile** for this run: Ollama on CPU, models pulled limited to `nomic-embed-text` + `qwen2.5:1.5b-instruct`; GPU reservation moved to an optional `infra/compose.gpu.yml` | `nvidia-smi` fails (driver/library version mismatch) and the NVIDIA Container Toolkit is not installed, so a GPU reservation would stop compose from starting. A short model list saves download time, disk and RAM. Switch back documented in `_shared/models.md`. | Blocking the run until the driver is fixed (needs the owner, a reboot and sudo) |
| D13 | Person checks done while the reviewer is away get `check.md` = `provisional: awaiting human review`, never `pass`; what to review goes to `knowledge-assistant/REVIEW.md`. Later stages may proceed on a provisional check. | Keeps the human sign-off on access labels and the golden set honest while not idling for 3 hours. | Writing `pass` (false evidence), stopping at stage 03 |
| D14 | `project_governance.md` stays at the repo root; `knowledge-assistant/AGENTS.md` links to it as `../project_governance.md` | Tech lead's instruction (2026-12-06). Supersedes the plan's "moved here at scaffold time". | Moving or copying it (two homes for one fact) |
| D15 | Compose memory limits (Postgres 512 MB, Ollama 3 GB, LiteLLM 1.5 GB (first set to 1 GB; it idles at ~965 MB and was OOM-killed on the first embed call), ollama-init 256 MB), `OLLAMA_NUM_PARALLEL=1`, `OLLAMA_MAX_LOADED_MODELS=1` | Only ~2.2 GB RAM free with the desktop apps open and swap nearly full. Limits stop one container from starving the laptop. | No limits (risk of OOM-killing the desktop session) |
| D16 | Poetry 2.x installed for the user into its own venv (`~/.local/share/pypoetry/venv`, linked from `~/.local/bin/poetry`); project venv in `knowledge-assistant/.venv` | Poetry was not installed and D9 requires it; this is the official installer's layout without piping a remote script. | `pip install --user` (blocked by PEP 668 on this OS), uv (D9) |
| D17 | Access labels have one human-edited home, `knowledge-assistant/data/labels.yaml`; `data/manifest.yaml` is generated from it (+ computed sha256 and titles) by `_tools/build_manifest.py`, whose `--verify` enforces "every restricted document also lists `compliance`" | The RBAC decision stays a small file a person can read and sign; nothing a person signs is typed twice. A 5th synthetic doc, `compliance-review-2026-h1.md` (`[compliance]` only), tests the compliance-only label. | Hand-editing the manifest (hashes typed by hand), labels in each document's frontmatter (scattered) |

---

## 7. How agentic coding with ICM demonstrates project governance

ICM makes the folder structure the agent architecture: numbered stages, one `CONTEXT.md` contract per
stage, and a check at the end of each stage. Each ICM element maps onto a governance practice:

| Governance practice | ICM element | Evidence you can show |
|---|---|---|
| Work breakdown structure | Numbered stages `pipelines/*/stages/NN_*` | The folder tree itself |
| Specification / work package | Stage `CONTEXT.md` (inputs, process, outputs, check) | Contracts written **before** the code |
| Standards and architecture guardrails | `_shared/` factory (stack, schema, access model, coding standards) | One home per decision. Agents load it every run. |
| Definition of Done / quality gate | `## Check` per stage, result in `check.md` (`pass` / `fail: why`) | A dated pass/fail trail per stage |
| Human approval at risky points | Person checks on access labels, prompts and eval thresholds | Reviewer's name in `check.md` |
| Change control | One git commit / PR per stage: `stage(ingestion/03): …` | Git history mirrors the plan |
| Status reporting | Status = what exists on disk (`output/` + `check.md`) | "Where are we?" is answered by `ls`, not by memory |
| Context and cost control for the AI | Each stage loads < ~8k tokens (contract + named inputs only) | Reproducible, auditable agent sessions |
| Acceptance testing | Langfuse eval run against the golden set | Eval report with scores vs thresholds |

**Operating loop per stage (used for both plans):**
1. Open Claude Code in `knowledge-assistant/` and say: "run the next stage of `<pipeline>`".
2. The agent reads `AGENTS.md` → pipeline `CONTEXT.md` → the stage contract, and loads only the listed inputs.
3. Use plan mode for the stage. Approve the plan, then the agent implements.
4. The agent runs the stage check command and writes `output/report.md` and `check.md`.
5. The tech lead reviews, then commits. If the check fails, the run stops there: fix the stage, don't move on.
   During an autonomous run (reviewer away) the agent commits each passed stage itself, and person checks are
   marked `provisional: awaiting human review` until signed (D13).
6. Add any new instruction to section 1 of this file.

**Where ICM stops:** ICM governs the **build** (sequential, checked agentic coding). The **runtime**
(concurrent user requests) is orchestrated by LangGraph inside the service. This follows ICM's guidance
that high-concurrency serving needs framework code.

---

## 8. Target-state Azure mapping (Part 1 reference)

| Concern | Local (this deliverable) | Azure target |
|---|---|---|
| Ingestion & indexing | Python ingestion CLI, pypdf | Azure Data Factory / Functions + Document Intelligence. Event Grid on SharePoint/Blob changes. |
| Golden source + vectors | PostgreSQL 16 + pgvector | Azure Database for PostgreSQL Flexible Server + pgvector (or Azure AI Search at larger scale) |
| Retrieval & grounding | Hybrid SQL (vector + tsvector, RRF), access-group filter | Same SQL, groups from the Entra ID token |
| LLM orchestration | LangGraph in the Core AI Service | Same, in Azure Container Apps |
| Model gateway | LiteLLM proxy → Ollama | LiteLLM or Azure API Management → Azure OpenAI (EU data zone), with PTU/PAYG fallback |
| Serving & UI | FastAPI + Swagger | Container Apps behind APIM. Teams app or web UI with Entra ID SSO. |
| Monitoring & LLMOps | Langfuse Cloud (EU) | Langfuse self-hosted in the VNet, or Azure AI Foundry evaluations + Application Insights |
| DevOps | Docker Compose, GitHub Actions, Pytest | GitHub Actions / Azure DevOps, Bicep/Terraform, ACR, dev/test/prod environments |
| Identity & secrets | `X-User-Groups` header (dev only), `.env` | Entra ID (OAuth2/OIDC), managed identities, Key Vault |
| Operational data | (phase 3) | Azure SQL read-only views + Data Lake via a LangGraph SQL tool with row-level security |

---

## 9. Risk register

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Access leak (user sees a restricted document) | M | Very high | Filter in SQL before the LLM. Dedicated access tests on every CI run. Access labels approved by a person. |
| Hallucinated or uncited answers | H (small models) | High | Grading node, required citations, refusal when no source passes. Faithfulness eval gate. |
| Laptop resource exhaustion | H | M | Small 4-bit models on GPU. Langfuse in the cloud. 1 uvicorn worker. Compose memory limits. |
| GDPR: personal data in prompts and traces | M | High | Only public or synthetic data in this deliverable. Prod: self-hosted Langfuse, masking, retention policy. |
| Embedding model change silently breaks retrieval | L | High | Model + dimension recorded once in `_shared/models.md`. A change requires a full re-ingest (ingestion stage 05). |
| Free cloud API terms change | M | L | Cloud model is only the last fallback. The service works fully offline. |

---

## 10. Changelog

- 2026-12-06: Autonomous ingestion run on branch `ingestion-run` (not pushed), scaffold + stages 01-06 in about 20 minutes
  of agent time. Checks: 01 pass, 02 pass, 03 provisional, 04 pass, 05 pass, 06 provisional (human review in
  `knowledge-assistant/REVIEW.md`). Loaded 6 documents / 20 chunks into pgvector; 20-item golden set.
  Decisions D12-D17 added. Details: `knowledge-assistant/RUN_SUMMARY.md`.
- 2026-12-05: Document created from the initial instruction set. Both ICM plans written (not implemented).
