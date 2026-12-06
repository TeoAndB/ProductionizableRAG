---
stage: core-ai-service/03_retrieval
status: signed
check: pass (script); signed off by the tech lead 2026-12-06
date: 2026-12-06
---
# 03_retrieval - report

## Plan
- One SQL statement: vector top-50 + keyword top-50, each with `access_groups && :groups` **inside** its own
  sub-query, fused with Reciprocal Rank Fusion (k = 60), as the plan says.
- A second, independent guard in Python, so a broken filter fails loudly instead of leaking.
- Measure on the golden set against the manifest's approved labels (not against the retrieval code).

## What was built
| File | Purpose |
|---|---|
| `src/rag/service/retrieval.py` | `retrieve(question, user_groups, k=5) -> list[RetrievedChunk]`; `normalize_groups()` (trim, lowercase, always `all-employees`); `AccessViolationError` |
| `src/rag/common/settings.py` | + `retrieval_top_k` (5), `retrieval_candidates` (50), `rrf_k` (60) |
| `tests/unit/test_retrieval_unit.py` | 5 tests, no containers: group rules, empty question, parameters sent to SQL, the Python guard |
| `tests/integration/test_retrieval.py` | 7 tests on the live stack (skipped when it is down): all-employees never sees a restricted chunk for any golden question, a group unlocks its document, the D18 information barrier, unknown groups grant nothing, ranking order, hostile input (`'; DROP TABLE chunks; --`), exact words found by the keyword side |
| `_tools/check_retrieval.py` | the stage check |

`RetrievedChunk`: `chunk_id, document_title, source_path, page_start, page_end, content, score, vector_rank,
text_rank` (the two ranks show which search found the chunk; useful in traces, stage 06).

## Results
- Check passed (2026-12-06 20:25 UTC): **hit@5 = 14/14 (1.00)**, threshold 0.8. Vector search alone: 12/14.
- **skat-06 and skat-07, the two misses of the ingestion baseline, are now found** (ranks 2 and 4): the vector
  side ranks them 7th and 12th, the keyword side 1st and 2nd.
- **0 leaks** across 20 golden items as their callers, the 20 questions as `all-employees` only with every chunk
  returned (not only the top 5), and the 4 `deny-*` items scanned for their `must_not_contain` phrases.
- Latency (warm): **p50 28 ms, p95 35 ms** per retrieval; embedding the question is 24 ms of that, SQL 4 ms.
  The first call after the chat model was used takes up to 26 s: Ollama keeps 2 models loaded
  (`OLLAMA_MAX_LOADED_MODELS=2`), and loading the embedding model again on the 4 GB GPU is slow.
- Tests: 28 pass (16 before + 5 unit + 7 integration). Ruff clean.

**Mutation tests (to prove the checks can fail):**
1. Access filter deleted from the SQL: the Python guard raised `AccessViolationError`; nothing was returned.
2. Caller's groups widened behind the API's back: the check failed with 125 leaks.

## Decisions made in this stage
| Decision | Why | Governance ref |
|---|---|---|
| **Keyword side ranks by word rarity (IDF-weighted match), not by Postgres `ts_rank`** (the plan said `ts_rank`) | `ts_rank` ignores how common a word is. Every SKAT chunk contains "share", "company" and "trade", so `ts_rank` put the phone-number chunk 15th of 16 (tried all 7 normalization options). Weighting each matched word by ln(1 + N / chunks containing it) puts it 1st-2nd. It is BM25's main idea without the term-frequency and length parts. | plan stage 03 (deviation, this row) |
| Keyword query ORs the question's words | an AND query (`plainto_tsquery`) needs every word of a natural question in one chunk, so it almost never matches | none |
| Word counts from `ts_stat` over all chunks, at query time | 4 ms at 20 chunks. A large corpus needs a word-count table refreshed by ingestion (a schema change, so a tech lead decision later). Counts over all chunks affect only ranking, never which chunks a caller can see. | follow-up for scale |
| Python guard re-checks every returned chunk's groups | defence in depth: if a future SQL edit drops the filter, the request fails instead of leaking | risk register (filter bypass) |
| pgvector `hnsw.iterative_scan = relaxed_order` | with a filter, a plain HNSW scan can return fewer than k rows on a large table; 0.8's iterative scan keeps going | none |
| Retrieval always returns the top k, even for unrelated questions | deciding relevance is the `grade` node's job (stage 04); retrieval only ranks what the caller may read | D27 |

## Check
Command: `.venv/bin/python _tools/check_retrieval.py` -> `check.md` first line: `pass` (5/5).

## For the next stage
- `retrieve(question, user_groups)` is the only way the graph reads chunks; the `retrieve` node calls it.
- Unrelated questions still get 5 chunks (e.g. the weather question gets SKAT chunks): the `grade` node must
  reject them so the answer becomes `general_knowledge` (D27).
- Keep the embedding model warm, or expect a reload after chat calls (see latency above).
