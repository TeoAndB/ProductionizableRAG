# Ingestion pipeline - from raw documents to vectors in Postgres

The flow in one line: **bring up the stores -> lay down the schema -> decide what goes in and who may see
it -> cut it into chunks -> embed and load -> write the questions that prove it worked.**

Runs once, locally. Plan of record: `../plans/knowledge_ingestion_icm_plan.md` (repo root).

| Stage | Job | Check |
|---|---|---|
| [01_infra](stages/01_infra/CONTEXT.md) | run Postgres+pgvector, Ollama, LiteLLM in containers | script `_tools/check_infra.py` |
| [02_schema](stages/02_schema/CONTEXT.md) | create tables and indexes from the data contract | script `_tools/check_schema.py` |
| [03_inventory](stages/03_inventory/CONTEXT.md) | manifest of raw + synthetic docs with access labels | **person** (tech lead approves labels) |
| [04_parse-chunk](stages/04_parse-chunk/CONTEXT.md) | PDF/MD/DOCX to `chunks.jsonl` with pages | script `_tools/check_chunks.py` + person spot-check |
| [05_embed-load](stages/05_embed-load/CONTEXT.md) | embed via LiteLLM, upsert idempotently | script `_tools/check_load.py` |
| [06_golden-set](stages/06_golden-set/CONTEXT.md) | evaluation questions with expected sources | **person** (tech lead confirms answers) |

Each stage's `CONTEXT.md` holds its inputs, process, outputs and check. Paths are relative to the
workspace root (`knowledge-assistant/`), where every command runs.

Factory: `_shared/*.md` (each contract names only the files it needs).
Product: each stage's `output/` (`report.md` from `_templates/stage-report.md`, `check.md`), plus
`infra/`, `src/`, `data/manifest.yaml`, `eval/golden_set.yaml`.

A stage is complete when `output/check.md` starts with `pass` (or `provisional: awaiting human review`
for a person check done while the reviewer was away). One commit per completed stage:
`stage(ingestion/NN): <summary>`.
