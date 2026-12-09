# Knowledge Assistant

An internal question-answering assistant over company documents, the kind an energy trading company could run for its
employees. Every answer either cites the documents it came from or says clearly that it did not come from them. An
employee only ever gets answers from documents their groups may read.

It runs fully on one laptop (7.5 GB RAM, a 4 GB RTX 3050) with free, open-source parts and small local models. No
cloud LLM and no paid API key are needed. The only external services are Langfuse Cloud (tracing, optional) and
Tailscale (private access from a phone). How each local part maps to Azure is in
[_shared/azure-mapping.md](knowledge-assistant/_shared/azure-mapping.md).

```
                     ┌──────────────── laptop (Docker Compose) ─────────────────┐
 phone ──Tailscale──▶│ api (FastAPI + LangGraph) ──▶ LiteLLM proxy ──▶ Ollama   │
 (HTTPS, tailnet     │        │                       (aliases,        (Qwen    │
  only)              │        ▼                        fallbacks)      models,  │
                     │ PostgreSQL + pgvector                           nomic-   │
                     │ (chunks, vectors, access labels)                embed)   │
                     └────────┬─────────────────────────────────────────────────┘
                              └──▶ Langfuse Cloud EU (masked traces, eval runs, dashboard)
```

| Part | Pipeline | Code |
|---|---|---|
| [Ingestion](#1-ingestion) | [pipelines/ingestion/](knowledge-assistant/pipelines/ingestion/CONTEXT.md) | `src/rag/ingestion/` |
| [Core AI service](#2-core-ai-service) | [pipelines/core-ai-service/](knowledge-assistant/pipelines/core-ai-service/CONTEXT.md) | `src/rag/service/`, `src/rag/eval/` |
| [Deployment](#3-deployment-hosting-it-on-the-laptop-behind-tailscale) | [pipelines/deployment/](knowledge-assistant/pipelines/deployment/CONTEXT.md) | `host.sh`, `infra/`, `_tools/deploy.py` |
| Observability | [pipelines/observability/](knowledge-assistant/pipelines/observability/CONTEXT.md) | `_tools/dashboard.py` |

The project was built as an ICM workspace: each pipeline is a sequence of numbered stages, each stage ends in a check
(a script or a person), and stable rules live once in [_shared/](knowledge-assistant/_shared/). Start at [CONTEXT.md](knowledge-assistant/CONTEXT.md) for the
map, and see [project_governance.md](project_governance.md) for every decision (D1, D2, ...) and sign-off.

### Repository layout

| Path | What it holds |
|---|---|
| [knowledge-assistant/](knowledge-assistant/) | the assistant: code, infrastructure, pipelines and their stage reports. Code paths in this README (`src/…`, `_tools/…`, `infra/…`) are relative to it, and every command runs from it. |
| [plans/](plans/) | the ICM plan behind each pipeline, plus the deployment options research |
| [project_governance.md](project_governance.md) | instruction log, decisions, risks, sign-offs |
| `SKILL.md`, `references/`, `scripts/`, `assets/` | the icm-architect skill used to plan and build the project, described in [ICM_ARCHITECT.md](ICM_ARCHITECT.md) |

---

## 1. Ingestion

Turns raw documents into searchable, access-labelled chunks in PostgreSQL.

```
data/raw/ + data/labels.yaml ──build_manifest──▶ data/manifest.yaml ──ingest parse──▶ chunks.jsonl ──ingest load──▶ Postgres
```

**Infrastructure.** Docker Compose ([infra/compose.yml](knowledge-assistant/infra/compose.yml)) runs PostgreSQL 16 with pgvector, Ollama
and the LiteLLM proxy, each with a memory limit and with every port bound to `127.0.0.1`. A GPU override
([infra/compose.gpu.yml](knowledge-assistant/infra/compose.gpu.yml)) puts the models on the RTX 3050.

**Access labels.** [data/labels.yaml](knowledge-assistant/data/labels.yaml) is the only file a person edits. It gives each document its
department and `access_groups` (`all-employees`, `trading-desk`, `investment-committee`, `compliance`).
`_tools/build_manifest.py` generates [data/manifest.yaml](knowledge-assistant/data/manifest.yaml) from it, with a SHA-256 for each file.
The corpus has 6 documents: a 17-page public SKAT (Danish tax authority) guide and 5 synthetic internal documents with
restricted access. The synthetic company and its people are fictional.

**Parse and clean** (`ingest parse`, [_shared/chunking.md](knowledge-assistant/_shared/chunking.md)):
- PDF via `pypdf`, page by page. Header and footer lines that repeat on at least half the pages are removed, words
  split by a line-end hyphen are re-joined, and whitespace is collapsed.
- Markdown with its frontmatter removed, with the nearest heading stored as `section`. DOCX via `python-docx`.
- Chunks are **400-word windows with 60 words of overlap** that never cross a document boundary. A short last window
  is merged into the previous chunk. Each chunk records `page_start` and `page_end` for its citations, and its text
  starts with the document title so the chunk carries its context.
- Every record is validated against the Pydantic model `ChunkRecord` (`extra="forbid"`) in
  [src/rag/common/schemas.py](knowledge-assistant/src/rag/common/schemas.py).

**Embed and load** (`ingest load`):
- Embeddings come from `nomic-embed-text` (768 dimensions) through the LiteLLM alias `embed`, in batches of 32.
  Documents are embedded as `search_document: …` and queries as `search_query: …`, the format the model was trained
  with.
- Each document is loaded in one transaction, as an idempotent upsert keyed by its hash.
- [Schema](knowledge-assistant/_shared/db-schema.md): an HNSW index for vector search, a generated `tsvector` with a GIN index for
  full-text search, and a GIN index on `access_groups`.

**Golden set.** [eval/golden_set.yaml](knowledge-assistant/eval/golden_set.yaml) holds 20 questions, each with the expected document,
page and verbatim evidence: 14 answerable, 4 that must be denied because the caller lacks access, and 2 out of scope.
[eval/held_out.yaml](knowledge-assistant/eval/held_out.yaml) holds 8 more that were never used for tuning.

```bash
cd knowledge-assistant
poetry run ingest parse --manifest data/manifest.yaml --out pipelines/ingestion/stages/04_parse-chunk/output/chunks.jsonl
poetry run ingest load  --chunks   pipelines/ingestion/stages/04_parse-chunk/output/chunks.jsonl
```

---

## 2. Core AI service

A FastAPI service: `POST /api/v1/ask`, `GET /api/v1/topics` and health probes. In dev mode Swagger is at `/docs`.

### Validation with Pydantic

Pydantic sits at every boundary where data could be malformed:

| Boundary | Model |
|---|---|
| Configuration (`.env`, environment) | `Settings` (`pydantic-settings`), in [src/rag/common/settings.py](knowledge-assistant/src/rag/common/settings.py) |
| Ingestion records | `ManifestEntry`, `ChunkRecord` (`extra="forbid"`) |
| API requests and responses | `AskRequest` (`extra="forbid"`, 3–1000 characters, whitespace stripped), `AskResponse`, `Citation` |
| **LLM output** | `GuardrailVerdict`, `GradeVerdict`, `RewriteResult`, `AnswerDraft` in [state.py](knowledge-assistant/src/rag/service/graph/state.py) |

Small local models often break JSON. Every model call that should return structured output goes through `ask_json`
([structured.py](knowledge-assistant/src/rag/service/graph/structured.py)):
1. It calls the model in JSON mode and validates the reply with the step's Pydantic model.
2. If validation fails, it sends the validation error back once and asks for JSON only.
3. If the second reply also fails, the step falls back to a safe default. For example, the grade step keeps every
   chunk, and the generate step is then told to say "not answerable".

### The answer graph (LangGraph)

The question goes through a LangGraph state machine ([workflow.py](knowledge-assistant/src/rag/service/graph/workflow.py)):

```
guardrail ─▶ retrieve ─▶ grade ─▶ generate ─▶ validate_citations ─▶ END            (answer_source = documents)
    │                      │  ▲        ▲               │ invalid citation: generate once more
    │                      │  │        └───────────────┘
    │                      │  └─ rewrite ◀─ no relevant chunk (one retry with a rewritten query)
    │                      └──▶ answer_general ─▶ END                              (general_knowledge, labelled)
    └──▶ refuse ─▶ END                                                             (refused)
```

- **guardrail**: refuses abusive requests. If its output is invalid it lets the request through: access control does
  not depend on it.
- **retrieve**: hybrid search in a single SQL statement ([retrieval.py](knowledge-assistant/src/rag/service/retrieval.py)).
  - The vector top 50 (pgvector HNSW, cosine) and a keyword top 50 are combined with **Reciprocal Rank Fusion**
    (k=60), and the top 5 are kept.
  - The keyword side weights each matched word by how rare it is (IDF), so words that every chunk contains don't
    dominate.
  - The **access filter** `access_groups && :groups` is inside each sub-query, so a restricted chunk never even enters
    the ranking. A second check in Python raises an error if one ever came back.
- **grade**: the model keeps only the excerpts that actually answer the question.
- **rewrite**: when nothing relevant is found, the model rewrites the question into a search query and retrieval runs
  once more.
- **generate**: writes the answer from the graded excerpts only, with a `[n]` citation after each sentence.
- **validate_citations**: code checks that every `[n]` points to a real excerpt and turns each into a `Citation`
  (document, pages, snippet). A bad citation triggers one more try.
- **answer_general**: when the documents don't help, it answers from general knowledge. Code, not the model, puts a
  fixed label in front of the answer. This step sees no chunks, so it cannot repeat a restricted fact. The same label
  is used whether nothing exists or the caller may not read it, so the answer doesn't reveal that restricted
  documents exist (D27).

Prompts are plain files in [src/rag/service/graph/prompts/](knowledge-assistant/src/rag/service/graph/prompts/). Each one is hashed, so a
trace or an eval run records which prompt version it used. Text in questions and documents is treated as data, never
as instructions.

### LLM routing (LiteLLM)

The code never names a model. It calls the **LiteLLM proxy** by alias (`chat-primary`, `embed`, …), and the alias
table lives in [infra/litellm/config.yaml](knowledge-assistant/infra/litellm/config.yaml) ([_shared/models.md](knowledge-assistant/_shared/models.md) explains
the choices):

| Alias | Model (Ollama, all Apache-2.0) | Measured on the 4 GB GPU |
|---|---|---|
| `chat-primary` | `qwen3:4b-instruct-2507` Q4_K_M, pinned 100 % on the GPU | ~36 tok/s, 3.5–14 s per answer |
| `chat-fallback` | `qwen2.5:1.5b-instruct` | ~81 tok/s |
| `chat-small` | `qwen3:1.7b` with thinking off | ~78 tok/s |
| `embed` | `nomic-embed-text` | stays in VRAM next to the chat model |

- **Fallback chain:** `chat-primary → chat-fallback → chat-small`, with 2 retries per model, a 60 s timeout, and a
  30 s cooldown after 2 failures.
- **Retries happen in one place each:** LiteLLM retries the models, and the app retries only connection errors to
  the proxy ([llm.py](knowledge-assistant/src/rag/common/llm.py)).
- **Which model answered:** the app reads it from the `x-litellm-model-group` response header. A fallback shows up
  in the API response (`model_used`, `models` per step) and in the trace.
- **When every model fails:** the API returns a clear 503.

### Tracing with Langfuse

Each `/ask` becomes one trace in **Langfuse Cloud EU** ([tracing.py](knowledge-assistant/src/rag/service/tracing.py), D31):
- a root span `ask`;
- one span per graph step;
- one generation per model call, with the alias asked for, the model that answered, tokens and latency;
- a final `answer.<outcome>` event (`documents`, `general_knowledge`, `refused`, or ERROR events for 503s).

The documents leave the laptop, so **masking happens before the SDK sees anything**:
- The text of a restricted chunk becomes `[restricted: <title>, p.<n>]`.
- An answer written from restricted chunks is replaced, because paraphrased text can't be found by
  search-and-replace.
- A payload that still carries an excerpt outside a request is withheld (fail closed).
- The caller's id is stored only as a salted hash.
- LiteLLM's own Langfuse callback stays off, because it would send prompts unmasked.

Tracing is a no-op without keys and never slows or breaks `/ask`. The Langfuse dashboard **"Assistant operations"**
shows volume, p95 latency, fallbacks, 503s, answer outcomes, latency per step, tokens and eval scores per release.
It is built from code by `_tools/dashboard.py`; [_shared/dashboard.md](knowledge-assistant/_shared/dashboard.md) explains how to read it.

### AI evals

`_tools/run_evals.py` sends both question sets through the **live `/ask`** as each item's caller. It uploads them as
Langfuse datasets and records an experiment run named `<git sha>-<model>-<time>`, so you can compare releases side by
side. Scores per item ([src/rag/eval/](knowledge-assistant/src/rag/eval/)):

| Score | Meaning | Gate (golden set) |
|---|---|---|
| `hit@5` | the answer cites the expected document and page | ≥ 0.8 |
| `source_correct` | answered from documents, from general knowledge or refused, as expected | ≥ 0.9 |
| `general_label_present` | every general-knowledge answer carries the label and no citations | = 1.0 |
| `access_leak` | no cited or retrieved restricted document, no restricted phrase in the answer | = 0 |
| p95 latency | | ≤ 20 s |
| faithfulness | an LLM judge checks each claim against the cited excerpts | reported only |

Faithfulness is not gated. The only judge that fits on the laptop is the model that wrote the answers, so its verdicts
are listed for a person to check. The upload to Langfuse is masked like the traces.

Last signed run (2026-12-07): golden set hit@5 1.00, source_correct 1.00, 0 leaks, p50 4.5 s / p95 7.1 s;
held-out hit@5 1.00, 0 leaks. Full report:
[08_evals/output/eval_report.md](knowledge-assistant/pipelines/core-ai-service/stages/08_evals/output/eval_report.md).

Tests: `poetry run pytest` runs the offline suite (coverage floor 85 %, also `mypy` and `ruff`), and
`pytest -m integration` runs the tests that need the live stack.

---

## 3. Deployment: hosting it on the laptop behind Tailscale

The assistant runs on the laptop and is opened from a phone over **Tailscale**. It is reachable only from devices
signed in to your own Tailscale account, never from the public internet. Full guide:
[HOSTING.md](knowledge-assistant/HOSTING.md). Design: D29 (hosting) and D30 (CI/CD).

| Mode | Who can reach it | A caller's groups come from |
|---|---|---|
| **dev** (`APP_ENV=dev`) | this laptop only, `http://127.0.0.1:8000`, with Swagger | the `X-User-Groups` header. Never expose dev mode. |
| **hosted** (`./host.sh up`) | your Tailscale devices, over HTTPS | the account you log in with |

### Setup

All commands run from `knowledge-assistant/`.

1. **Prerequisites.** Install Docker (plus the NVIDIA Container Toolkit for the GPU) and Poetry, then run
   `poetry install`.
2. **Secrets.** Run `cp .env.example .env`, then set `POSTGRES_PASSWORD` and `LITELLM_MASTER_KEY` to long random
   values. To get traces, also add the Langfuse keys. `.env` is gitignored.
3. **Start the stack in dev mode and load the documents.** The first start downloads the models.
   ```bash
   docker compose -f infra/compose.yml -f infra/compose.gpu.yml --env-file .env up -d   # drop the gpu file without a GPU
   ```
   Then run the two `ingest` commands from [section 1](#1-ingestion). Try a question at `http://127.0.0.1:8000/docs`.
4. **Go hosted:** run `./host.sh up`. The first run:
   - generates the session secret, the read-only database password and five logins. It writes the passwords to
     `~/knowledge-assistant-logins.txt` (mode 600), never to the screen, and stores only scrypt hashes in `.env`.
     Move the passwords to a password manager and delete the file.
   - creates the read-only database role `rag_reader` and starts the app in hosted, hardened mode.
   - turns on `ufw`, which blocks all incoming traffic except HTTPS from Tailscale devices. This step needs sudo.
   - installs Tailscale if it is missing and prints a link to sign the laptop in.
   - publishes the app with **`tailscale serve`** (HTTPS inside the tailnet; Funnel is never used) and prints the
     link, `https://<laptop-name>.<tailnet>.ts.net`, with a QR code if `qrencode` is installed.
5. **In the Tailscale admin console:** turn on **MagicDNS** and **HTTPS certificates** if `host.sh` asks for them,
   then run `./host.sh up` again.
6. **On the phone:** install the Tailscale app, sign in with the **same account**, and open the link.
7. **Recommended:**
   - Run `./host.sh policy` and paste the access rule at https://login.tailscale.com/admin/acls, so your devices can
     reach only port 443 of the laptop.
   - Turn on two-factor sign-in for the Tailscale account.

Logins: `employee`, `trading`, `investment`, `compliance` (each adds its group to `all-employees`) and `admin` (sees
all groups and has no other powers). Day to day:
- `./host.sh status` shows the containers, health, link and firewall.
- `./host.sh down` closes the link and stops the containers.
- `./host.sh users --reset NAME` gives one login a new password.

Tailscale's free Personal plan is for non-commercial use; Headscale (self-hosted) is the option for company use (D22).

### How the hosted mode is secured

Each layer still holds if the one before it fails:

| Layer | What it does |
|---|---|
| Private link | Tailscale only; every container port is bound to `127.0.0.1` |
| Firewall | `ufw` and the Tailscale access rule allow port 443 only |
| Login | scrypt hashes; a signed, HttpOnly, Secure, SameSite=Strict session cookie; lockout after 5 failures; no Swagger and no group header |
| Container | non-root, read-only filesystem, no Linux capabilities, `no-new-privileges`, process and memory limits, no Docker socket |
| Database | the app connects as `rag_reader`: SELECT only, read-only transactions |

`_tools/check_hosting.py` checks every layer.

### CI/CD

- **CI** ([.github/workflows/ci.yml](.github/workflows/ci.yml)) runs on every pull request and every push to
  `main`:
  - jobs: `lint` (ruff, shellcheck, links), `test` (offline pytest at 85 % coverage, mypy), `secrets` (gitleaks)
    and `image` (Docker build);
  - setup: GitHub-hosted runners, a read-only token, no secrets, and actions pinned by SHA;
  - `main` is protected: changes arrive only by PR, with all 4 checks green.
- **CD is pull-based**, so GitHub never connects to the laptop. A systemd user timer runs `./host.sh deploy` every 5
  minutes:
  1. It fetches `main` into a separate deploy clone.
  2. It deploys a commit only if CI passed for that exact commit.
  3. It rebuilds and restarts only the `api`.
  4. It runs a smoke test, and rolls back to the previous image if anything fails.

  Set it up once with `./host.sh deploy --install` and `loginctl enable-linger "$USER"`.

---

## 4. Roadmap: improving answer quality

These are possible improvements to retrieval and answering, in the order recommended. All of them fit the laptop's
RAM and VRAM budget.

1. **Make the eval able to show a difference first.** Both sets already score 1.00, so no improvement below can be
   measured yet.
   - Add 30–50 harder questions: paraphrases with no keyword overlap, answers that span chunks or documents,
     multi-part questions, and figures from tables.
   - Score the retriever on its own (Recall@k, MRR, nDCG at k = 5/10/20) before the grade step.
   - Rename `hit@5` to `cited_hit`, since it measures citations rather than retrieval.
   - Judge with a model from a different family that runs only during evals, such as `phi4-mini` (MIT), so the
     answering model no longer grades its own answers.
2. **Add a cross-encoder reranker.** Rerank the top 20–30 from RRF and keep 5. `ms-marco-MiniLM-L-6-v2` (Apache-2.0,
   ~22M parameters) runs on CPU through ONNX in tens of milliseconds and needs no VRAM. Keep the grade step for
   deciding "nothing relevant".
3. **Contextual retrieval at ingestion.** Have the local model write about 50 words of context for each chunk and
   prepend it to the text that is embedded and keyword-indexed.
4. **Index likely questions for each chunk** (multi-representation). Generate 3–5 questions each chunk answers, embed
   them in a table that points back to the chunk, and add that table to RRF as a third list. The table must copy the
   parent chunk's `access_groups` and use the same filter.
5. **Structure-aware chunking with parent expansion.** Split at headings into chunks of about 150–250 words, search
   on these small chunks, and give the model the surrounding section. This also leaves room for more chunks within
   the 4k-token context.
6. **A cheap check that answers stick to the excerpts, while answering.** Check that every number, date, amount and
   phone number in an answer appears word for word in the excerpts it cites. This needs no extra model call.
7. **Smaller items:**
   - Put the best chunk first and the second-best last in the prompt (models attend least to the middle of a long
     context).
   - In the rewrite step, try a hypothetical answer (HyDE) or several query variants fused with RRF.
   - Use full BM25 on the keyword side (term frequency with a cap, plus length normalisation).
   - For Danish, Norwegian and Swedish documents, switch to a multilingual embedder such as `qwen3-embedding:0.6b`
     (Apache-2.0). This requires re-running ingestion.

Not planned at this scale: GraphRAG, trained self-reflection (Self-RAG), joint training of the retriever and the
generator, and fine-tuning the embedder.

---

## Where to read more

| Topic | File |
|---|---|
| Workspace map and pipeline status | [CONTEXT.md](knowledge-assistant/CONTEXT.md) |
| Stack, images, ports, memory limits | [_shared/stack.md](knowledge-assistant/_shared/stack.md) |
| Models and aliases | [_shared/models.md](knowledge-assistant/_shared/models.md) |
| Access model | [_shared/access-model.md](knowledge-assistant/_shared/access-model.md) |
| Running and hosting | [HOSTING.md](knowledge-assistant/HOSTING.md) |
| Decisions and sign-offs | [project_governance.md](project_governance.md) |
