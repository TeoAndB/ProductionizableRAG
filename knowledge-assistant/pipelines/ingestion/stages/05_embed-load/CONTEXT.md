# 05_embed-load - vectorize and write to PostgreSQL

One job: embed every chunk through the LiteLLM `embed` alias and load documents + chunks idempotently.

## Inputs
- Working (this run): `pipelines/ingestion/stages/04_parse-chunk/output/chunks.jsonl`
- Reference (every run): `_shared/models.md`
- Reference (every run): `_shared/db-schema.md`
- Reference (every run): `_shared/coding-standards.md`

Do NOT load: the raw documents, the manifest (the JSONL carries the labels), chunking rules.

## Process
1. If an input is missing or empty, stop and say which.
2. `src/rag/common/embeddings.py`: OpenAI SDK client on the proxy, `model="embed"`, batches of 32,
   `tenacity` retry (3 attempts, exponential backoff), `search_document:` prefix (see `models.md`).
3. `src/rag/ingestion/load.py`: per document, in one transaction: upsert `documents` by `sha256`,
   delete its `chunks`, insert the new ones (with `access_groups` copied). Write one `ingestion_runs` row.
4. Add `ingest load` to the CLI and run
   `poetry run ingest load --chunks pipelines/ingestion/stages/04_parse-chunk/output/chunks.jsonl`.

## Outputs
- `report.md` -> `output/` (rows loaded, duration, embedding model)

## Check
Run `.venv/bin/python _tools/check_load.py`:
- `count(chunks)` = lines in `chunks.jsonl`, 0 null embeddings, `count(documents)` = docs in the JSONL
- a second load leaves the counts (and document ids) unchanged (idempotency)
- 3 smoke queries return the expected doc in the top 3, e.g. "deadline for SKAT to receive information
  about share purchases" -> SKAT doc
- one smoke query run with `groups=[all-employees]` does **not** return `trading-desk-limits.md`
Writes `output/check.md`.
