# Plan: knowledge ingestion into PostgreSQL + pgvector, as an ICM pipeline

Goal: read the documents in `knowledge_docs`, chunk and vectorize them, and load them into a containerized
PostgreSQL + pgvector database. The pipeline runs **once, locally**, and its output feeds the
[Core AI Service](core_ai_service_icm_plan.md).

Status: implemented on branch `ingestion-run` (2026-12-06); complete: all 6 checks pass, stages 03 and 06 signed by
the tech lead on 2026-12-06. Run record:
`knowledge-assistant/RUN_SUMMARY.md`. Governance and decisions: [project_governance.md](../project_governance.md).
Deviation: `project_governance.md` stays at the repo root (D14), so section 1's "moved here" line is superseded.

> **Run this pipeline first.** Its stage 01 brings up the shared infrastructure (PostgreSQL, Ollama,
> LiteLLM proxy) that the Core AI Service also uses.

---

## 1. Where the ICM workspace lives

The repo root is a clone of the ICM skill (the **method**). ICM's rule "method and instance live apart"
means the project goes in its own folder, `knowledge-assistant/` (later its own git repo). Both plans share
one ICM **Umbrella**: one entry file, one shared factory, two pipelines.

```
knowledge-assistant/
├─ AGENTS.md                   L0 entry: where am I, run ingestion first, then core-ai-service
├─ CLAUDE.md                   one line: @AGENTS.md
├─ CONTEXT.md                  L1: the two pipelines, their order, the shared factory
├─ project_governance.md       moved here from the repo root at scaffold time
├─ _shared/                    FACTORY (stable, loaded by contracts, one home per fact)
│  ├─ stack.md                 Python 3.12, Poetry, versions, container images
│  ├─ db-schema.md             tables, columns, vector dim, indexes  <- the data contract
│  ├─ models.md                LiteLLM aliases, Ollama model tags, embedding dim 768
│  ├─ access-model.md          groups, what each group may read, header/claim name
│  ├─ chunking.md              chunk size, overlap, page tracking rules
│  ├─ coding-standards.md      ruff, typing, Pydantic everywhere, no secrets in code
│  └─ azure-mapping.md         local -> Azure (Part 1 answer)
├─ _templates/stage-report.md  the shape of every output/report.md
├─ _tools/                     links.py (copied from the skill) + check scripts
├─ pipelines/
│  ├─ ingestion/               <- THIS PLAN
│  │  ├─ CONTEXT.md
│  │  └─ stages/01_infra … 06_golden-set/   {CONTEXT.md, output/}
│  └─ core-ai-service/         <- the other plan
├─ data/
│  ├─ raw/                     verbatim source docs, never edited
│  └─ manifest.yaml            one entry per doc: department, access_groups, sha256
├─ eval/golden_set.yaml        questions + expected sources (written in stage 06)
├─ infra/
│  ├─ compose.yml
│  ├─ litellm/config.yaml
│  └─ db/init/001_schema.sql
├─ src/rag/
│  ├─ common/                  settings, db session, embeddings client (shared with the service)
│  └─ ingestion/               cli.py, parse.py, chunk.py, load.py
├─ tests/
└─ pyproject.toml              Poetry, scripts: `ingest = "rag.ingestion.cli:app"`
```

Ingestion and the service share one Poetry project and the `rag.common` package. The DB models and the
embedding call then have one home each, so the query side cannot drift from the ingestion side.

---

## 2. Shared factory content to write first (`_shared/`)

These files are written once, before stage 01. Every contract points at them rather than repeating them.

**`db-schema.md`** (the data contract the data engineer will later write into):

| Table | Key columns |
|---|---|
| `documents` | `id uuid pk`, `source_path`, `title`, `source_type` (pdf/docx/md/confluence/sharepoint), `department`, `access_groups text[]`, `sha256 unique`, `language`, `ingested_at`, `is_synthetic bool` |
| `chunks` | `id uuid pk`, `document_id fk`, `chunk_index`, `page_start`, `page_end`, `content text`, `token_count`, `embedding vector(768)`, `content_tsv tsvector GENERATED (to_tsvector('english', content))`, `access_groups text[]` (copied from document for fast filtering), `metadata jsonb` |
| `ingestion_runs` | `id`, `started_at`, `finished_at`, `docs_seen`, `docs_loaded`, `chunks_loaded`, `status`, `embedding_model` |

Indexes: HNSW on `embedding` (`vector_cosine_ops`), GIN on `content_tsv`, GIN on `access_groups`.

**`models.md`**: embeddings = LiteLLM alias `embed` → `ollama/nomic-embed-text` (768 dims). Changing it
requires re-running stage 05 for every document.

**`access-model.md`** (example groups for the finance demo):

| Group | Can read |
|---|---|
| `all-employees` | public / general policy documents |
| `trading-desk` | trading limits, desk procedures |
| `investment-committee` | investment memos |
| `compliance` | everything above + compliance reviews |

**`chunking.md`**: about 400 words per chunk, 60 words of overlap, never cross a document boundary,
record `page_start` / `page_end`, drop chunks under 40 words, prefix each chunk with the document title for context.

---

## 3. The pipeline (`pipelines/ingestion/CONTEXT.md`)

Flow in one line: **bring up the stores → lay down the schema → decide what goes in and who may see it
→ cut it into chunks → embed and load → write the questions that prove it worked.**

| Stage | Job | Check type |
|---|---|---|
| `01_infra` | Run PostgreSQL + pgvector, Ollama and the LiteLLM proxy in containers | script |
| `02_schema` | Create tables and indexes from `db-schema.md` | script |
| `03_inventory` | Build `manifest.yaml`: raw docs + synthetic finance docs, with access labels | **person** |
| `04_parse-chunk` | PDF/MD/DOCX → `chunks.jsonl` with pages | script + person spot-check |
| `05_embed-load` | Embed via LiteLLM, upsert into Postgres idempotently | script |
| `06_golden-set` | Write evaluation questions with expected sources and groups | **person** |

### Stage 01_infra: bring up the shared containers
- **Inputs:** `_shared/stack.md`, `_shared/models.md`.
- **Process:**
  1. Write `infra/compose.yml` with:
     - `postgres`: image `pgvector/pgvector:pg16`, volume, healthcheck `pg_isready`
     - `ollama`: image `ollama/ollama`, GPU reservation (`deploy.resources.reservations.devices: nvidia`), volume for models
     - `ollama-init`: one-shot container running `ollama pull nomic-embed-text qwen2.5:3b-instruct llama3.2:3b qwen2.5:1.5b-instruct`
     - `litellm`: image `ghcr.io/berriai/litellm:main-stable`, mounts `infra/litellm/config.yaml`, port 4000
  2. Write `infra/litellm/config.yaml` with the `embed` alias only. The chat models and fallbacks are added in core-service stage 02.
  3. Prerequisite on the host: the NVIDIA Container Toolkit (`nvidia-ctk`). Without it Ollama falls back to CPU, which is slow but works.
- **Outputs:** `output/report.md` (services, ports, RAM used per `docker stats`).
- **Check:** `python _tools/check_infra.py` confirms that `pg_isready` passes, `CREATE EXTENSION vector` works, LiteLLM `/health` is OK, and one `embed` call returns 768 floats. Writes `check.md`.

### Stage 02_schema: create tables and indexes
- **Inputs:** `_shared/db-schema.md`, `../01_infra/output/report.md`.
- **Process:** write `infra/db/init/001_schema.sql` (mounted into `/docker-entrypoint-initdb.d` so a fresh volume self-initialises). Add the matching SQLAlchemy models in `src/rag/common/db.py`.
- **Check:** `python _tools/check_schema.py` compares `information_schema` + `pg_indexes` against `db-schema.md` (every table, column and index present, vector dim = 768). Writes `check.md`.

### Stage 03_inventory: decide what goes in, and who may see it
- **Inputs:** `data/raw/` (copy `SKAT_Buying_and_selling_securities.pdf` from `.claude/skills/icm-architect/knowledge_docs/`. Don't move it), `_shared/access-model.md`.
- **Process:**
  1. Add every raw file to `data/manifest.yaml` (path, title, source_type, department, access_groups, sha256, language). The SKAT doc → `department: tax`, `access_groups: [all-employees]`.
  2. Have the agent draft 4–5 **synthetic** finance documents into `data/raw/synthetic/` (markdown, `is_synthetic: true`), each with a distinct access group so access control can be tested:
     - `trading-desk-limits.md` → `[trading-desk, compliance]`
     - `investment-committee-memo-q3.md` → `[investment-committee, compliance]`
     - `market-abuse-policy.md` → `[all-employees]`
     - `best-execution-procedure.md` → `[trading-desk, compliance]`
  3. Each synthetic doc carries a banner "SYNTHETIC: generated for demo" and contains a few unique, checkable facts (e.g. a specific limit amount) so retrieval can be verified.
- **Outputs:** `data/manifest.yaml`, `output/report.md` (table of docs × groups).
- **Check (person):** the tech lead reads the docs × groups table and approves every access label. This is the GDPR/RBAC decision, so a person signs it, not a script. They write `check.md`: `pass, approved by <name> <date>`.

### Stage 04_parse-chunk: turn documents into chunks
- **Inputs:** `data/manifest.yaml`, `data/raw/`, `_shared/chunking.md`.
- **Process:**
  1. `src/rag/ingestion/parse.py`: PDF via `pypdf` (text per page), `.md` as-is, `.docx` via `python-docx`. Strip repeated headers and footers (the SKAT PDF has a browser print header and URL on every page).
  2. `chunk.py`: chunk following `chunking.md`, keeping page numbers.
  3. Run `poetry run ingest parse --manifest data/manifest.yaml --out pipelines/ingestion/stages/04_parse-chunk/output/chunks.jsonl`.
- **Outputs:** `output/chunks.jsonl` (one Pydantic `ChunkRecord` per line), `output/report.md` (chunks per doc, min/avg/max size).
- **Check:** `python _tools/check_chunks.py` confirms every manifest doc has ≥ 1 chunk, no chunk is empty or over the size limit, every chunk has pages and access_groups, and the JSON lines validate against `ChunkRecord`. Then a person reads 5 random chunks for broken text.

### Stage 05_embed-load: vectorize and write to PostgreSQL
- **Inputs:** `../04_parse-chunk/output/chunks.jsonl`, `_shared/models.md`, `_shared/db-schema.md`.
- **Process:**
  1. `load.py`: embed in batches of 32 via the LiteLLM proxy (`model="embed"`), with `tenacity` retry (3 attempts, exponential backoff).
  2. Upsert `documents` by `sha256` and replace that document's `chunks` in one transaction. Re-running then creates no duplicates.
  3. Write one `ingestion_runs` row.
  4. Run `poetry run ingest load --chunks …/chunks.jsonl`.
- **Outputs:** `output/report.md` (rows loaded, duration, embedding model).
- **Check:** `python _tools/check_load.py`:
  - `count(chunks)` = number of lines in `chunks.jsonl`, and there are 0 null embeddings
  - running the load a second time leaves the counts unchanged (idempotency)
  - 3 smoke queries return the expected doc in the top 3, e.g. "deadline for SKAT to receive information about share purchases" → SKAT doc
  - one smoke query run with `groups=[all-employees]` does **not** return `trading-desk-limits.md`

  The script writes `check.md`.

### Stage 06_golden-set: write the questions that prove it worked
- **Inputs:** `data/manifest.yaml`, `../04_parse-chunk/output/chunks.jsonl`.
- **Process:** draft 15–20 questions into `eval/golden_set.yaml`, each with `question`, `expected_answer` (short), `expected_doc`, `expected_page`, `user_groups`, and `expected_source` (`general_knowledge` for questions the given groups may not see, with `must_not_contain` naming the restricted fact, and for out-of-scope questions such as "what's the weather"; `documents` otherwise; D27 replaced the original `should_refuse`).
- **Check (person):** the tech lead confirms each expected answer is actually in the cited doc and page. This set becomes the acceptance test for the Core AI Service (its stage 08).

---

## 4. Running it (after it is built)

```bash
cd knowledge-assistant
docker compose -f infra/compose.yml -f infra/compose.gpu.yml --env-file .env up -d   # GPU host; drop the gpu file on CPU
poetry install
poetry run ingest parse --manifest data/manifest.yaml --out pipelines/ingestion/stages/04_parse-chunk/output/chunks.jsonl
poetry run ingest load  --chunks   pipelines/ingestion/stages/04_parse-chunk/output/chunks.jsonl
```

`--env-file .env` is required: compose otherwise looks for `.env` next to the compose file, in `infra/`.
To only inspect the data, `postgres` alone is enough (`... up -d postgres`).

The data persists in the `postgres_data` Docker volume. To re-ingest from scratch, run
`docker compose -f infra/compose.yml --env-file .env down -v` (this project's volumes only) followed by the commands above.

## 5. What's borrowed from `production-agentic-rag-course`

| Course file | What to reuse | What changes |
|---|---|---|
| `src/services/indexing/text_chunker.py` | Word-window chunking with overlap and min size | Add page tracking. Generic docs instead of arXiv papers. |
| `airflow/dags/arxiv_ingestion/*` | The split into fetch / parse / index steps | ICM stages + a CLI instead of Airflow (one-off run, saves RAM) |
| `src/db/`, `src/repositories/` | Factory/repository pattern, SQLAlchemy session handling | pgvector columns instead of OpenSearch indexing |
| `compose.yml` (`postgres`, `ollama`) | Healthchecks, volumes, network | `pgvector/pgvector:pg16` image. No OpenSearch, Airflow or Redis. |
