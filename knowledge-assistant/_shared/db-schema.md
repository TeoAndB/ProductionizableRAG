# DB schema - the data contract

The tables every writer (this ingestion pipeline, later the data integrations engineer's connectors) must
fill, and every reader (the Core AI Service) may rely on. The tech lead owns changes. A change here means:
edit `infra/db/init/001_schema.sql` and `src/rag/common/db.py` in the same commit, and re-run
`python _tools/check_schema.py`.

Database: PostgreSQL 16 with the `vector` extension (pgvector). Database name `rag`.

## `documents`

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` PK | default `gen_random_uuid()` |
| `source_path` | `text` not null | path relative to `knowledge-assistant/`, e.g. `data/raw/x.pdf` |
| `title` | `text` not null | |
| `source_type` | `text` not null | one of `pdf`, `docx`, `md`, `confluence`, `sharepoint` (CHECK constraint) |
| `department` | `text` not null | |
| `access_groups` | `text[]` not null | at least one group, from `access-model.md` |
| `sha256` | `text` not null UNIQUE | hash of the raw file bytes: the upsert key |
| `language` | `text` not null | ISO 639-1, e.g. `en` |
| `ingested_at` | `timestamptz` not null | default `now()` |
| `is_synthetic` | `boolean` not null | default `false` |

## `chunks`

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` PK | default `gen_random_uuid()` |
| `document_id` | `uuid` not null FK -> `documents(id)` ON DELETE CASCADE | |
| `chunk_index` | `integer` not null | 0-based within the document; UNIQUE (`document_id`, `chunk_index`) |
| `page_start` | `integer` not null | 1-based |
| `page_end` | `integer` not null | >= `page_start` |
| `content` | `text` not null | title-prefixed chunk text (see `chunking.md`) |
| `token_count` | `integer` not null | approximate, see `chunking.md` |
| `embedding` | `vector(768)` not null | from the `embed` alias in `models.md` |
| `content_tsv` | `tsvector` | `GENERATED ALWAYS AS (to_tsvector('english', content)) STORED` |
| `access_groups` | `text[]` not null | copied from the document, for fast filtering |
| `metadata` | `jsonb` not null | default `'{}'`; e.g. `{"section": "...", "source_path": "..."}` |

## `ingestion_runs`

| Column | Type | Notes |
|---|---|---|
| `id` | `bigint` identity PK | |
| `started_at` | `timestamptz` not null | |
| `finished_at` | `timestamptz` | null while running |
| `docs_seen` | `integer` not null | default 0 |
| `docs_loaded` | `integer` not null | default 0 |
| `chunks_loaded` | `integer` not null | default 0 |
| `status` | `text` not null | `running`, `succeeded`, `failed` |
| `embedding_model` | `text` not null | the alias and the Ollama tag, e.g. `embed=ollama/nomic-embed-text` |

## Indexes

| Name | On | Kind |
|---|---|---|
| `chunks_embedding_hnsw` | `chunks.embedding` | HNSW, `vector_cosine_ops` |
| `chunks_content_tsv_gin` | `chunks.content_tsv` | GIN |
| `chunks_access_groups_gin` | `chunks.access_groups` | GIN |
| `chunks_document_id_idx` | `chunks.document_id` | btree |

Unique constraints also create indexes: `documents_sha256_key`, `chunks_document_id_chunk_index_key`.

## Access filter (how readers must query)

Every read of `chunks` filters with `WHERE access_groups && :user_groups` (array overlap) **before**
ranking reaches the LLM. See `access-model.md`.

## Database roles

| Role | Used by | Rights |
|---|---|---|
| `POSTGRES_USER` from `.env` (owner) | ingestion CLI, schema migrations, the dev-mode `api` | everything |
| `rag_reader` | the `api` container in hosted mode (deployment stage `02_hardening`, D29) | `CONNECT`, `USAGE` on `public`, `SELECT` on `documents` and `chunks` only; `default_transaction_read_only = on`; no superuser, createrole, createdb, replication or bypassrls |

`infra/db/hosted_reader.sql` creates or updates `rag_reader` (idempotent). `_tools/hosting.py apply-reader` runs it
as the owner with the password from `.env` `RAG_READER_PASSWORD`, sent on stdin (`./host.sh up` and the deployer
call it). A new table the API must read needs a `GRANT SELECT` there.
