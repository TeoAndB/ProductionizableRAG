---
stage: ingestion/05_embed-load
status: checked
check: pass
date: 2026-12-06
---
# 05_embed-load - report

## Plan
- `src/rag/common/embeddings.py`: OpenAI SDK on the LiteLLM proxy, alias `embed`, batches of 32,
  `search_document:` / `search_query:` prefixes, tenacity retry (3 attempts, exponential) on connection,
  timeout and 5xx errors only; dimension asserted = 768.
- `src/rag/ingestion/load.py`: one `ingestion_runs` row per run; per document: embed first (outside the
  transaction), then one transaction: upsert `documents` by `sha256` (id kept), delete its chunks,
  insert the new chunks with `access_groups` copied.
- `_tools/check_load.py`: counts vs JSONL, 0 null embeddings, labels on rows, a second load leaves counts
  and document ids unchanged, 3 smoke queries (expected doc in top 3, searched with all groups so documents
  compete), an access test (`[all-employees]` never sees `trading-desk-limits.md`), report numbers.

## What was built
| File | Purpose |
|---|---|
| `src/rag/common/embeddings.py` | OpenAI SDK -> LiteLLM `embed`; batches of 32; prefixes; tenacity retry on transport errors only; dim check; model label read from `infra/litellm/config.yaml` |
| `src/rag/ingestion/load.py` | run row; per doc: embed, then one transaction (upsert by sha256, delete chunks, insert chunks) |
| `src/rag/ingestion/cli.py` | `ingest load --chunks ...` |
| `_tools/check_load.py` | the stage check (counts, idempotency, smoke queries, access) |

## Results
Command: `poetry run ingest load --chunks pipelines/ingestion/stages/04_parse-chunk/output/chunks.jsonl`

| Metric | Value |
|---|---|
| documents loaded | **6** (1 PDF, 5 synthetic) |
| chunks loaded | **20**, 0 null embeddings, all `vector(768)` |
| embedding model | `embed=ollama/nomic-embed-text` (CPU) |
| duration, first load | 10.55 s total, of which 10.31 s embedding (~0.5 s per chunk on CPU) |
| duration, second load (check) | 9.2 s; counts and document ids unchanged |
| `ingestion_runs` | run 1 and run 2, both `succeeded`, 6 seen / 6 loaded / 20 chunks |
| RAM during load | litellm 1.00 GiB, ollama 452 MiB, postgres 50 MiB; host ~660 MiB available |

Smoke queries (cosine distance, searched with all four groups so all documents compete): the expected
document ranked **#1** in all three cases. The VaR question ranked `compliance-review-2026-h1.md` second,
which is right: that review discusses the same VaR breach.

## Decisions made in this stage
| Decision | Why | Governance ref |
|---|---|---|
| Embed before opening the per-document transaction | keeps transactions short; a failed embed leaves the previous version of that doc intact | none |
| One transaction per document, not per run | a failure part-way keeps earlier docs loaded; the run row records `failed` and the counts reached | none |
| Documents missing from the JSONL are not deleted | the plan defines upsert, not sync; deletion of retired docs is a later decision (data engineer's connectors) | REVIEW |
| Smoke queries searched with all groups | with only `all-employees` the SKAT query would be trivially right (2 docs visible) | none |
| `embedding_model` read from the LiteLLM config, not hard-coded | one home for alias -> model (`models.md`, D4) | D4, D6 |
| Third smoke query: best-execution "how many quotes" (plan named only the SKAT one) | covers a second restricted doc | none |

## Check
Command: `.venv/bin/python _tools/check_load.py` -> `check.md` first line: `pass` (attempt 1).
Before the first run, a self-review found that the label comparison in the draft check compared a value with
itself (always true); fixed so DB groups are compared with the JSONL before the check was ever run.

## For the next stage
- The knowledge base is queryable: `chunks.embedding <=> :qvec` with `WHERE access_groups && :groups`,
  query embedded with the `search_query: ` prefix (`rag.common.embeddings.embed_query`).
- Golden-set pages come from `chunks.jsonl` (`page_start`/`page_end`).
