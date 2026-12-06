pass

# 02_schema - check (2026-12-06 13:40 UTC)

Command: `.venv/bin/python _tools/check_schema.py` (contract parsed from `_shared/db-schema.md`)

| Check | Result | Detail |
|---|---|---|
| table documents: 10 columns | ok | match |
| table chunks: 11 columns | ok | match |
| table ingestion_runs: 8 columns | ok | match |
| content_tsv is GENERATED STORED | ok | attgenerated='s' |
| embedding dim = 768 | ok | vector(768) |
| index chunks_embedding_hnsw | ok | create index chunks_embedding_hnsw on public.chunks using hnsw (embedding vector_cosine_ops) |
| index chunks_content_tsv_gin | ok | create index chunks_content_tsv_gin on public.chunks using gin (content_tsv) |
| index chunks_access_groups_gin | ok | create index chunks_access_groups_gin on public.chunks using gin (access_groups) |
| index chunks_document_id_idx | ok | create index chunks_document_id_idx on public.chunks using btree (document_id) |
| unique documents_sha256_key | ok | create unique index documents_sha256_key on public.documents using btree (sha256) |
| unique chunks_document_id_chunk_index_key | ok | create unique index chunks_document_id_chunk_index_key on public.chunks using btree (document_id, chunk_index) |
| SQLAlchemy models match DB | ok | 3 tables match |
