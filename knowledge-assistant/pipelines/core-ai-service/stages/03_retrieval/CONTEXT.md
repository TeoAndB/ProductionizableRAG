# 03_retrieval - hybrid search with the access filter

One job: return the top-k chunks for a question, drawn **only** from chunks the caller's groups may read, by
combining vector search and full-text search.

## Inputs
- Working (this run): `pipelines/core-ai-service/stages/02_model-gateway/output/report.md`
- Reference (every run): `_shared/db-schema.md` (tables, indexes, the access filter rule)
- Reference (every run): `_shared/access-model.md` (groups; every caller holds `all-employees`)
- Reference (every run): `_shared/models.md` (embedding alias, `search_query:` prefix)
- Reference (every run): `_shared/coding-standards.md`
- Reference (every run): `eval/golden_set.yaml` (the measuring stick: hit@5 and leaks)
- Reference (every run): `src/rag/common/embeddings.py`, `src/rag/common/db.py`
- Plan section: `../plans/core_ai_service_icm_plan.md`, stage 03

Do NOT load: LangGraph or prompts (stage 04), the API routes (stage 05), Langfuse, the ingestion stages.

## Process
1. If an input is missing or empty, stop and say which.
2. `src/rag/service/retrieval.py`:
   - `normalize_groups()`: trims and lowercases, always adds `all-employees` (access-model rule 1).
   - One SQL statement: a vector top-50 (`embedding <=> :qvec`) and a full-text top-50 (`ts_rank_cd` on
     `content_tsv`, any query word may match), each with **`WHERE access_groups && :groups` inside the
     sub-query**, fused with Reciprocal Rank Fusion (k = 60), joined to `documents` for title and path.
   - pgvector 0.8 iterative index scan, so the filter cannot starve the HNSW result on a large table.
   - A second guard in Python: any returned chunk whose groups don't overlap the caller's raises an error.
   - Returns `RetrievedChunk(chunk_id, document_title, source_path, page_start, page_end, content, score,
     vector_rank, text_rank)`.
3. Settings: `retrieval_top_k` (5), `retrieval_candidates` (50), `rrf_k` (60).
4. Tests: `tests/unit/test_retrieval_unit.py` (group rules, no containers) and
   `tests/integration/test_retrieval.py` (live Postgres + embeddings; skipped when the stack is down).

## Outputs
- `report.md` -> `output/`
- `check.md` -> `output/`

## Check
Run `.venv/bin/python _tools/check_retrieval.py`: ruff, unit and integration tests; on the golden set,
**hit@5 ≥ 0.8** for the 14 answerable items (right document, a chunk covering the expected page) and **0 leaks**:
no returned chunk outside the caller's groups for any item, no chunk of the protected document and none of its
`must_not_contain` phrases for the 4 `deny-*` items, and the same with every golden question asked as
`all-employees` only. Also reports vector-only vs hybrid hit@5 and retrieval latency. Writes `check.md`.
Then the **tech lead signs off** the stage.
