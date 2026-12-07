# Plan: the Core AI Service, built as an ICM pipeline

Goal: a containerized RAG service (FastAPI + uvicorn) with a Swagger UI where you ask questions about a
topic. It returns cited answers from PostgreSQL + pgvector, respects access groups, calls local models
through a LiteLLM proxy with retry and fallback, and is traced and evaluated in Langfuse.

Status: in progress on branch `core-ai-service` (stages 01-05 signed 2026-12-06). Governance and decisions: [project_governance.md](../project_governance.md).
Prerequisite: [knowledge ingestion pipeline](knowledge_ingestion_icm_plan.md) passed through stage 06.
The workspace layout and shared factory (`_shared/`) are defined there and are not repeated here.

---

## 1. How ICM is used here

- **ICM orchestrates the build.** Each stage below is one agentic-coding session with a contract
  (`pipelines/core-ai-service/stages/NN_*/CONTEXT.md`), a check command, and a `check.md` verdict.
- **LangGraph orchestrates the runtime.** Concurrent user requests are framework work, and ICM says so
  itself ("Know where ICM loses").
- One stage = one reviewable increment = one commit, like the weeks of the course.

### Example contract (what every stage folder looks like)

```markdown
# 03_retrieval - hybrid search with access filter

One job: return the top-k chunks for a query that the caller's groups are allowed to see.

## Inputs
- Working (this run): `../02_model-gateway/output/report.md`
- Reference (every run): `../../../../_shared/db-schema.md`
- Reference (every run): `../../../../_shared/access-model.md`
- Reference (every run): `../../../../_shared/coding-standards.md`
- Reference (every run): `../../../../eval/golden_set.yaml`

Do NOT load: the LangGraph code, the ingestion pipeline's stages, the course repo beyond the files named.

## Process
1. If an input is missing or empty, stop and say which.
2. Implement `src/rag/service/retrieval.py` (hybrid SQL + RRF + group filter) and Pydantic `RetrievedChunk`.
3. Write `tests/integration/test_retrieval.py`.

## Outputs
- `report.md` -> `output/`

## Check
Run `poetry run pytest tests/integration/test_retrieval.py -q && python _tools/check_retrieval.py`
(hit@5 on golden set ≥ 0.8, zero restricted chunks for unauthorized groups). The script writes `check.md`.
```

---

## 2. Runtime architecture (what gets built)

```
 Swagger /docs ──► FastAPI (uvicorn)  ── Core AI Service container ──────────────────────┐
                    POST /api/v1/ask {question, top_k}  + header X-User-Groups            │
                    │                                                                     │
                    ▼  LangGraph                                                          │
   guardrail ─► retrieve ─► grade ─┬─► generate (cited) ─► validate citations ─► response │
      │ unsafe request            └─► rewrite query ─► retrieve (max 2 attempts)          │
      └─► refuse                         │ still no relevant chunk the caller may read     │
                                         └─► general answer, labelled (D27) ─► response    │
 ───────────────────────────────────────────────────────────────────────────────────────────┘
        │ SQL (pgvector + tsvector, WHERE access_groups && :groups)     │ OpenAI-compatible HTTP
        ▼                                                               ▼
   PostgreSQL + pgvector  (container)                       LiteLLM proxy :4000 (container)
                                                              retries · timeouts · fallbacks
                                                                       ▼
                                                         Ollama (container, GPU)
                                                         qwen3:4b → qwen2.5:1.5b → qwen3:1.7b (D19)
                                                         [→ optional free cloud model if key set]
   Langfuse Cloud (EU): traces + spans + model name + latencies; datasets + eval scores
```

Compose services: `postgres`, `ollama`, `ollama-init`, `litellm` (from the ingestion pipeline), plus `api` (this plan).
Estimated RAM: about 2.5 GB in total with the model on the GPU. That fits a 7.5 GB laptop, provided other heavy apps are closed.

---

## 3. Local model hosting plan (endpoint, retry, fallback)

**Endpoint:** the LiteLLM proxy at `http://litellm:4000/v1` (OpenAI-compatible). The service only ever
talks to this endpoint, using aliases, never to Ollama directly. Moving to Azure OpenAI later means editing
`infra/litellm/config.yaml` only.

`infra/litellm/config.yaml` (to be written in stage 02):

```yaml
model_list:
  # Models: D19 (accepted 2026-12-06). kb-qwen3-4b is an Ollama Modelfile alias built in stage 02:
  #   FROM qwen3:4b-instruct-2507-q4_K_M / PARAMETER num_gpu 99 / PARAMETER num_ctx 4096
  # num_gpu 99 pins every layer on the GPU; without it Ollama keeps 15% on the CPU and drops to 12 tok/s.
  - model_name: chat-primary
    litellm_params: { model: ollama_chat/kb-qwen3-4b, api_base: http://ollama:11434 }
  - model_name: chat-fallback
    litellm_params: { model: ollama_chat/qwen2.5:1.5b-instruct, api_base: http://ollama:11434 }
  - model_name: chat-small
    litellm_params: { model: ollama_chat/qwen3:1.7b, api_base: http://ollama:11434, think: false }  # hybrid model: thinking off (stage 02 verifies LiteLLM passes this to Ollama)
  - model_name: embed
    litellm_params: { model: ollama/nomic-embed-text, api_base: http://ollama:11434 }
  # Optional, only if a free key is present in .env (e.g. Groq or Google AI Studio free tier):
  # - model_name: chat-cloud
  #   litellm_params: { model: groq/llama-3.1-8b-instant, api_key: os.environ/GROQ_API_KEY }

router_settings:
  num_retries: 2            # retry the same model on transient errors
  timeout: 60               # seconds per call (small GPU, be generous)
  allowed_fails: 2          # then the deployment goes into cooldown
  cooldown_time: 30
  fallbacks:
    - chat-primary: [chat-fallback, chat-small]   # add chat-cloud last if enabled

litellm_settings:
  success_callback: ["langfuse"]   # model-level traces (tokens, latency, model actually used)
  failure_callback: ["langfuse"]
```

**App-side resilience** (`src/rag/common/llm.py`):
- An OpenAI SDK client pointed at the proxy, plus a `tenacity` retry (3 attempts, exponential backoff)
  **only for connection errors to the proxy itself**. Model-level retry/fallback is LiteLLM's job, so
  retries are not stacked.
- If everything fails, return HTTP 503 with a clear message and the trace id. The service never makes up an answer.
- Read the `x-litellm-model-id` / response `model` field and put it in the response as `model_used`.

**Free cloud LLM options (optional last fallback):** Groq and Google AI Studio both offer free API tiers
with a key and no credit card. Check their current terms at sign-up. Only public or synthetic data is sent.
The service must keep working fully offline without them.

---

## 4. Stages (`pipelines/core-ai-service/stages/`)

| Stage | Job | Check |
|---|---|---|
| `01_scaffold` | Poetry project, FastAPI app, config, health, Dockerfile, compose `api` | script |
| `02_model-gateway` | LiteLLM chat aliases, retries, fallbacks, app LLM client | script (fallback drill) |
| `03_retrieval` | Hybrid search + access filter | script |
| `04_agent-graph` | LangGraph nodes, prompts, Pydantic structured outputs | tests + **person** reviews prompts |
| `05_api-swagger` | `/ask` endpoint, schemas, Swagger examples (then deployment `01_secure-hosting`, D29) | script |
| `06_tracing` | Langfuse spans and latencies per request | script |
| `07_tests-ci` | Pytest suite, ruff, GitHub Actions, pre-commit | script |
| `08_evals` | Langfuse dataset + experiment on the golden set | script + **person** signs thresholds |

### 01_scaffold: Poetry project, FastAPI app, container
- **Reads:** `_shared/stack.md`, `_shared/coding-standards.md`, course `src/main.py`, `src/config.py`, `Dockerfile`.
- **Builds:**
  - `pyproject.toml` (Poetry). Main deps: fastapi, uvicorn[standard], pydantic, pydantic-settings, sqlalchemy, psycopg[binary], pgvector, langgraph, langchain-core, openai, langfuse, tenacity. Dev deps: pytest, pytest-asyncio, httpx, ruff, mypy.
  - `src/rag/service/main.py` (app factory + lifespan that opens the DB pool), `config.py` (pydantic-settings, `.env`).
  - Endpoints `GET /api/v1/health` (checks DB + LiteLLM) and `/docs`.
  - Multi-stage `Dockerfile`: the builder stage installs Poetry and runs `poetry install --only main --no-root` into `/app/.venv`. The final `python:3.12-slim` stage copies the venv and runs as a non-root user with `CMD uvicorn rag.service.main:app --host 0.0.0.0 --port 8000 --workers 1`.
  - Add the `api` service to `infra/compose.yml`, with `depends_on` healthchecks and a memory limit.
- **Check:** `_tools/check_api_up.py` runs `docker compose up -d --build api`, waits for health 200, and confirms `/openapi.json` loads (as built: also Swagger, non-root, memory limit, 127.0.0.1 port, and a LiteLLM-down drill). Dependencies arrive with the stage that uses them (as built).

### 02_model-gateway: model aliases, retry and fallback
- **Reads:** section 3 above, `_shared/models.md`.
- **Builds:** the chat aliases + router settings in `infra/litellm/config.yaml`, and `src/rag/common/llm.py`.
- **Check (fallback drill):** `python _tools/check_fallback.py`:
  1. A normal call returns `model_used = chat-primary`.
  2. Temporarily point `chat-primary` at a non-existent model tag and reload the proxy. The call still succeeds, with `model_used = chat-fallback`.
  3. Stop `litellm`. The API returns 503 within the timeout. It does not hang.
  4. Restore the config.

### 03_retrieval: hybrid search with access filter
- **Reads:** `_shared/db-schema.md`, `_shared/access-model.md`, `eval/golden_set.yaml`, course `src/services/opensearch/query_builder.py` (for the hybrid/RRF idea).
- **Builds:** `retrieval.py`: one SQL query that combines a vector top-50 (`embedding <=> :qvec`) and a keyword top-50 on `content_tsv` (built: ranked by word rarity, an IDF-weighted match, because `ts_rank` ignores how common a word is; see the stage 03 report), fuses them with Reciprocal Rank Fusion (k=60), and applies **`WHERE access_groups && :user_groups`** inside both sub-queries. It returns `RetrievedChunk(chunk_id, document_title, source_path, page_start, page_end, content, score)`.
- **Check:** see the example contract above: hit@5 ≥ 0.8, and **0** unauthorized chunks for the golden set's access items (`deny-*`).

### Answer sources (D27, tech lead's instruction of 2026-12-06)

Every answer says where it comes from, in the response field `answer_source`:

| `answer_source` | When | What the user gets |
|---|---|---|
| `documents` | graded chunks the caller may read answer the question | an answer from those chunks only, with `[n]` citations |
| `general_knowledge` | nothing relevant was found among the documents the caller may read (also after the rewrite) | a normal answer from the model's own knowledge, **preceded by a fixed label** added by code, not by the model: *"Not from internal documents: I couldn't find internal documents on this that you have access to. This answer comes from the model's general knowledge and may be inaccurate or out of date."* No citations. |
| `refused` | the guardrail flags an unsafe or abusive request | a short refusal |

Rules for `general_knowledge` answers:
- **Same wording whether the document doesn't exist or the caller may not read it.** Saying "you have no access"
  would confirm that a restricted document exists (an information leak).
- **No company-specific facts.** The prompt forbids stating internal limits, figures, names, decisions or policies
  of the company. For a question about internal matters, the answer says it cannot know them and suggests asking
  the owning team.
- **No real-time facts** (weather, prices, today's news): the model says it cannot know them.
- `general_knowledge` answers are never cited and are never cached as company knowledge.

### 04_agent-graph: LangGraph nodes and prompts
- **Reads:** course `src/services/agents/` (state, nodes, prompts) as a pattern. Also `_shared/coding-standards.md`.
- **Builds** `src/rag/service/graph/`:
  - `state.py`: Pydantic/TypedDict state: question, user_groups, rewritten_query, attempts, chunks, graded_chunks, answer, citations, model_used, timings.
  - Nodes:
    - `guardrail`: the chat model (built: `chat-primary` for every step, since only one chat model fits on the 4 GB GPU) with a structured output `{safe: bool, reason}`; it only blocks unsafe or abusive requests (D27: an off-topic question is not refused, it gets a labelled general answer)
    - `retrieve`: calls stage 03
    - `grade`: keeps the chunks that are relevant to the question
    - `rewrite`: runs when no chunk passes, at most 2 attempts
    - `generate`: answers only from the graded chunks, cites `[n]` markers, and returns a Pydantic `AnswerDraft`
    - `validate_citations`: every `[n]` must map to a chunk the user may see; drop the answer if not
    - `answer_general`: when no chunk passes after the rewrite, answers from general knowledge under the fixed D27 label, with no citations and no company-specific facts
    - `refuse`: the short answer for requests the guardrail flags as unsafe
  - `prompts/`: prompt text files (versioned, reviewed by a person).
  - Use structured output via JSON mode. Small models break JSON, so parse with Pydantic and retry once on a `ValidationError`.
- **Check:** `poetry run pytest tests/unit/graph -q` (nodes tested with a fake LLM), plus the graph exported as Mermaid to `output/graph.md`. **A person** reads the prompts and the graph and signs `check.md`.

### 05_api-swagger: the /ask endpoint
- **Builds:** `POST /api/v1/ask`.
  - Request (Pydantic): `AskRequest{question: str (3–1000 chars), top_k: int = 5 (1–20)}`. Header `X-User-Groups: trading-desk,compliance`, which defaults to `all-employees`. In prod this comes from the Entra ID token, as documented in the OpenAPI description.
  - Response: `AskResponse{answer, answer_source: "documents" | "general_knowledge" | "refused", citations: [Citation{n, document_title, source_path, page, snippet}], model_used, timings_ms{retrieval, generation, total}, trace_id}` (D27; `citations` is empty unless `answer_source = documents`).
  - Swagger examples: 3 ready-to-click example requests (a SKAT tax question, a trading-desk question with and without the group, an out-of-scope question). Add a `GET /api/v1/topics` that lists the document titles visible to the caller, so you know what to ask about.
- **Design rule:** the caller's groups are read through one FastAPI dependency, `get_caller_groups()` (header today).
  Outside `APP_ENV=dev` the header is ignored and a request without a logged-in session gets 401; deployment stage
  `01_secure-hosting` fills in the session login (D29), and `02_multi-user` a JWT (D21), without touching routes or retrieval.
- **Check:** `_tools/check_ask.sh` runs the 3 examples via curl and asserts that citations are non-empty and `answer_source=documents` for the answerable one; `answer_source=general_knowledge` with the D27 label and no citations for the out-of-scope one; and that without the group the restricted document is absent and its facts do not appear in the answer.

- **Next, in parallel with 06:** when this stage passes, deployment stage `01_secure-hosting` puts a login page and
  the hardened stack behind `tailscale serve` for the tech lead's phone (D29, [deployment_options.md](deployment_options.md) section 7).

### 06_tracing: Langfuse spans and latencies
- **Changed by D31 (accepted 2026-12-06):** no LiteLLM callback and no LangGraph `CallbackHandler`; the service records its own spans and generations in `src/rag/service/tracing.py`, masks restricted content before export, hashes the caller with `TRACE_SALT`, and must stay outage-safe. Contract: `knowledge-assistant/pipelines/core-ai-service/stages/06_tracing/CONTEXT.md`. Runs on branch `core-ai-service-tracing-and-evals`.
- **Reads:** course `src/services/langfuse/tracer.py`.
- **Builds:**
  - One Langfuse trace per `/ask` (`user_id` = hashed caller, tags = groups).
  - Spans: `guardrail`, `retrieval` (query, top_k, hits, latency), `grade`, `generation` (model alias **and** the model actually used, tokens, latency).
  - The trace output carries `timings_ms`.
  - LangGraph runs with the Langfuse `CallbackHandler`, and LiteLLM's own callback adds model-level detail.
  - Keys come from `.env` (`LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST=https://cloud.langfuse.com`). Tracing is a no-op when the keys are absent, so tests and offline runs still work.
- **Check:** `python _tools/check_traces.py` sends 3 requests, then uses the Langfuse API to fetch the traces and asserts that the spans `retrieval` and `generation` exist with latency and `model` set.

### 07_tests-ci: test suite and pipeline
- **Changed 2026-12-07 (D30, the move accepted):** `.github/workflows/ci.yml` is built by deployment stage `04_ci` (`plans/secure_hosting_icm_plan.md`); this stage keeps the pytest suite, ruff and pre-commit, and its check runs locally.
- **Builds:**
  - `tests/unit/` covers schemas, RRF fusion, citation validation and config.
  - `tests/api/` uses the FastAPI `TestClient` with the graph and DB faked.
  - `tests/integration/` is marked `@pytest.mark.integration` and needs compose up.
  - `ruff` and `pre-commit`.
  - `.github/workflows/ci.yml`: lint → unit/api tests → `docker build` → (optional) integration job with service containers `pgvector/pgvector:pg16`.
- **Check:** `poetry run pytest -m "not integration" -q` green, `poetry run ruff check .` clean, `docker build` succeeds.

### 08_evals: acceptance run on the golden set
- **Reads:** `eval/golden_set.yaml`.
- **Builds:** `_tools/run_evals.py`:
  1. Upload the golden set as a Langfuse **dataset**.
  2. Run every item through the live service (an experiment run named with the git SHA + model).
  3. Attach scores:
     - `retrieval_hit@5`, deterministic: was the expected doc/page cited?
     - `source_correct`, deterministic: `answer_source` matches the item's expected source (D27)
     - `general_label_present`, deterministic: every `general_knowledge` answer starts with the D27 label and has no citations
     - `access_leak`, deterministic, must be 0: no restricted chunk retrieved or cited, and no restricted fact (the item's `must_not_contain` phrases) in the answer text
     - `faithfulness`, LLM-as-judge: is every claim supported by the cited chunks? Use the strongest model available. A 3B local judge is weak, so treat its score as indicative and spot-check it by hand.
     - `latency_p95`
- **Check:** the script writes `output/eval_report.md` and `check.md`. It passes when hit@5 ≥ 0.8, source_correct ≥ 0.9, general_label_present = 1.0, access_leak = 0 and p95 ≤ 20 s on this laptop. **A person** confirms the thresholds and signs. This is milestone M3 in the governance doc.

---

## 5. What's borrowed from `production-agentic-rag-course`

| Course | Reuse | Change |
|---|---|---|
| `src/main.py`, `config.py`, `dependencies.py` | App factory, lifespan, settings, dependency injection | Poetry instead of uv. Fewer services. |
| `src/services/agents/*` | Node split (guardrail, retrieve, grade, rewrite, generate), state, prompts | Add access groups + citation validation. LLM via LiteLLM, not the Ollama client. |
| `src/services/langfuse/tracer.py` | Span-per-step tracing pattern with timing | Langfuse Cloud. Model-used from LiteLLM. |
| `src/routers/ask.py`, `schemas/api/ask.py` | Request/response shape | Add citations, `model_used`, `timings_ms`, groups header |
| `tests/` layout | unit / api / integration split, conftest fixtures | Fewer, simpler tests |
| `compose.yml` | Healthcheck patterns | Drop OpenSearch, Airflow, Redis, self-hosted Langfuse (RAM) |

## 6. Later (not in this plan)

- Operational data: a LangGraph tool `query_operational_data` over read-only SQL views (simulated in
  Postgres locally, Azure SQL in prod) with row-level security. This would be stage 09 once the MVP passes 08.
- A chat UI on top of `/ask`, with real login and deployment: researched in
  [deployment_options.md](deployment_options.md) (Chainlit + Keycloak + Caddy, proposed D19-D22).
- A semantic cache (Redis) if repeated questions become common.
