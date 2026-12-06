---
stage: ingestion/04_parse-chunk
status: checked
check: pass
date: 2026-12-06
---
# 04_parse-chunk - report

## Plan
- `src/rag/common/schemas.py`: Pydantic `ManifestEntry`, `ChunkRecord` (one definition, reused by stage 05).
- `parse.py`: pypdf text per page; drop lines repeated on >= half the pages (digits normalised); re-join
  line-end hyphenation; markdown without frontmatter, with section headings tracked; docx via python-docx.
- `chunk.py`: 400-word windows, 60 overlap, short tail merged, page_start/page_end per chunk, title prefix,
  approximate token_count (all from `_shared/chunking.md`).
- `cli.py` (`typer`): `ingest parse --manifest ... --out ...`; unit tests for cleaning and chunking.
- `_tools/check_chunks.py`: coverage, size limits, pages, groups vs manifest, no boilerplate, schema validation;
  report gets per-doc stats and 5 random chunks for the person spot-check.

## What was built
| File | Purpose |
|---|---|
| `src/rag/common/schemas.py` | Pydantic `ManifestEntry`, `ChunkRecord` (shared with stage 05) |
| `src/rag/ingestion/parse.py` | pypdf per page + boilerplate/hyphenation cleaning; markdown (frontmatter stripped, sections); docx |
| `src/rag/ingestion/chunk.py` | 400/60 word windows, short-tail merge, pages, title prefix, approx tokens, `word_range` metadata |
| `src/rag/ingestion/cli.py` | `ingest parse` (and the `ingest load` entry used by stage 05) |
| `tests/unit/test_parse_chunk.py` | 6 tests: boilerplate, hyphenation, window edges 39/40/400/410/439/440/800, invariants for n=40..2999, pages |
| `_tools/check_chunks.py` | the stage check; also writes `stats.md` and `spot_check.md` |
| `output/chunks.jsonl` | 20 `ChunkRecord` lines |

## Results
Command: `poetry run ingest parse --manifest data/manifest.yaml --out pipelines/ingestion/stages/04_parse-chunk/output/chunks.jsonl` (0.77 s).

| Document | Pages | Words | Chunks | Min / avg / max words |
|---|---|---|---|---|
| SKAT PDF | 17 | 5,010 | 15 | 250 / 390 / 400 |
| 5 synthetic docs | 1 each | 250-360 | 1 each | 250-360 |
| **Total** | | **6,593** | **20** | max 400 (limit 440) |

Full table: [stats.md](stats.md). The SKAT PDF had 2 boilerplate patterns removed (print header with
date/time, footer URL with `N/17`); the next most repeated line occurs on 3/17 pages, well under the 50% rule.
Unit tests: 6 passed. `ruff check` and `ruff format --check`: clean (whole `src/`, `tests/`, `_tools/check_*`).

### Agent first read of the 5 sampled chunks ([spot_check.md](spot_check.md))
- No split words, no header/footer residue, curly quotes intact; de-hyphenation works ("information", "necessary").
- Page ranges are plausible (tax-rate text on pages 8-9, dissolution example on pages 9-11).
- Minor, left as is: page 1 keeps the site breadcrumb "Skat.dk Individuals Shares and securities Tax on
  shares English Dansk" (appears once, so not boilerplate by the rule).
- Minor, left as is: markdown chunks keep `#`/`**` syntax (plan: ".md as-is"). Harmless for full-text
  search; could be stripped later if retrieval quality suffers.
- "if the we have received" in chunk 0 is a typo in the source page, not a parsing error.

## Decisions made in this stage
| Decision | Why | Governance ref |
|---|---|---|
| Short-tail rule restated as "last window adds < 40 new words -> merge" (in `chunking.md` too) | with a 60-word overlap the literal "last window < 40 words" can never happen | none (factory updated) |
| Boilerplate = normalised line on >= 50% of pages | generic (no SKAT-specific strings in code); verified it removes exactly the 2 print artefacts | none |
| `metadata.word_range` stored per chunk | lets the check prove every parsed word is covered and each body matches the parse | none |
| Markdown/docx pages = 1, `metadata.section` = nearest heading | they have no pages; the section gives the citation something finer | `chunking.md` |
| ruff B008 exempted for `typer.Option` | typer's documented idiom | none |

## Check
Command: `.venv/bin/python _tools/check_chunks.py` -> `check.md` first line: `pass` (attempt 1).
- Mutation tests (then restored): a footer URL injected into a chunk body -> `fail: ... no header/footer
  boilerplate ...`; a changed access group -> `fail: ... labels equal manifest ...`. The check is not vacuous.
- Person spot-check of the 5 sampled chunks: agent first read above; the human read is listed in `REVIEW.md`.

## For the next stage
- `output/chunks.jsonl`: 20 lines, 6 distinct `doc_sha256`; labels already copied onto every record.
- Expected rows after stage 05: 6 `documents`, 20 `chunks`.
