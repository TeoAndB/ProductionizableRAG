---
stage: ingestion/02_schema
status: checked
check: pass
date: 2026-12-06
---
# 02_schema - report

## Plan
- Write `infra/db/init/001_schema.sql` from `_shared/db-schema.md`: idempotent DDL (`IF NOT EXISTS`),
  `vector` extension, three tables, CHECK constraints, HNSW/GIN/btree indexes.
- Apply it to the running DB through the read-only init mount (`psql -f /docker-entrypoint-initdb.d/...`),
  twice, to prove idempotency.
- Write `src/rag/common/db.py`: SQLAlchemy 2 typed models (`Document`, `Chunk`, `IngestionRun`) with
  pgvector `Vector(768)`, a computed `content_tsv`, engine + session factory from settings.
- Write `_tools/check_schema.py` that parses the tables in `db-schema.md` (so the contract stays the one
  source) and compares columns, types, nullability, the generated column, indexes, vector dim, and the
  SQLAlchemy metadata against the live DB.

## What was built
| File | Purpose |
|---|---|
| `infra/db/init/001_schema.sql` | idempotent DDL: `vector` extension, `documents`, `chunks`, `ingestion_runs`, CHECKs, 4 indexes |
| `src/rag/common/db.py` | SQLAlchemy 2 typed models (`Document`, `Chunk`, `IngestionRun`), `get_engine()`, `get_sessionmaker()` |
| `_tools/check_schema.py` | parses `_shared/db-schema.md` and compares it (and the models) with the live catalog |

## Results
- Applied twice to the running DB: first run created 3 tables + 4 indexes, second run only `already exists, skipping` notices (idempotent).
- Fresh-volume test: a throwaway `pgvector/pgvector:pg16` container (`--rm`, anonymous volume) with the init
  mount ran `001_schema.sql` on first start and ended with 3 tables, 9 indexes (3 PK + 2 unique + 4 contract).
- Live catalog: `documents` 10 columns, `chunks` 11, `ingestion_runs` 8; `embedding vector(768)`;
  `content_tsv` generated stored; HNSW `vector_cosine_ops`, 2 GIN, 1 btree.

## Decisions made in this stage
| Decision | Why | Governance ref |
|---|---|---|
| Extra integrity constraints beyond the plan: `source_type` CHECK, non-empty `access_groups` on both tables, `page_end >= page_start`, `page_start >= 1`, `status` CHECK | A document or chunk with no access group would be invisible or, worse, mis-filtered; cheap to enforce in the DB | D11 |
| Added `chunks_document_id_idx` (btree) and a named UNIQUE (`document_id`, `chunk_index`) | Stage 05 deletes and re-inserts a document's chunks; the FK lookup needs an index | none (recorded in `db-schema.md`) |
| `ingestion_runs.id` is `bigint` identity (plan gave no type) | append-only run log, no need for uuids | none |
| Python attribute `Chunk.metadata_` maps to column `metadata` | `metadata` is reserved on SQLAlchemy declarative classes | none |
| Check parses the markdown contract rather than hard-coding columns | one home per fact: changing `db-schema.md` without the SQL makes the check fail | invariant 8 |

## Check
Command: `.venv/bin/python _tools/check_schema.py` -> `check.md` first line: `pass` (attempt 1).

## For the next stage
- Insert documents with `access_groups` non-empty and `source_type` in the CHECK list.
- Re-loading a document = delete its chunks (FK cascade also works) and insert, in one transaction.
