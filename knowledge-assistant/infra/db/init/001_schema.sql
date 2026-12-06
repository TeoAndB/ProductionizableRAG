-- Knowledge assistant schema. Source of truth: _shared/db-schema.md (the data contract).
-- Idempotent: safe to run on a fresh volume (docker-entrypoint-initdb.d) and on a running DB.
-- Change this file and src/rag/common/db.py together, then run _tools/check_schema.py.

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS documents (
    id            uuid        PRIMARY KEY DEFAULT gen_random_uuid(),
    source_path   text        NOT NULL,
    title         text        NOT NULL,
    source_type   text        NOT NULL
                  CONSTRAINT documents_source_type_check
                  CHECK (source_type IN ('pdf', 'docx', 'md', 'confluence', 'sharepoint')),
    department    text        NOT NULL,
    access_groups text[]      NOT NULL
                  CONSTRAINT documents_access_groups_nonempty CHECK (cardinality(access_groups) >= 1),
    sha256        text        NOT NULL CONSTRAINT documents_sha256_key UNIQUE,
    language      text        NOT NULL,
    ingested_at   timestamptz NOT NULL DEFAULT now(),
    is_synthetic  boolean     NOT NULL DEFAULT false
);

CREATE TABLE IF NOT EXISTS chunks (
    id            uuid        PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id   uuid        NOT NULL REFERENCES documents (id) ON DELETE CASCADE,
    chunk_index   integer     NOT NULL,
    page_start    integer     NOT NULL CONSTRAINT chunks_page_start_positive CHECK (page_start >= 1),
    page_end      integer     NOT NULL,
    content       text        NOT NULL,
    token_count   integer     NOT NULL,
    embedding     vector(768) NOT NULL,
    content_tsv   tsvector    GENERATED ALWAYS AS (to_tsvector('english', content)) STORED,
    access_groups text[]      NOT NULL
                  CONSTRAINT chunks_access_groups_nonempty CHECK (cardinality(access_groups) >= 1),
    metadata      jsonb       NOT NULL DEFAULT '{}'::jsonb,
    CONSTRAINT chunks_document_id_chunk_index_key UNIQUE (document_id, chunk_index),
    CONSTRAINT chunks_page_order CHECK (page_end >= page_start)
);

CREATE TABLE IF NOT EXISTS ingestion_runs (
    id              bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    started_at      timestamptz NOT NULL,
    finished_at     timestamptz,
    docs_seen       integer     NOT NULL DEFAULT 0,
    docs_loaded     integer     NOT NULL DEFAULT 0,
    chunks_loaded   integer     NOT NULL DEFAULT 0,
    status          text        NOT NULL
                    CONSTRAINT ingestion_runs_status_check CHECK (status IN ('running', 'succeeded', 'failed')),
    embedding_model text        NOT NULL
);

CREATE INDEX IF NOT EXISTS chunks_embedding_hnsw
    ON chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS chunks_content_tsv_gin
    ON chunks USING gin (content_tsv);
CREATE INDEX IF NOT EXISTS chunks_access_groups_gin
    ON chunks USING gin (access_groups);
CREATE INDEX IF NOT EXISTS chunks_document_id_idx
    ON chunks USING btree (document_id);
