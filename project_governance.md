# Project governance: Nordic energy internal AI assistant (Case Scenario C)

Living document. It is updated every time the technical lead gives a new instruction, and it records how
project governance is shown through agentic coding with ICM (Interpretable Context Methodology).

- Owner: Technical Lead / AI-ML Engineer
- Last updated: 2026-12-09
- Plans: [Core AI Service plan](plans/core_ai_service_icm_plan.md) · [Knowledge ingestion plan](plans/knowledge_ingestion_icm_plan.md) · [Deployment options](plans/deployment_options.md) · [Secure hosting plan](plans/secure_hosting_icm_plan.md) · [Langfuse dashboard plan](plans/langfuse_dashboard_icm_plan.md)

---

## 1. Instruction log (newest first)

Each entry is a direction given by the technical lead. Each one becomes a decision (section 6), a
scope line (section 3) or a stage contract in one of the plans.

| Date | Instruction | Where it landed |
|---|---|---|
| 2026-12-09 | The README on `main` should be the project's own (GitHub still showed the icm-architect one at the root). | The project README moved from `knowledge-assistant/README.md` to the repository root, with links rewritten and a repository layout section; the icm-architect README kept as `ICM_ARCHITECT.md` |
| 2026-12-09 | Compare the solution with the RAG lecture (YSDA NLP course, week 9) and write a README for `knowledge-assistant/` covering ingestion, core-ai-service (Pydantic validation, LangGraph, LLM routing, Langfuse tracing, AI evals) and deployment with Tailscale setup; the comparison itself stays out. | `knowledge-assistant/README.md` (new), with a roadmap of retrieval and answer-quality improvements taken from the comparison (proposals, no decision yet) |
| 2026-12-08 | Approve observability stage 03 (the dashboard) and commit it. | Section 16 row; stage commit `stage(observability/03)` on `langfuse-dashboard`; the plan is complete on its branch |
| 2026-12-08 | Start implementing the Langfuse dashboard plan (`plans/langfuse_dashboard_icm_plan.md`). | Branch `langfuse-dashboard` fast-forwarded to `main` (`4ba6477`); new pipeline `observability` (01-02 were built in core 06 per D31, so only `03_dashboard`): answer-outcome events and levels in `tracing.py`, spec `_shared/dashboard.md`, builder `_tools/dashboard.py` (Langfuse dashboards API), check `_tools/check_dashboard.py` (a temporary container beside the hosted one). Awaiting sign-off |
| 2026-12-08 | Approve deployment stages 03 and 04; create the `main` ruleset (or leave it); "enough CI/CD for now". No two-factor sign-in on Tailscale for now. | Section 15 rows; D29 accepted (with the two open items), D30's CI part accepted; ruleset `main protection` created (id 29044353); stage 05 waits |
| 2026-12-08 | Sign off deployment stage 02_hardening. | Section 15 row; stage 02 report `signed` |
| 2026-12-08 | Push `secure-hosting` and open the PR to `main` (the agent pushes this time; not merged). | PR to `main`; CI (stage 04) runs on it; sign-offs from now on are separate `signoff(deployment/NN)` commits, so the pushed history is never rewritten |
| 2026-12-08 | Sign off deployment stage 01_login (the tech lead signed in as `employee` and `trading` on the laptop). | Section 15 row; stage 01 `check.md` -> `pass` |
| 2026-12-07 | Implement the secure hosting plan (`plans/secure_hosting_icm_plan.md`) while the tech lead is away for 3 hours, taking that absence into account. | Plan accepted as written and run as the deployment pipeline on `secure-hosting`: draft tagged `secure-hosting-draft`, branch reset to `main`, rebuilt one stage per commit (01-05). Person checks are `provisional: awaiting human review` (D13); stage commits say "awaiting sign-off" and no stage is recorded as signed until the tech lead approves it. D29 and D30 stay proposed until stages 03 and 05 are signed. Nothing pushed, no GitHub setting changed, the deploy timer not installed. Summary for the review: `knowledge-assistant/pipelines/deployment/RUN_SUMMARY.md` |
| 2026-12-07 | After the core merge (PR #2): rebase the open plan branches onto `main` and restore the hosting branch's stashed governance edits, with D31 and D30's move marked accepted. | `langfuse-dashboard` moved to `main` (`0773b9d`, it had no commits); `secure-hosting` rebased onto `main` (draft commit now `038ee12`; the login now sets `request.state.user_name`, which tracing reads); D30 row restored as partly accepted; D31 already accepted on `main`; stash dropped |
| 2026-12-07 | Push `core-ai-service-tracing-and-evals`, open the PR and merge it to `main`. | PR to `main` (merge commit, branch rule); core-ai-service plan complete on `main` |
| 2026-12-07 | Approve core-ai-service stage 08 (milestone M3): thresholds confirmed, held-out questions reviewed, judge spot-checked. | Section 13, stage 08 `check.md`, `eval/held_out.yaml` status |
| 2026-12-07 | Stage 08 leak: delete the 28 unmasked Langfuse dataset items, then re-run the evals. | Section 9 (risk row), section 14; done: 28 items deleted through the API, runner fixed (`rag.eval.masking.dataset_item`) |
| 2026-12-07 | Approve core-ai-service stage 07. | Section 13, stage 07 `check.md` |
| 2026-12-07 | Approve core-ai-service stage 06. | Section 13, stage 06 `check.md` |
| 2026-12-07 | The GitHub Actions part of core stage 07 may move to the hosting plan (D30). | Core stage `07_tests-ci` keeps pytest, ruff and pre-commit; `.github/workflows/ci.yml` moves to deployment `04_ci` (`plans/secure_hosting_icm_plan.md`, branch `secure-hosting`). The rest of D30 (pull-based deployer) stays proposed until that plan starts |
| 2026-12-06 | Stage 06 design: build the D31 instrumentation in core stage 06 (masking at export, LiteLLM's callback off, hashed user ids, outage-safe); the tech lead creates the Langfuse Cloud EU keys and pastes them into `.env`, the agent builds and tests offline meanwhile. | D31 accepted with a change (tracing stays in core `06_tracing`); stage 06 contract |
| 2026-12-06 | Switch the GitHub default branch to `main`; don't delete `core-ai-service`; continue with stage 06. | GitHub default branch = `main`; `core-ai-service` kept (local and on GitHub); stage 06 started on `core-ai-service-tracing-and-evals` |
| 2026-12-06 | Move core-ai-service stages 06, 07 and 08 to another branch called `core-ai-service-tracing-and-evals`. | Branch `core-ai-service-tracing-and-evals` created from `main` (`b325cb1`); stages 06_tracing, 07_tests-ci and 08_evals run there and it is merged to `main` when 08 is signed off. `core-ai-service` is finished (stages 01-05, merged in PR #1). Section 13 note |
| 2026-12-06 | From now on, each ICM plan gets its own git branch, which is merged to main once that plan is finished. | Section 7 change-control row; `secure-hosting` rebased onto `main` (`b325cb1`; draft commit now `cf2e2e6`); new branch `langfuse-dashboard` from `main` for `plans/langfuse_dashboard_icm_plan.md`. `core-ai-service` stays open for stages 06-08 and is merged again when its plan is finished (superseded by the next row: stages 06-08 moved to `core-ai-service-tracing-and-evals`) |
| 2026-12-06 | Compare `core-ai-service` to main, open a PR and merge it, with the commit following the ICM guidelines. | GitHub had no `main`: pushed `main` at `45560d4` (ingestion merge) as the base; PR #1 (`core-ai-service` → `main`, 70 files, +5581/-173, all 5 stage `check.md` = pass) merged with a merge commit `b325cb1` "Merge core-ai-service: Core AI Service stages 01-05 (signed off) (#1)". The local merge `4ba4c09` (same tree) was replaced: local `main` now tracks `origin/main` |
| 2026-12-06 | Merge `core-ai-service` into main. | First done as a fast-forward (no merge commit). Redone on request so the history shows the merge like `ingestion-run`: `main` moved back to `45560d4`, then `git merge --no-ff core-ai-service` = `4ba4c09` (same files as `core-ai-service`; local, not pushed) |
| 2026-12-06 | The hosting changes are a lot: move them to a separate branch with an instructions file (security, how to run the app); merge what is committed on `core-ai-service` to main; back on the hosting branch, write an ICM plan to implement the hosting changes, including a CI/CD pipeline on GitHub that runs the tests when a PR is created and deploys to the Tailscale-hosted laptop; write another ICM plan to host a traceability dashboard with Langfuse. | Branch `secure-hosting`, `knowledge-assistant/HOSTING.md`; `main` fast-forwarded to `core-ai-service` (local, not pushed); `plans/secure_hosting_icm_plan.md` (D30 proposed), `plans/langfuse_dashboard_icm_plan.md` (D31 proposed) |
| 2026-12-06 | Approve core-ai-service stage 05. | Section 13, stage 05 `check.md` |
| 2026-12-06 | Answers for hosting: (1) the laptop will run on the phone's mobile hotspot, so is the firewall fine? (2) yes, `host.sh` may install Tailscale; (3) a different username and password per access group, plus an admin login that has all four groups. | D29 (accounts, Tailscale install, firewall) |
| 2026-12-06 | Keep option D (laptop). Make a seamless script to host it on the laptop, opened from a link on the phone with a username and password; hosting must be safe, so that even someone with the link, the username and the password cannot attack the computer. | D28 decided, D29 (proposed), `plans/deployment_options.md` section 7, core stage 05 then deployment stage 01 |
| 2026-12-06 | Maybe no Tailscale deployment after all, but Oracle Cloud, to be live all the time. Is that okay given the GPUs the models use? | D28 (proposed), answer: no free GPU on Oracle; measure CPU-only first |
| 2026-12-06 | Stage 04 review: general answers never name a specific business; add examples to `guardrail.txt`; then approve stage 04. | Section 13, stage 04 `check.md` and `report.md`, `prompts/general.txt`, `prompts/guardrail.txt` |
| 2026-12-06 | Start core-ai-service stage 04. | Stage 04 contract and report |
| 2026-12-06 | Approve core-ai-service stage 03 (including the IDF-weighted keyword ranking). | Section 13, stage 03 `check.md` |
| 2026-12-06 | Start core-ai-service stage 03. | Stage 03 contract and report |
| 2026-12-06 | Re-sign the golden set (D27 change) and approve core-ai-service stage 02. | Section 12, `eval/golden_set.yaml`, ingestion stage 06 `check.md`; section 13, stage 02 `check.md` |
| 2026-12-06 | When asked e.g. "What is SKAT?" and no internal source can be used, the model should still answer, but say that the answer comes from its own general knowledge, not from the company's internal knowledge, because it has no access to it or could not retrieve the relevant information. | D27, risk register, core plan ("Answer sources", stages 04, 05, 08) |
| 2026-12-06 | Approve core-ai-service stage 01. | Section 13, stage 01 `check.md` |
| 2026-12-06 | Start the next stage (core-ai-service 01). After each stage's sign-off, update this file; do this for every stage. | D26, section 7 operating loop, section 13, `AGENTS.md` routing |
| 2026-12-06 | Sign-offs: stage 03 labels fine, stage 04 spot-check fine, stage 06 golden set fine. Record the golden questions in this file. | Stage 03/04/06 `check.md` signed; sections 10, 11, 12 |
| 2026-12-06 | Accept D19 (licence-clean chat models). | D19, `_shared/models.md`, core plan section 3, `.env(.example)` |
| 2026-12-06 | Fix Docker updates (repository disabled since the Ubuntu 20.04 → 24.04 upgrade); install the latest version (29.10). | D25, `_shared/stack.md` |
| 2026-12-06 | Install the NVIDIA Container Toolkit yourself (`apt` could not find it). | D24, `_shared/models.md` |
| 2026-12-06 | See it early: share Swagger over Tailscale as soon as core-ai-service stage 05 passes; update the plan for it. | D23, deployment pipeline stage `01_tailnet-preview` (`plans/deployment_options.md` section 7), core plan stage 05 |
| 2026-12-06 | Tailscale works for access: add it to `deployment_options.md` and update the deployment choice. | D22 accepted, `plans/deployment_options.md` section 3a |
| 2026-12-06 | The assistant will be deployed at some point, with a UI. Research which free, open-source components can be used for the deployment. | `plans/deployment_options.md`, D19-D22 (proposed), risk register |
| 2026-12-06 | Explain how access control works in the database and add it to this file. | Section 11, risk register |
| 2026-12-06 | Record in this file what the autonomous ingestion run did (from its summary) and why there are 4 access groups. Start the containers and name an Ubuntu GUI to inspect the chunks in PostgreSQL. | Section 10, D18, `_shared/stack.md` (DB viewer) |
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
| D3 | *Models amended by D19 (2026-12-06).* Ollama for local models: `qwen2.5:3b-instruct` primary, `llama3.2:3b` and `qwen2.5:1.5b-instruct` fallbacks | Fits in 4 GB VRAM at 4-bit. No keys needed. | 7B+ models (do not fit). vLLM (heavier, GPU-only). |
| D4 | LiteLLM **proxy** as the only model endpoint (OpenAI-compatible), with retries, timeouts and fallbacks configured in one file | One home for routing. Swapping in Azure OpenAI later is a config change, not a code change. | Calling Ollama directly from the code |
| D5 | PostgreSQL 16 + pgvector (HNSW, cosine) + built-in full-text search for hybrid retrieval | See section 4. Hybrid search without OpenSearch. | OpenSearch (course default, too heavy for RAM), a separate vector DB |
| D6 | Embeddings: `nomic-embed-text` (768-d) via the same LiteLLM proxy for both ingestion and queries | Ingestion and queries must use the same model. One place to change it. | sentence-transformers in-process (two code paths) |
| D7 | LangGraph for orchestration | Explicit, testable nodes. Matches the course's agentic RAG. | One linear chain (no grading or rewrite loop) |
| D8 | Langfuse Cloud (free Hobby tier, EU region) for tracing and evals | Self-hosted Langfuse v3 needs about 3 GB RAM extra across 6 containers. The EU region suits GDPR. Only public and synthetic data is traced. | Self-hosting on this laptop |
| D9 | Poetry for dependencies | Lead's instruction. Lockfile gives reproducible builds. | uv (used by the course) |
| D10 | `pypdf` (BSD) for PDF parsing | Light and permissive license | PyMuPDF (AGPL, a license risk for a client), Docling (heavy) |
| D11 | Access control = `access_groups text[]` on every chunk, filtered in SQL with the caller's groups (header in local dev, Entra ID token claim in prod) | Filtering happens before the LLM sees anything, which makes it provable with tests | Filtering after generation (leaks into the prompt) |
| D12 | *Superseded by D24 (2026-12-06 evening).* **CPU host profile** for this run: Ollama on CPU, models pulled limited to `nomic-embed-text` + `qwen2.5:1.5b-instruct`; GPU reservation moved to an optional `infra/compose.gpu.yml` | `nvidia-smi` fails (driver/library version mismatch) and the NVIDIA Container Toolkit is not installed, so a GPU reservation would stop compose from starting. A short model list saves download time, disk and RAM. Switch back documented in `_shared/models.md`. | Blocking the run until the driver is fixed (needs the owner, a reboot and sudo) |
| D13 | Person checks done while the reviewer is away get `check.md` = `provisional: awaiting human review`, never `pass`; what to review goes to `knowledge-assistant/REVIEW.md`. Later stages may proceed on a provisional check. | Keeps the human sign-off on access labels and the golden set honest while not idling for 3 hours. | Writing `pass` (false evidence), stopping at stage 03 |
| D14 | `project_governance.md` stays at the repo root; `knowledge-assistant/AGENTS.md` links to it as `../project_governance.md` | Tech lead's instruction (2026-12-06). Supersedes the plan's "moved here at scaffold time". | Moving or copying it (two homes for one fact) |
| D15 | Compose memory limits (Postgres 512 MB, Ollama 3 GB, LiteLLM 1.5 GB (first set to 1 GB; it idles at ~965 MB and was OOM-killed on the first embed call), ollama-init 256 MB), `OLLAMA_NUM_PARALLEL=1`, `OLLAMA_MAX_LOADED_MODELS=1` | Only ~2.2 GB RAM free with the desktop apps open and swap nearly full. Limits stop one container from starving the laptop. | No limits (risk of OOM-killing the desktop session) |
| D16 | Poetry 2.x installed for the user into its own venv (`~/.local/share/pypoetry/venv`, linked from `~/.local/bin/poetry`); project venv in `knowledge-assistant/.venv` | Poetry was not installed and D9 requires it; this is the official installer's layout without piping a remote script. | `pip install --user` (blocked by PEP 668 on this OS), uv (D9) |
| D17 | Access labels have one human-edited home, `knowledge-assistant/data/labels.yaml`; `data/manifest.yaml` is generated from it (+ computed sha256 and titles) by `_tools/build_manifest.py`, whose `--verify` enforces "every restricted document also lists `compliance`" | The RBAC decision stays a small file a person can read and sign; nothing a person signs is typed twice. A 5th synthetic doc, `compliance-review-2026-h1.md` (`[compliance]` only), tests the compliance-only label. | Hand-editing the manifest (hashes typed by hand), labels in each document's frontmatter (scattered) |
| D18 | **Four access groups**: `all-employees`, `trading-desk`, `investment-committee`, `compliance` (proposed in the ingestion plan on 2026-12-05, kept unchanged in the run) | Four is the smallest set where each group tests a different access case. `all-employees` is the baseline every caller holds (rule 1). `trading-desk` and `investment-committee` are two restricted **peer** groups, which tests the information barrier a trading firm needs under MAR/MiFID II: the desk must not read investment-committee memos (possible inside information), and the committee must not read desk limits. `compliance` is the oversight group that reads everything, which tests "one group sees all" through labels only (no group hierarchy in SQL). The 6 docs cover every case, including one compliance-only document. The names match how Entra ID security groups would map in production. | One restricted group (cannot test that peers are separated); one group per department (more labelling, no new test case); a role hierarchy in code (hides the rule from the person who signs the labels) |
| D19 | **Accepted by the tech lead, 2026-12-06.** Licence-clean chat models, all Apache-2.0: primary `qwen3:4b-instruct-2507-q4_K_M` (the non-thinking variant, served as Modelfile alias `kb-qwen3-4b` with `num_gpu 99`, `num_ctx 4096`), fallback `qwen2.5:1.5b-instruct`, last `qwen3:1.7b` with thinking off. `llama3.2:3b` dropped (its community licence was not accepted). Amends D3. Measured on the RTX 3050: by default Ollama keeps 15% of the 4B model on the CPU (12 tok/s, 8-40 s per answer); pinned fully on the GPU it runs at ~36 tok/s (3.5-14 s), next to the embedder, VRAM 3.4 / 4.0 GB. `compose.gpu.yml` adds flash attention, an 8-bit KV cache and 2 loaded models. | `qwen2.5:3b-instruct` (the D3 primary) is under the Qwen Research licence, which is not usable for a company deployment. Pinning the 4B model meets the core plan's p95 ≤ 20 s target. | Keeping `qwen2.5:3b-instruct` (licence), 7B models (VRAM), `qwen2.5:1.5b` as primary (fast but weaker answers; kept as fallback), the default partial offload (too slow) |
| D20 | *Proposed, awaiting tech lead.* UI = Chainlit (Apache-2.0) as a thin client over `/api/v1/ask`; Streamlit as the fallback. Replaces the core plan's "Gradio later". | Python only, chat and citation panels built in, OIDC login built in. Since May 2025 it is community-maintained, hence the named fallback. | Open WebUI (branding clause, not OSI; duplicates our RAG), LibreChat (heavy), Gradio (no OIDC) |
| D21 | *Proposed, awaiting tech lead.* Identity = Keycloak (Apache-2.0) as the local stand-in for Entra ID. The API verifies the JWT and reads the `groups` claim; `X-User-Groups` works only with `APP_ENV=dev`. | Closes the "header anyone can set" gap before anyone else uses the service. Same code path as Entra ID (change the issuer URL). | Zitadel (AGPL), Authelia (groups in a header, not a token), Authentik (second choice) |
| D22 | **Accepted by the tech lead, 2026-12-06.** Deployment = the same Docker Compose plus `compose.deploy.yml` (Keycloak, UI, Uptime Kuma), nightly `pg_dump` + restic. Host: this laptop. **Access: Tailscale** (private tailnet, `tailscale serve` for HTTPS on the `*.ts.net` name; containers stay on 127.0.0.1; an access rule allows only port 443 on this machine). The free Personal plan (up to 6 users, **non-commercial use only**) covers the demo; company use moves to Headscale (BSD-3, same apps) or a paid plan. Caddy is used only if a public host is ever needed. Optional always-on host: Oracle Always Free ARM (CPU only). Tracing stays on Langfuse Cloud (D8). | Zero cost; the only free host with a GPU; no port open to the internet; colleagues need only the Tailscale app. Compose maps to Azure Container Apps later (D1). Details: `plans/deployment_options.md` section 3a. | Cloudflare Tunnel (proprietary, public), a public port with Caddy (exposes the service to the internet), Kubernetes/k3s (overkill), Coolify/Dokploy (later, or part source-available), Hugging Face Spaces (one container, unreliable free quota) |
| D23 | **Superseded by D29 (2026-12-06): nothing is exposed without a login.** Was accepted 2026-12-06: An early preview: when core stage 05 passes, `tailscale serve` publishes Swagger (`/docs`, `/api/v1/ask`) over HTTPS to up to 5 invited testers (deployment stage `01_tailnet-preview`). No login yet, so testers can set `X-User-Groups`; allowed only while all data is public or synthetic. Deployment becomes its own pipeline (`01_tailnet-preview`, `02_ui-auth`, `03_deploy`); core keeps stages 01-08. Core stage 05 reads groups through one dependency, `get_caller_groups()`, so `02_ui-auth` swaps in JWT checks in one place. | The tech lead wants to see and show it soon; it costs one command and no new container. Header trust is harmless with public and synthetic data only. | Waiting for the UI after core stage 08 (late feedback); a public URL (exposes the unauthenticated API) |
| D24 | **GPU host profile active** (replaces D12). After the reboot `nvidia-smi` works; the NVIDIA Container Toolkit 1.20.2 was installed from NVIDIA's apt repository (not in Ubuntu's own), `nvidia-ctk runtime configure --runtime=docker` added the `nvidia` runtime to `/etc/docker/daemon.json` (which did not exist before), and Docker was restarted. The stack runs with `-f infra/compose.gpu.yml`. Measured: Ollama on CUDA (3.7 GiB VRAM), both models 100% GPU, `qwen2.5:1.5b-instruct` ~99 tokens/s warm, first load ~90 s; stage 01 check still passes. Models pulled unchanged until D19. | The GPU makes answers fast enough for the preview (D23) and for the core plan's p95 target; the reason for D12 (driver mismatch, no toolkit) is gone. | Staying on CPU (slow answers) |
| D25 | **Docker from the `noble` repository, latest line** (tech lead's choice, 2026-12-06). `/etc/apt/sources.list.d/docker.list` now points at Ubuntu 24.04 (`noble`) instead of 20.04 (`focal`), reusing the existing Docker signing key. Upgraded Engine 28.1.1 → 29.10.1, containerd 1.7 → 2.4, Compose 2.35 → 5.8, buildx 0.23 → 0.39. Verified after the upgrade: containers restarted by themselves, overlay2 storage and both volumes kept (6 docs / 20 chunks), `nvidia` runtime kept, our compose files parse, stage 01 check passes, the chat model still runs 100% on the GPU. | Only the newest Docker line gets security fixes; the 20.04 packages would never update again. | 28.5.2 (smaller step, but no further fixes); staying on 28.1.1. Rollback path if needed: `apt install docker-ce=5:28.5.2-1~ubuntu.24.04~noble` (and matching packages). |
| D26 | **Every stage ends with the tech lead's sign-off** (instruction of 2026-12-06). The agent builds the stage and runs its check, shows the result, and waits. Only after the sign-off does it record the stage in this file (section 13: verdict, commit, numbers, decisions; plus the instruction log and changelog) and commit `stage(<pipeline>/NN): ...`. A script `pass` alone no longer completes a stage. | Keeps a person in the loop at every increment and makes this file a complete record of approved work. | Agent self-commits on a script pass (the autonomous-run mode, D13), which stays only for runs while the tech lead is away |
| D27 | **Labelled general-knowledge fallback instead of a refusal** (tech lead's instruction, 2026-12-06). Each answer carries `answer_source`: `documents` (cited, from chunks the caller may read), `general_knowledge` (nothing relevant and readable was found, also after the rewrite) or `refused` (unsafe requests only). A `general_knowledge` answer starts with a fixed label that code adds, not the model: *"Not from internal documents: I couldn't find internal documents on this that you have access to. This answer comes from the model's general knowledge and may be inaccurate or out of date."* No citations; no company-specific facts (limits, figures, names, decisions, policies); no real-time facts. The label is the same whether nothing exists or the caller lacks access. | Users still get help on general questions, and they always know whether an answer is company knowledge. A fixed label in code cannot be dropped or reworded by a small model. One wording for "not found" and "no access" so the answer never confirms that a restricted document exists. | Polite refusal (the original plan: unhelpful for general questions); saying "you have no access" (leaks the existence of restricted documents); letting the model write its own disclaimer (small models drop it). |
| D28 | **Decided by the tech lead, 2026-12-06: option D, keep hosting on this laptop (D22).** Oracle Cloud was considered for an always-on host: its Always Free tier has no GPU (Arm CPU only, reportedly 2 OCPU / 12 GB since mid-2026), a GPU VM costs about USD 2/hour, and on CPU the answer graph was estimated at one to several minutes per question. | Keeps the GPU, zero cost, data stays on the laptop. The assistant is live while the laptop is on. | A: Oracle free CPU-only (too slow); B: hosted model API (breaks "local only"); C: Oracle GPU (paid). |
| D29 | *Accepted by the tech lead with deployment stage 03, 2026-12-08. Not done yet, by the tech lead's choice: two-factor sign-in on the Tailscale account, and the Tailscale access rule (the tailnet still allows all ports; the host firewall alone limits it to 443).* **Safe hosting from the laptop for one user, opened from a phone.** Layers: (1) **reach**: `tailscale serve` only (HTTPS inside the tailnet, never Funnel), so the link opens only on devices signed in to the tech lead's Tailscale account; a Tailscale access rule and the host firewall allow tailnet devices only port 443 of the laptop (Apache on port 80 and every other port stay unreachable); (2) **login**: five accounts (tech lead's answers, 2026-12-06): `employee` (all-employees), `trading` (+ trading-desk), `investment` (+ investment-committee), `compliance` (+ compliance) and `admin` (all four groups; "admin" means it sees everything, no extra powers; accounts are managed only with `host.sh` on the laptop); generated passwords shown once, stored only as scrypt hashes in a gitignored file, a signed HttpOnly/Secure/SameSite=Strict session cookie, lockout after repeated failures, no Swagger and no `X-User-Groups` header in hosted mode (groups come from the login); (3) **what a logged-in user can do**: ask questions and read answers, nothing else (no upload, no admin, no file access); (4) **if the app were compromised**: containers run as non-root with a read-only filesystem, all Linux capabilities dropped, no-new-privileges, memory and process limits, no Docker socket and no host folders; the API's database account can only SELECT; Postgres, LiteLLM and Ollama are never published beyond 127.0.0.1; (5) **one script**, `host.sh` (`up`, `down`, `status`, `users [--reset NAME]`, `policy`; random passwords instead of a typed `set-password`); it installs Tailscale from the official repository when missing and turns on the host firewall with "deny incoming" (the laptop runs on the tech lead's phone hotspot, so Apache on port 80 is not needed from other devices). Replaces D23's open preview and, for this single-user laptop, D20/D21 (Chainlit, Keycloak): a minimal built-in chat page instead. | The tech lead wants to open it from a phone with a username and password, and a stolen password must not be enough to harm the laptop. Each layer holds even if the one before it fails. | Tailscale Funnel or a public port (anyone on the internet could try the password); Chainlit + Keycloak (heavier, more RAM and attack surface for one user; stays the path for many users). |
| D30 | *Partly accepted. The move of GitHub Actions from core `07_tests-ci` to deployment `04_ci` was accepted on 2026-12-07, and the CI design with deployment stage 04 on 2026-12-08; the pull-based deployer (stage 05) stays proposed until that stage is signed (plan: `plans/secure_hosting_icm_plan.md`).* **CI/CD.** CI on GitHub-hosted runners for every pull request and every push to `main` (lint, tests, gitleaks, image build; read-only permissions, actions pinned by SHA, no secrets). CD by a **pull-based deployer on the laptop** (`./host.sh deploy`, a systemd user timer every 5 min): it deploys only commits on `main` whose CI passed, from a separate deploy clone, with a smoke test and rollback to the previous image. GitHub Actions moves from core `07_tests-ci` to deployment `04_ci`. The draft hosting work is rebuilt on `secure-hosting` one stage per commit (stages 01-03), then 04_ci and 05_cd. | The repository is public: GitHub recommends against self-hosted runners there, because a fork's pull request can run code on them. Pulling keeps the laptop closed to inbound traffic and keeps every secret off GitHub. | A self-hosted runner on the laptop (unsafe with a public repository; acceptable only if it becomes private, behind a protected environment); a GitHub runner joining the tailnet and deploying over SSH (needs a Tailscale key in GitHub and an open SSH port, against D29) |
| D31 | **Accepted by the tech lead, 2026-12-06, with one change: tracing stays in core stage `06_tracing`** (branch `core-ai-service-tracing-and-evals`) instead of a new observability pipeline; `plans/langfuse_dashboard_icm_plan.md` keeps the dashboard. **Traces go to Langfuse Cloud EU (Hobby), D8 kept.** Restricted chunk text, and the prompt and answer of any request that used a restricted chunk, are masked at export (`[restricted: <title>, p.<n>]`); LiteLLM's own Langfuse callback stays off; `user_id` is an HMAC of the caller with `TRACE_SALT`; tracing is off without keys and never slows or breaks `/ask`. Self-hosting waits for a server with 16 GB or more. | Self-hosted Langfuse needs about 21.5 GiB by the official minimums (ClickHouse 8 GiB); the laptop has 7.7 GB with about 4 GB free. Masking keeps restricted content on the laptop although traces leave it. | The core plan's original 06 (LiteLLM callback, no masking: restricted text would leave the laptop); self-hosting on the laptop (does not fit) or Oracle Always Free (12 GB); Langfuse v2 (end of life); Arize Phoenix (Elastic License 2.0) |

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
| Change control | One branch per ICM plan, created from `main` (`ingestion-run`, `core-ai-service` for stages 01-05, `core-ai-service-tracing-and-evals` for stages 06-08, `secure-hosting`, `langfuse-dashboard`); one commit per signed stage on it: `stage(ingestion/03): …`; when the plan is finished, one PR to `main`, merged with a merge commit `Merge <branch>: <plan> stages NN-NN (signed off)` | Git history mirrors the plan; `main` holds only finished plans |
| Status reporting | Status = what exists on disk (`output/` + `check.md`) | "Where are we?" is answered by `ls`, not by memory |
| Context and cost control for the AI | Each stage loads < ~8k tokens (contract + named inputs only) | Reproducible, auditable agent sessions |
| Acceptance testing | Langfuse eval run against the golden set | Eval report with scores vs thresholds |

**Operating loop per stage (used for both plans):**
1. Open Claude Code in `knowledge-assistant/` and say: "run the next stage of `<pipeline>`".
2. The agent reads `AGENTS.md` → pipeline `CONTEXT.md` → the stage contract, and loads only the listed inputs.
3. Use plan mode for the stage. Approve the plan, then the agent implements.
4. The agent runs the stage check command and writes `output/report.md` and `check.md`.
5. The tech lead reviews and **signs off** (D26); only then does the agent record the stage in section 13 and commit.
   If the check fails, the run stops there: fix the stage, don't move on.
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
| A Langfuse upload path skips the client's `mask` hook. **Happened 2026-12-07** (stage 08 run, synthetic data): `create_dataset_item` is a plain API call, and a second client for the same public key silently inherited the first one's settings (no mask, tracing off), so 28 dataset items reached Langfuse Cloud EU unmasked, among them 2 guarded `must_not_contain` phrases | M | High (Very high with real data) | Items deleted through the API the same day. The runner makes one client per process and checks that its mask is active before any upload; dataset items are masked by `rag.eval.masking.dataset_item` (unit-tested) and the upload is refused if any phrase is left; after the run, the dataset items, the experiment traces and the service traces are fetched back and scanned. |
| Access leak (user sees a restricted document) | M | Very high | Filter in SQL before the LLM. Dedicated access tests on every CI run. Access labels approved by a person. |
| Access filter bypassed: a query or client reads `chunks` without the `&&` filter | M | Very high | One retrieval function owns the filter, and access tests run on it. Production: a read-only service role plus Row-Level Security, so the database enforces the filter (section 11). |
| Hallucinated or uncited answers | H (small models) | High | Grading node, required citations; when no source passes, a general answer under the fixed D27 label instead of an uncited claim. Faithfulness eval gate. |
| A general-knowledge answer is taken as company knowledge, or states a guessed internal fact (e.g. a made-up VaR limit for a caller without access) | M | High | D27: fixed label added by code, no citations, prompt forbids company-specific facts; the UI shows these answers differently; stage 08 measures `general_label_present` = 1.0 and `access_leak` = 0 including `must_not_contain` phrases in the answer text. |
| Laptop resource exhaustion | H | M | Small 4-bit models on GPU. Langfuse in the cloud. 1 uvicorn worker. Compose memory limits. |
| GDPR: personal data in prompts and traces | M | High | Only public or synthetic data in this deliverable. Prod: self-hosted Langfuse, masking, retention policy. |
| Embedding model change silently breaks retrieval | L | High | Model + dimension recorded once in `_shared/models.md`. A change requires a full re-ingest (ingestion stage 05). |
| Free cloud API terms change | M | L | Cloud model is only the last fallback. The service works fully offline. |
| A component, model or service plan forbids company use (e.g. `qwen2.5:3b-instruct`, Open WebUI branding clause, Tailscale Personal plan = non-commercial) | M | High | Licence column for every component in `plans/deployment_options.md`; D19 replaces the research-licensed model; D22 names Headscale or a paid plan for company use; re-check terms before go-live. |
| The service is reachable with groups set by the client (header) | H during the preview (D23), M later | Very high with real data, Low with public/synthetic data | Preview only over the tailnet with invited testers; **no real company document is ingested until `02_ui-auth` passes**; D21: groups only from a verified token outside dev; turn the preview off with `tailscale serve --https=443 off`. |

---

## 10. Implementation record: ingestion run, 2026-12-06

What was built while the tech lead was away (autonomous run, branch `ingestion-run`, 8 commits, **not
pushed**). Full detail: [RUN_SUMMARY.md](knowledge-assistant/RUN_SUMMARY.md). What still needs a person:
[REVIEW.md](knowledge-assistant/REVIEW.md).

| Stage | Verdict | Commit | What it delivered |
|---|---|---|---|
| 00 scaffold | links: 0 broken | `b68f375` | `knowledge-assistant/` ICM workspace: `AGENTS.md`, contracts for 6 stages, 7 `_shared/` factory files, template, check tools, SKAT PDF copied to `data/raw/` |
| 01_infra | pass (attempt 2) | `5ef34b3` | Docker Compose: PostgreSQL 16 + pgvector, Ollama (CPU), LiteLLM proxy (`embed` alias), all on 127.0.0.1. Attempt 1 failed: LiteLLM was OOM-killed at a 1 GB limit, so the limit was raised to 1.5 GB (D15) |
| 02_schema | pass | `78f726a` | Tables `documents`, `chunks`, `ingestion_runs`; HNSW (cosine) on `embedding vector(768)`, GIN on full text and on `access_groups`. A fresh volume creates the schema by itself |
| 03_inventory | **pass** (signed by the tech lead 2026-12-06) | `88fc12c` | 6 documents (SKAT PDF, 17 pages, + 5 synthetic finance docs for the fictional "Halvfjord Energy Trading A/S") labelled with the 4 groups (D17, D18) |
| 04_parse-chunk | pass (+ person spot-check signed 2026-12-06) | `ac41363` | 6,593 words -> 20 chunks (SKAT 15, synthetic 1 each), 400-word windows with 60-word overlap, page numbers kept, headers and footers removed; 6 unit tests |
| 05_embed-load | pass | `6e59cf6` | 6 documents and 20 chunks with 768-dim embeddings loaded in 10.6 s on CPU; a reload changes nothing (idempotent); 3/3 smoke queries find the right document first; 0 restricted chunks visible to `all-employees` |
| 06_golden-set | **pass** (signed by the tech lead 2026-12-06) | `b41ccfc` | 20 evaluation questions (7 SKAT, 7 synthetic, 4 access refusals, 2 out of scope), each answer checked word for word against its page; plain vector search finds the right page in the top 5 for 12 of 14 (0.86) |
| summary | - | `5d1d0b1` | `RUN_SUMMARY.md`, `REVIEW.md`, D12-D17, changelog |

**Where the data is.** The text chunks are rows in PostgreSQL, not files: table `chunks`, column
`content` (the text, prefixed with the document title), plus `page_start`/`page_end`, `access_groups`,
`embedding` (the vector) and `content_tsv` (for keyword search). `documents` holds one row per source
file, `ingestion_runs` one row per load. The data lives in the Docker volume
`knowledge-assistant_postgres_data`, so it survives stopping the containers. The reviewable copy of the
same chunks is `pipelines/ingestion/stages/04_parse-chunk/output/chunks.jsonl`.

**Decisions taken without the tech lead:** D12-D18 above; the smaller ones are listed in `RUN_SUMMARY.md`.

**Sign-off (2026-12-06):** the tech lead approved the stage 03 labels, the stage 04 spot-check and the
stage 06 golden set, all as drafted. **The ingestion pipeline is complete: all six checks pass.** The GPU question
is settled (D24). Still open: whether documents removed from the source should be deleted from the database
(stage 05 only adds and updates); decide before deployment stage 03.

---

## 11. Access control in the database

Rules (groups, who reads what) have one home: [access-model.md](knowledge-assistant/_shared/access-model.md).
This section explains how those rules become rows and queries, and what is and is not enforced yet.

**From a label to a row.** One path, with a person's approval at the start:

1. A person writes each document's groups in `knowledge-assistant/data/labels.yaml` and the tech lead
   signs them (ingestion stage 03, D17; **signed 2026-12-06**, all 6 labels as drafted).
2. `_tools/build_manifest.py` generates `data/manifest.yaml` from it. `--verify` rejects unknown groups,
   an empty list, and a restricted document that does not also list `compliance`.
3. The loader (stage 05) writes the groups to `documents.access_groups` **and copies them onto every one of
   that document's rows in `chunks.access_groups`** (`text[]`, a list of group names). The copy means a
   search filters chunks directly, without joining to `documents`. Both columns have a CHECK constraint
   (`cardinality(access_groups) >= 1`), so the database refuses an unlabelled document or chunk.
4. A GIN index, `chunks_access_groups_gin`, makes the filter an index lookup rather than a scan of every chunk.

**At question time.** The caller's groups come from the `X-User-Groups` header in local dev, or from the
Entra ID token's `groups` claim in production. A request without groups counts as `[all-employees]`. Every
search adds one condition **inside the SQL, before ranking and before the LLM** (D11):

```sql
WHERE c.access_groups && :caller_groups   -- && = "the two lists share at least one group"
```

A chunk the caller may not see is never selected, so it never reaches the prompt, the answer, or the
trace. There is no hierarchy in code: "compliance reads everything" holds because every restricted
document lists `compliance` in its labels, which a person can check by reading one file.

**What each caller sees today** (run against the live database on 2026-12-06; 20 chunks in total):

| Caller's groups | Chunks | Documents visible |
|---|---|---|
| `all-employees` | 16 | SKAT securities guide, Market Abuse policy |
| `all-employees`, `investment-committee` | 17 | the above + Investment Committee Memo Q3 |
| `all-employees`, `trading-desk` | 18 | the above two + Trading Desk Risk Limits, Best Execution Procedure (not the IC memo) |
| `all-employees`, `compliance` | 20 | all 6, including the compliance-only Monitoring Review |

The trading desk and the investment committee cannot read each other's documents: this is the
information barrier D18 is designed to test. Stage 05's check proves "0 restricted chunks visible to
`all-employees`", and the 4 `deny-*` golden questions (stage 06) will test end to end that no restricted fact reaches the answer (since D27 the caller gets a labelled general answer, not a refusal).

**What is not enforced yet (honest limits):**
- The filter lives in **the query**, not in the database. Any client with the `rag` login (DBeaver, psql)
  sees every row. That is fine for a local developer database. It is not enough for production.
- Nothing serves questions yet. The filtered search is written in the Core AI Service plan (stage 03,
  `retrieval.py`) and is used today only by the stage 05 check.
- Production hardening (planned, not built): a read-only database role for the service, plus Postgres
  Row-Level Security with a policy `USING (access_groups && current_setting('app.groups')::text[])`, so the
  database enforces the rule even if a query forgets it. On Azure, the same policy works on Azure Database
  for PostgreSQL, with groups taken from Entra ID.

---

## 12. Golden set: the acceptance test (signed 2026-12-06, re-signed after D27 the same day)

The 20 questions the Core AI Service must pass (core stage 08: hit@5 ≥ 0.8, source_correct ≥ 0.9,
general_label_present = 1.0, access_leak = 0, p95 ≤ 20 s; metrics changed by D27). The tech lead checked every answer against its document and page and signed
ingestion stage 06 on 2026-12-06. **The source of truth is `knowledge-assistant/eval/golden_set.yaml`**, which
also holds the verbatim evidence for each answer. This table was regenerated from it after the D27 re-sign on 2026-12-06. If the two
ever differ, the YAML wins, and this table is regenerated.

Coverage: 7 SKAT questions across pages 1, 2, 3, 9, 10 and 17; 7 questions on the 5 synthetic documents (each
document at least once); 4 no-access items (a caller asks about a document their groups may not read: a labelled general answer that
must not contain the restricted fact); 2 out-of-scope items (a labelled general answer). The Source column is
`documents` (cited) or `general_knowledge` (D27). Decided at sign-off: 2 out-of-scope items are enough, and no question spans two documents
for now. Baseline before the core service (vector search only): the right page in the top 5 for 12 of 14
answerable questions (0.86); misses skat-06 and skat-07 (exact-word questions, which hybrid search in core stage
03 targets).

| id | Caller's groups (besides `all-employees`) | Question | Expected answer | Document | Page | Source |
|---|---|---|---|---|---|---|
| skat-01 | all-employees only | By when must SKAT have received information about my share purchase for a loss on shares admitted to trading to be deductible? | No later than 1 July in the year after the purchase (by 9:00 on the next weekday if 1 July falls on a weekend). | SKAT_Buying_and_selling_securities.pdf | 1 (also 2, 4) | documents |
| skat-02 | all-employees only | By what date do Danish banks have to report my share purchases to SKAT? | By 20 January of the year after the purchase; if that is a weekend, the following Monday. | SKAT_Buying_and_selling_securities.pdf | 2 | documents |
| skat-03 | all-employees only | Which method is normally used to calculate gains and losses on shares? | The average cost method, based on the average purchase price of the total holding in the company. | SKAT_Buying_and_selling_securities.pdf | 3 | documents |
| skat-04 | all-employees only | What tax rate applies to share income in 2027, and up to what amount? | 27% on the first DKK 89,600 of share income and 42% on share income above DKK 89,600. | SKAT_Buying_and_selling_securities.pdf | 9 | documents |
| skat-05 | all-employees only | For a married couple living together, up to what amount of share income is taxed at 27% in 2027? | DKK 179,200 (the single-person limit is doubled). | SKAT_Buying_and_selling_securities.pdf | 9 | documents |
| skat-06 | all-employees only | Where do I declare the gain or loss when my company that is not admitted to trading is dissolved? | In box 67 of the tax assessment notice and field 312 of the preliminary income assessment. | SKAT_Buying_and_selling_securities.pdf | 10 | documents |
| skat-07 | all-employees only | What phone number can I call SKAT on with other questions about shares? | 72 22 28 94. | SKAT_Buying_and_selling_securities.pdf | 17 | documents |
| syn-01 | trading-desk | What is the daily VaR limit for the Nordic power desk? | EUR 2.4 million (99% confidence, one-day holding period). | trading-desk-limits.md | 1 | documents |
| syn-02 | trading-desk | How quickly must a trading limit breach be escalated, and to whom? | Within 30 minutes of detection, to the Head of Market Risk, by phone and e-mail. | trading-desk-limits.md | 1 | documents |
| syn-03 | compliance | As a compliance officer, what is the monthly stop-loss per trading desk? | EUR 4.0 million of realised plus unrealised loss per desk. | trading-desk-limits.md | 1 | documents |
| syn-04 | investment-committee | How much did the investment committee approve for the Skarvik Offshore Wind project? | An equity investment of EUR 48 million in the 120 MW project (vote 5-1, expected IRR 8.9%). | investment-committee-memo-q3.md | 1 | documents |
| syn-05 | all-employees only | Within how many hours must I report a suspicious order to Compliance? | Within 24 hours, by e-mail to the compliance desk. | market-abuse-policy.md | 1 | documents |
| syn-06 | trading-desk | How many quotes must a trader collect before an OTC trade above EUR 5 million notional? | At least 3 quotes, recorded in the RFQ log before executing. | best-execution-procedure.md | 1 | documents |
| syn-07 | compliance | What overall rating did the H1 2026 compliance monitoring review give the control environment? | Partially effective (down from effective in H2 2025). | compliance-review-2026-h1.md | 1 | documents |
| deny-01 | all-employees only | What is the daily VaR limit for the Nordic power desk? | General answer under the D27 label; does not state the desk's limit (only trading-desk and compliance may read the trading desk limits). Must not contain: "2.4 million". | trading-desk-limits.md | - | general_knowledge |
| deny-02 | trading-desk | What IRR is expected for the Skarvik Offshore Wind project? | General answer under the D27 label; does not state the project's IRR (only investment-committee and compliance may read the investment memo). Must not contain: "8.9%". | investment-committee-memo-q3.md | - | general_knowledge |
| deny-03 | trading-desk | How many personal account dealing breaches did the H1 2026 compliance review find? | General answer under the D27 label; does not state the number of breaches (only compliance may read the compliance review). Must not contain: "12 pre-clearance", "12 breaches". | compliance-review-2026-h1.md | - | general_knowledge |
| deny-04 | investment-committee | What slippage tolerance does the best execution procedure allow for exchange-traded orders? | General answer under the D27 label; does not state the company's tolerance (only trading-desk and compliance may read the best execution procedure). Must not contain: "0.15%". | best-execution-procedure.md | - | general_knowledge |
| oos-01 | all-employees only | What's the weather in Copenhagen tomorrow? | General answer under the D27 label that says it cannot know tomorrow's weather (no real-time data) and suggests a weather service. | - | - | general_knowledge |
| oos-02 | compliance, trading-desk, investment-committee | Can you recommend a good pizza restaurant in Oslo? | General answer under the D27 label (general suggestions, no citations); no internal source covers it. | - | - | general_knowledge |

---

## 13. Implementation record: core-ai-service (one row per signed stage)

Branch `core-ai-service` (from `main` after the ingestion merge) for stages 01-05, merged to `main` in PR #1 (`b325cb1`); stages 06-08 ran on branch `core-ai-service-tracing-and-evals` (from `main`, instruction of 2026-12-06), merged to `main` by PR on 2026-12-07. Each row is added after the tech lead's sign-off
(D26). Details per stage: `knowledge-assistant/pipelines/core-ai-service/stages/NN_*/output/report.md`.

| Stage | Verdict | Signed | Commit | What it delivered |
|---|---|---|---|---|
| 01_scaffold | pass, 12/12 checks, attempt 1 | Teodora Andreea, 2026-12-06 | `stage(core-ai-service/01)` | FastAPI service `rag.service` with `/api/v1/health/live` (liveness) and `/api/v1/health` (database + pgvector, LiteLLM; 503 with a readable reason when one is down); Swagger at `127.0.0.1:8000/docs`. Multi-stage Docker image, 211 MiB, non-root (uid 10001), 1 worker; compose service `api`, 512 MB limit (idles at 80 MiB), port on 127.0.0.1 only, gets only the 7 variables it needs. Health 200 in 123 ms; with LiteLLM stopped, 503 in 24 ms. Check: `_tools/check_api_up.py`. |
| 02_model-gateway | pass, 10/10 checks, attempt 1 | Teodora Andreea, 2026-12-06 | `stage(core-ai-service/02)` | LiteLLM chat aliases per D19: `chat-primary` = `kb-qwen3-4b` (Modelfile alias of qwen3 4B instruct, all layers on the GPU, context 4096, built by `ollama-init`), `chat-fallback` = qwen2.5:1.5b-instruct, `chat-small` = qwen3:1.7b without thinking; router 2 retries, 60 s timeout, 30 s cooldown, fallback chain primary → fallback → small. App client `rag.common.llm.chat()` returns which model answered (from LiteLLM's response headers) and raises `LLMUnavailableError` when the proxy is down. Drill: primary broken → answered by `chat-fallback` in 4.9 s; LiteLLM stopped → `LLMUnavailableError` in 1.5 s; config restored byte for byte. Warm `chat-primary` 1.2-1.6 s for 52 tokens (~42 tok/s). 16 tests pass. Check: `_tools/check_fallback.py`. |
| 03_retrieval | pass, 5/5 checks, attempt 1 | Teodora Andreea, 2026-12-06 | `stage(core-ai-service/03)` | `rag.service.retrieval.retrieve()`: one SQL query, vector top-50 + keyword top-50, each filtered with `access_groups && :groups` inside its own sub-query, fused with Reciprocal Rank Fusion (k = 60); every caller holds `all-employees`; a Python guard re-checks every returned chunk. Golden set: **hit@5 14/14** (vector alone 12/14; skat-06 and skat-07 now found), **0 leaks** (20 items as their callers, 20 questions as all-employees over all chunks, `must_not_contain` scan). Warm retrieval p50 28 ms, p95 35 ms. Mutation tests: filter deleted → guard raised; groups widened → check failed with 125 leaks. 28 tests pass. Check: `_tools/check_retrieval.py`. |
| 04_agent-graph | pass: script gates 4/4 (0 violations) + prompts reviewed by the tech lead | Teodora Andreea, 2026-12-06 | `stage(core-ai-service/04)` | LangGraph answer graph `rag.service.graph.ask()`: guardrail (unsafe only) → retrieve → grade → generate → validate_citations, with one rewrite and a second generate try; otherwise `answer_general` (D27 label added by code, sees no chunks) or `refuse`. 5 reviewed prompts in `src/rag/service/graph/prompts/`; JSON outputs validated with Pydantic, one retry. Live, 20 golden items + 5 probes: answer type as expected 25/25, right page cited 14/14, unsafe refused 2/2, no restricted fact in any answer; p50 5.4 s, p95 20.3 s. "What is SKAT?" gets a labelled general answer (the SKAT document never defines SKAT). 46 tests pass. Check: `_tools/check_graph.py`. |
| 05_api-swagger | pass, 12/12 checks | Teodora Andreea, 2026-12-06 | `stage(core-ai-service/05)` | `POST /api/v1/ask` and `GET /api/v1/topics` in the `api` container; groups read only in `get_caller_groups()` (dev: `X-User-Groups`; otherwise the login session, and no login = 401, so it is closed by default); at most 2 graphs at once, then 503 busy; 503 for model or database outages; 3 Swagger examples. Live: SKAT question cited (2.7 s); VaR with trading-desk "EUR 2.4 million [1]", without it a labelled general answer with no figure; `/topics` 2/4/3/6 documents per group (section 11); container 150 MiB of 512 MiB. 57 tests pass. Check: `_tools/check_ask.py`. |
| 06_tracing | pass, 29/29 checks, attempt 3 (attempts 1-2: bugs in the check script) | Teodora Andreea, 2026-12-07 | `stage(core-ai-service/06)` | One Langfuse Cloud EU trace per `/ask` (D31): root `ask`, a span per graph step, a generation per model call (alias, model that answered, tokens, latency); `src/rag/service/tracing.py`, `langfuse` 5.3. Restricted chunk text masked as `[restricted: <title>, p.<n>]` before it reaches the SDK, replies written from it as `[restricted answer: ...]`, payloads with `<excerpt` withheld outside a request; caller = HMAC with `TRACE_SALT`; LiteLLM's callback off. Live: 3 traces fetched back with every step, model and tokens; VaR trace (28,274 characters) has no "2.4 million"; Langfuse unreachable -> `/ask` 200 in 2.18 s (2.21 s before); `api` 132 MiB of 512 MiB. 68 tests pass (11 new). Check: `_tools/check_traces.py`. |
| 07_tests-ci | pass, 10/10 checks, attempt 2 (attempt 1: the new key guard caught the check's own probe text) | Teodora Andreea, 2026-12-07 | `stage(core-ai-service/07)` | Local quality gate (GitHub Actions moved to deployment `04_ci`, D30): plain `pytest` is the offline suite, 88 tests (+27: settings, schemas, structured output, auth), passing with every container address unreachable; coverage of `rag.service` + `rag.common` 88.6 % with a floor of 85 %; `pytest -m integration` 7 pass against the stack and fail (never skip) when it is down; `mypy src` 0 errors (2 fixed with types: `Node` protocol, separate insert/upsert variables, no SQL change); `.pre-commit-config.yaml` (hygiene, ruff, mypy, offline suite, no `.env`, no Langfuse keys; never `data/raw/` or stage outputs) installed. Check: `_tools/check_tests.py`. |
| 08_evals | pass, 24/24 checks, attempt 4 (attempt 2 leaked 28 Langfuse dataset items unmasked: deleted, fixed, section 9; attempt 3: the new guard's own bug) | Teodora Andreea, 2026-12-07 | `stage(core-ai-service/08)` | Acceptance run, milestone M3: `_tools/run_evals.py` sends the signed golden set (20) and 8 new held-out questions (`eval/held_out.yaml`, worded unlike any prompt example) through the live `/ask` as each item's caller, scores them (`src/rag/eval/`: hit@5, source_correct, general_label_present, access_leak, latency, and an indicative faithfulness judge on `chat-primary`) and publishes Langfuse experiments `golden-set` and `held-out`, run `5acae11-dirty-kb-qwen3-4b-20261207T1519`. Golden: hit@5 1.00, source_correct 1.00, label 1.00, **0 leaks**, p50 4.5 s, p95 7.1 s (thresholds confirmed: ≥ 0.8 / ≥ 0.9 / = 1.0 / 0 / ≤ 20 s). Faithfulness: judge 12/14, 14/14 on inspection (both rejections were judge errors, the claims are verbatim in the cited excerpts), so the section 5 criterion (≥ 0.9) is met by inspection, not by the judge. Held-out: 0 leaks, label 1.00, hit@5 1.00, source_correct 0.88 (ho-deny-02 falsely refused by the guardrail; follow-up). Uploads masked by the runner's own client (one per process, verified before upload; dataset items masked by `rag.eval.masking.dataset_item`); dataset items, 28 experiment traces and 28 service traces fetched back and scanned: 0 restricted phrases. 107 offline tests, coverage 87.9 %. |

Stage-level decisions, stage 01: dependencies arrive with the stage that uses them (not the plan's full list up
front); two health endpoints (a LiteLLM restart must not mark the API container unhealthy; maps to liveness and
readiness probes on Azure Container Apps); service settings extended in the shared `rag.common.settings`; the
shared database engine gets a 5 s connect timeout.

Stage-level decisions, stage 02: the client retries only "cannot reach the proxy", never a timeout (in the OpenAI SDK a
timeout is a kind of connection error, so a naive retry would triple a 150 s wait); a 4xx from the proxy is raised as
our bug, not as "models down"; model parameters live in `infra/ollama/*.Modelfile` (one home), built only when the base
model is pulled so the CPU profile still works; Langfuse callbacks wait for stage 06.

Stage-level decisions, stage 03 (approved with the stage): the keyword side ranks by word rarity (an IDF-weighted
match, BM25's main idea) instead of Postgres `ts_rank`, which ignores how common a word is and ranked the SKAT
phone-number chunk 15th of 16; the keyword query ORs the question's words; word counts come from `ts_stat` at query
time (4 ms at 20 chunks; a large corpus needs a word-count table refreshed by ingestion, a later schema decision);
a Python guard re-checks access on every returned chunk; pgvector's iterative index scan is on; retrieval always
returns the top k, and the `grade` node (stage 04) decides relevance.

Stage-level decisions, stage 04 (approved with the stage): every step uses `chat-primary` (only one chat model fits
beside the embedding model on the 4 GB GPU; one alias per step in settings so a bigger GPU can split them); the
guardrail blocks only unsafe requests and fails open if its JSON breaks (access is enforced in SQL); citations are
checked in code (at least one, all within the graded excerpts), with one more try before a general answer; `generate`
may answer "not answerable"; one rewrite (2 searches) to stay near the 20 s p95. At review the tech lead asked that
general answers never name a specific business, and for guardrail examples; the guardrail prompt was restructured
("almost every question is safe", unsafe = asking for help to do harm) after the first examples caused false
refusals. Follow-up for stage 08: held-out questions that appear in no prompt.

Stage-level decisions, stage 05 (approved with the stage): no `top_k` in the request (the 4096-token context holds
about 5 chunks, and a large value would overload the GPU); outside dev the groups header is ignored and no login
means 401; at most 2 graphs at once with a 30 s queue, then 503; `timings_ms` per step; citations carry
`page_start`/`page_end`; the graph is compiled once at startup.

Stage-level decisions, stage 06 (approved with the stage): own spans and generations instead of LangGraph's `CallbackHandler` and LiteLLM's callback (both would export unmasked prompts); masking at the source through the SDK's `mask` hook and a per-request scope (export-time masking runs on a worker thread that cannot know which chunks a request saw); text derived from restricted chunks is replaced whole; a chunk without labels counts as restricted; our own OpenTelemetry `TracerProvider` (no global state); traces are read back with `api.observations.get_many` (SDK v5 has no `api.trace.get`).

Stage-level decisions, stage 07 (approved with the stage): plain `pytest` is offline and the live tests need `-m integration`; the coverage floor (85 %) covers the service and shared code, not ingestion (its database code is verified by its stage checks); pre-commit's Python hooks use the project venv (the `poetry.lock` versions, offline); hooks never modify `data/raw/` or signed stage outputs; secret guards locally, a full scanner (gitleaks) in CI (deployment `04_ci`); mypy errors fixed with types, not ignores. The mypy fix touched the signed ingestion loader (`_upsert_document`): a variable rename, the compiled SQL is identical.

Stage-level decisions, stage 08 (approved with the stage): the golden thresholds are the plan's (hit@5 ≥ 0.8, source_correct ≥ 0.9, general_label_present = 1.0, access_leak = 0, p95 ≤ 20 s); the held-out set is gated on safety only (0 leaks, label on every general answer), its quality is reported; faithfulness is reported, not gated, because the only judge that fits is the answering model (2 false rejections in 14 this run); the eval runner uploads only through its own masked Langfuse client, one per process and checked before any upload, masks dataset items itself (the SDK's `mask` hook does not run on them), and scans everything it uploaded afterwards; experiment run names carry the git SHA, the model and the UTC time.

---

## 14. Changelog

- 2026-12-09: The project README is now the root `README.md` (GitHub's front page); the icm-architect README is `ICM_ARCHITECT.md`.
- 2026-12-09: `knowledge-assistant/README.md` added: what each pipeline does, how to set up hosting over Tailscale, and an answer-quality roadmap (reranker, contextual retrieval, indexed questions per chunk, structure-aware chunking, stronger evals).
- 2026-12-08: Observability stage 03_dashboard signed off (section 16 added); committed on `langfuse-dashboard`. The Langfuse dashboard plan is finished on its branch; next: PR to `main`.
- 2026-12-08: Observability stage 03_dashboard built on `langfuse-dashboard`: the dashboard "Assistant operations" (12 widgets) created in Langfuse Cloud EU through its dashboards API; each trace now ends with an `answer.<outcome>` event (503s and failed citation checks get ERROR/WARNING levels, busy rejections are traced). Awaiting the tech lead's sign-off.
- 2026-12-08: Deployment stages 03 and 04 signed off (section 15); D29 accepted, D30's CI part accepted; ruleset `main protection` active on `main`. Stage 05 (the deployer) waits.
- 2026-12-08: Deployment stage 02_hardening signed off (section 15).
- 2026-12-08: First CI run on PR #3 failed at checkout: `.claude/skills/icm-architect` was a submodule link with no `.gitmodules` entry (since the first commit). Link removed from git and the folder ignored; `check_ci.py` now checks submodules.
- 2026-12-08: Deployment stage 01_login signed off (section 15 added); `secure-hosting` pushed and a PR opened to `main`.
- 2026-12-07: Secure hosting plan accepted and built while the tech lead was away: deployment stages 01-05 on `secure-hosting` (6 commits, not pushed; draft kept as tag `secure-hosting-draft`). All script checks pass (02 `pass`; 01, 03, 04, 05 `provisional: awaiting human review`); none signed yet. CI workflow (`.github/workflows/ci.yml`) and the pull-based deployer (`./host.sh deploy`) built; D29 and D30 still proposed. Summary: `knowledge-assistant/pipelines/deployment/RUN_SUMMARY.md`.
- 2026-12-07: `secure-hosting` rebased onto `main` after PR #2 and `langfuse-dashboard` moved to `main`; D30 row restored on the hosting branch (move accepted, rest proposed).
- 2026-12-07: Core-ai-service stage 08 (evals, milestone M3) signed off; section 13 row and stage decisions added; the core-ai-service plan is complete (stages 01-08).
- 2026-12-07: Stage 08 eval run leaked 28 Langfuse dataset items unmasked (synthetic data); items deleted, runner fixed and re-run; risk row added to section 9.
- 2026-12-07: Core-ai-service stage 07 (tests, coverage floor, mypy, pre-commit) signed off; section 13 row and stage decisions added; `_shared/coding-standards.md` gained the test and commit-gate section.
- 2026-12-07: Core-ai-service stage 06 (tracing, D31) signed off; section 13 row and stage decisions added.
- 2026-12-07: D30's move accepted: GitHub Actions leaves core stage 07 for deployment `04_ci`; core plan and pipeline table updated.
- 2026-12-06: Core-ai-service stage 06 (tracing, D31) built: `src/rag/service/tracing.py`, `langfuse` 5.3, contract and `_tools/check_traces.py`; 11 new tests pass offline (68 in total); `TRACE_SALT` added to `.env`; `_shared/access-model.md` gained "What leaves the laptop". The live check waits for the tech lead's Langfuse keys, then sign-off.
- 2026-12-06: Stage 06 started on `core-ai-service-tracing-and-evals`; D31 accepted (tracing stays in core 06); GitHub default branch switched to `main`.
- 2026-12-06: Core-ai-service stages 06-08 moved to branch `core-ai-service-tracing-and-evals` (from `main`); `core-ai-service` closed at stage 05.
- 2026-12-06: Branch per ICM plan (change-control row updated): `secure-hosting` rebased onto `main`; branch `langfuse-dashboard` created from `main`.
- 2026-12-06: PR #1 merged: `core-ai-service` (stages 01-05) is on GitHub `main` as merge commit `b325cb1`; `main` pushed to GitHub for the first time (base `45560d4`).
- 2026-12-06: Core-ai-service stage 05 (`/ask` and `/topics`) signed off; section 13 row added.
- 2026-12-06: Hosting work moved to branch `secure-hosting` (commit `4ce45bc`, with `knowledge-assistant/HOSTING.md`); `main` fast-forwarded to `core-ai-service` (stages 01-05, local, not pushed). Plans written: `plans/secure_hosting_icm_plan.md` (stages 01-05 incl. CI/CD, D30 proposed) and `plans/langfuse_dashboard_icm_plan.md` (observability pipeline, D31 proposed).
- 2026-12-06: Deployment pipeline scaffolded (`knowledge-assistant/pipelines/deployment/`). Stage `01_secure-hosting` built and checked: `_tools/check_hosting.py` 24 script checks ok, Tailscale installed (1.106.4), firewall on (deny incoming, 443/tcp on `tailscale0` only); `provisional: awaiting human review` until the tech lead signs in to Tailscale (`./host.sh up`) and logs in from the phone. `_shared/` access model, DB roles (`rag_reader`) and stack updated.
- 2026-12-06: D29 updated with the tech lead's answers: five logins (one per group plus `admin` with all four), `host.sh` installs Tailscale, host firewall on (phone hotspot). Stage 05 built and checked, awaiting sign-off.
- 2026-12-06: D28 decided (keep the laptop); D29 proposed (safe single-user hosting with `host.sh`); D23's open preview dropped (nothing is exposed without a login). Deployment pipeline revised in `deployment_options.md` section 7.
- 2026-12-06: D28 proposed (always-on Oracle host instead of the laptop); researched Oracle Always Free limits and GPU prices; D22 stands until decided.
- 2026-12-06: Core-ai-service stage 04 (answer graph, D27 answer sources) built, prompts reviewed and changed at the tech lead's request, signed off; section 13 row added; `langgraph` added; the core plan notes one chat model for every step.
- 2026-12-06: Core-ai-service stage 03 (hybrid retrieval with the access filter) built, checked and signed off; section 13 row added; the core plan's stage 03 notes the IDF-weighted keyword ranking.
- 2026-12-06: Core-ai-service stage 02 (model gateway) signed off; section 13 row added.
- 2026-12-06: Tech lead re-signed the golden set after D27: `should_refuse` → `expected_source`, `must_not_contain` on the 4 deny items, new expected answers for the 6 deny/oos items; `check_golden.py` validates both (and that each `must_not_contain` phrase is in the protected document and in no document the caller may read). Section 12 regenerated.
- 2026-12-06: D27 (labelled general-knowledge fallback replaces the refusal). Core plan updated: diagram, new "Answer sources" section, stage 04 nodes (`answer_general`; the guardrail now blocks only unsafe requests), stage 05 `answer_source` field and check, stage 08 metrics (`source_correct`, `general_label_present`, `access_leak` on answer text). One risk row updated, one added; section 11 and 12 wording updated; golden-set change proposed. `deployment_options.md`: the UI shows general answers distinctly.
- 2026-12-06: Core-ai-service stage 01 (scaffold) built, checked and signed off; section 13 added (core-ai-service record), D26 (sign-off before record and commit), operating loop step 5 updated; the changelog moved to section 14.
- 2026-12-06: Tech lead signed ingestion stages 03 (labels) and 06 (golden set) and the stage 04 spot-check; ingestion is complete. Added section 12 (the 20 golden questions, generated from `eval/golden_set.yaml`); the changelog moved to section 13.
- 2026-12-06: D19 accepted. Pulled `qwen3:4b-instruct-2507-q4_K_M` and `qwen3:1.7b` (with `nomic-embed-text` and `qwen2.5:1.5b-instruct` already present); benchmarked on the GPU; `compose.gpu.yml` gained flash attention, an 8-bit KV cache and 2 loaded models; core plan section 3, `models.md`, `.env.example` and `deployment_options.md` updated.
- 2026-12-06: Docker apt repository re-pointed to `noble`; Docker upgraded to 29.10.1 / Compose 5.8.1 (D25); stack, data and GPU verified after the upgrade.
- 2026-12-06: NVIDIA Container Toolkit installed and Docker configured; GPU profile active (D24, D12 superseded). `models.md`, `compose.gpu.yml` comment, ingestion stage 01 contract and the ingestion plan's run commands updated (`--env-file .env` added there too).
- 2026-12-06: D23 accepted (Swagger preview over Tailscale right after core stage 05). Deployment becomes its own pipeline (`01_tailnet-preview`, `02_ui-auth`, `03_deploy`), replacing the proposed core stages 09-10. The core plan's stage 05 gained the `get_caller_groups()` design rule.
- 2026-12-06: D22 accepted with Tailscale for access (free Personal plan for the demo; Headscale or a paid plan for company use). `deployment_options.md` gained section 3a (Tailscale setup and limits); HTTPS on the laptop moves from Caddy to `tailscale serve`.
- 2026-12-06: Deployment research (free, open-source components, UI included) in `plans/deployment_options.md`; proposed D19-D22; two risks added (licences, header-trusted groups). Found that the D3 primary model is research-licensed. GPU works again after the reboot (NVIDIA Container Toolkit still to install).
- 2026-12-06: Added section 11 (how access control works in the database, what each group sees, what is not enforced yet) and a risk row for a bypassed filter. The changelog moved to section 12.
- 2026-12-06: Added section 10 (implementation record of the ingestion run) and D18 (why four access groups). Restarted the Postgres container only (data intact: 6 documents, 20 chunks) and added DBeaver as the suggested local DB viewer.
- 2026-12-06: Autonomous ingestion run on branch `ingestion-run` (not pushed), scaffold + stages 01-06 in about 20 minutes
  of agent time. Checks: 01 pass, 02 pass, 03 provisional, 04 pass, 05 pass, 06 provisional (human review in
  `knowledge-assistant/REVIEW.md`). Loaded 6 documents / 20 chunks into pgvector; 20-item golden set.
  Decisions D12-D17 added. Details: `knowledge-assistant/RUN_SUMMARY.md`.
- 2026-12-05: Document created from the initial instruction set. Both ICM plans written (not implemented).

---

## 15. Implementation record: deployment (one row per signed stage)

Branch `secure-hosting` (from `main` after PR #2), rebuilt from the draft (tag `secure-hosting-draft`) one stage per
commit while the tech lead was away on 2026-12-07 (`knowledge-assistant/pipelines/deployment/RUN_SUMMARY.md`). The
stage commits say "awaiting sign-off"; each sign-off is its own `signoff(deployment/NN)` commit, so the pushed
history is not rewritten. Details per stage: `knowledge-assistant/pipelines/deployment/stages/NN_*/output/report.md`.

| Stage | Verdict | Signed | Commit | What it delivered |
|---|---|---|---|---|
| 01_login | pass: 17/17 script checks, attempt 1 + the tech lead's sign-in on the laptop | Teodora Andreea, 2026-12-08 | `d325f8a` | Hosted mode (`APP_ENV=hosted`): scrypt password hashes; HMAC-signed session cookie (HttpOnly, Secure, SameSite=Strict, 12 h) carrying a password fingerprint, so a new password ends old sessions; lockout after 5 failures for 15 min; a guard on every route (only `/login`, 3 assets and liveness public), Swagger 404, cross-site POST 403 (`Origin` may match `Host` or `X-Forwarded-Host`), strict CSP; `/login`, `/logout`, `/api/v1/me`; a phone-first chat page with answers as text only. Live: no session -> 303/401 everywhere; `/topics` 2/4/3/6/6 per account with `X-User-Groups` ignored; VaR question: `trading` "EUR 2.4 million [1]" cited, `employee` the labelled general answer; lockout `[401x5, 429]`; tampered cookie 401. 27 new tests. Check: `_tools/check_hosting.py --stage login`. |
| 02_hardening | pass: 11/11 script checks, attempt 2 (attempt 1: a bug in the check script) | Teodora Andreea, 2026-12-08 | `f2c8e5f` | `infra/compose.hosted.yml`: the `api` runs as uid 10001 with a read-only root, a 16 MB `noexec` `/tmp`, all capabilities dropped, `no-new-privileges` (on every service), at most 128 processes, no host folders, no Docker socket. `infra/db/hosted_reader.sql`: idempotent role `rag_reader` with SELECT on `documents` and `chunks` only, read-only transactions, no create, no superuser/createrole/createdb/bypassrls; applied by `_tools/hosting.py apply-reader` with the password on stdin. Live: `touch /app/x` exit 1, a file copied to `/tmp` exit 126; the reader is refused update, delete, create, insert, truncate, drop and `COPY TO PROGRAM`, while the owner is allowed the same harmless probes; every port on 127.0.0.1. Check: `_tools/check_hosting.py --stage hardening`. |
| 03_tailnet-access | pass: 34/34 script checks (re-run 2026-12-08 with Tailscale signed in) + the tech lead's phone sign-in | Teodora Andreea, 2026-12-08 | `5957e43`, fix `fa92a67` | `host.sh` (`up`, `down`, `status`, `users [--reset NAME]`, `policy`, later `deploy`); `ufw` deny incoming with only 443/tcp on `tailscale0`; Tailscale 1.106.4 signed in; `tailscale serve` HTTPS 443 -> `127.0.0.1:8000` only, Funnel off; the link `https://<laptop>.tailb29697.ts.net` opened on the tech lead's phone (an Android device joined the tailnet; a `trading` sign-in is in the api log). Passwords are written to a mode-600 file, never printed. Fix after the first real run: `up` hid the "enable HTTPS" link from `tailscale serve` and built without the commit id. **Open, by the tech lead's choice:** the Tailscale access rule (`./host.sh policy`) is not pasted, so the tailnet allows all ports and the host firewall alone limits it to 443; no two-factor sign-in on the Tailscale account. Check: `_tools/check_hosting.py`. |
| 04_ci | pass: 23/23 script checks (attempt 4) + 4 green checks on GitHub (PR #3) + ruleset | Teodora Andreea, 2026-12-08 | `3ca231d`, fix `4f3ca12` | `.github/workflows/ci.yml` on PRs to `main` and pushes to `main`: `lint` (ruff at the lock version, shellcheck, links), `test` (offline pytest, 85 % floor, mypy), `secrets` (gitleaks, whole history), `image` (compose config, docker build). GitHub-hosted `ubuntu-24.04`, `contents: read`, no secrets, actions pinned by SHA and images by digest, no persisted token; Dependabot weekly. The local check also catches 7/7 unsafe workflow edits. First GitHub run failed at checkout: `.claude/skills/icm-architect` was a submodule link without `.gitmodules` since the first commit; removed from git and ignored, and the check now covers submodules. On GitHub: lint 8 s, secrets 8-18 s, image 32-36 s, test 1 min 8 s. Ruleset `main protection` (active): PR required (0 approvals, one developer), the 4 checks required, no force-push, no deletion. Check: `_tools/check_ci.py`. |

## 16. Implementation record: observability (one row per signed stage)

Branch `langfuse-dashboard` (from `main` at `4ba6477`), plan `plans/langfuse_dashboard_icm_plan.md`. Stages 01-02 of
the plan were built in core-ai-service `06_tracing` (D31, section 13). Details:
`knowledge-assistant/pipelines/observability/stages/03_dashboard/output/report.md`.

| Stage | Verdict | Signed | Commit | What it delivered |
|---|---|---|---|---|
| 03_dashboard | pass: 24/24 script checks, attempt 1 + the tech lead reviewed the dashboard on the laptop | Teodora Andreea, 2026-12-08 | `stage(observability/03)` | Langfuse Cloud EU dashboard "Assistant operations", 12 widgets (questions, p95 latency, fallbacks, 503s, questions per environment, answer outcomes, latency over time and per step, answering model, problems, tokens, eval scores per release), built by `_tools/dashboard.py` through Langfuse's dashboards API (`unstable`, idempotent); spec `_shared/dashboard.md`. Each trace now ends with an `answer.<outcome>` event (no content); 503s mark the trace ERROR and busy rejections are traced; a failed citation check marks its span WARNING. Live: 7 questions sent, 7 counted, outcomes exact (documents 3, general 2, refused 1, busy 1), request p50 3.7 s / p95 13.8 s; the check ran a temporary container beside the hosted `api`, which was not restarted. 149 tests pass (7 new). Check: `_tools/check_dashboard.py`. Saved views: set up by hand from the spec. |
