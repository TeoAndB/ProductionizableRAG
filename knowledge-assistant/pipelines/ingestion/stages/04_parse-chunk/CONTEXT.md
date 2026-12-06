# 04_parse-chunk - turn documents into chunks

One job: parse every manifest document and cut it into page-tracked chunks in `chunks.jsonl`.

## Inputs
- Working (this run): `data/manifest.yaml`
- Working (this run): `data/raw/`
- Reference (every run): `_shared/chunking.md`
- Reference (every run): `_shared/coding-standards.md`

Do NOT load: the database schema, models, the raw PDF's full text into context (the code reads it).

## Process
1. If an input is missing or empty, stop and say which.
2. `src/rag/common/schemas.py`: `ManifestEntry`, `ChunkRecord` (Pydantic).
3. `src/rag/ingestion/parse.py`: PDF via `pypdf` (text per page, header/footer stripping,
   de-hyphenation), `.md` as-is, `.docx` via `python-docx`.
4. `src/rag/ingestion/chunk.py`: follow `chunking.md`, keeping page numbers.
5. `src/rag/ingestion/cli.py` (`typer`): `ingest parse`. Unit tests in `tests/unit/`.
6. Run `poetry run ingest parse --manifest data/manifest.yaml --out pipelines/ingestion/stages/04_parse-chunk/output/chunks.jsonl`.

## Outputs
- `chunks.jsonl` -> `output/` (one `ChunkRecord` per line)
- `report.md` -> `output/` (chunks per doc, min/avg/max words, 5 random chunks for the spot-check)

## Check
Run `.venv/bin/python _tools/check_chunks.py`: every manifest doc has >= 1 chunk, no chunk is empty or
over 440 body words, every chunk has pages and access_groups equal to its manifest entry, no
header/footer boilerplate survives, and every line validates against `ChunkRecord`. Writes
`output/check.md`. Then a person reads the 5 sampled chunks in the report for broken text (the agent
does a first read and notes it; the person's read is listed in `REVIEW.md` while they are away).
