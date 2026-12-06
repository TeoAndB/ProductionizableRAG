# Chunking - size, overlap, pages, cleaning

Implemented in `src/rag/ingestion/parse.py` and `chunk.py`; checked by `_tools/check_chunks.py`.
Pattern borrowed from the course's `text_chunker.py` (word windows with overlap), plus page tracking.

## Parsing and cleaning

- **PDF** (`pypdf`): text per page. Then:
  - Drop repeated header/footer lines: a line (digits normalised to `#`) that appears on at least half
    the pages is boilerplate. The SKAT PDF has a browser print header (`12/5/26, 4:57 PM ... Buying and
    selling shares and securities`) and a footer (`https://skat.dk/... N/17`) on every page.
  - Re-join words split by a line-end hyphen (`in-\nformation` -> `information`).
  - Collapse runs of whitespace.
- **Markdown** (`.md`): as-is, YAML frontmatter removed. The whole file is page 1. The nearest `#`
  heading above a chunk's first word goes in `metadata.section`.
- **DOCX** (`python-docx`): paragraph text in order; the whole file is page 1.

## Chunks

| Rule | Value |
|---|---|
| window | **400 words** of body text |
| overlap | **60 words** (step = 340) |
| boundary | never cross a document boundary |
| short tail | if the last window adds fewer than 40 words beyond the previous chunk, those words are appended to the previous chunk instead (so a body is at most **439 words**; the check allows 440) |
| minimum | a chunk under **40 words** is dropped (only possible for a document shorter than 40 words) |
| pages | `page_start` = page of the first body word, `page_end` = page of the last body word (1-based) |
| prefix | `content` = `"<document title>\n\n<body>"` so each chunk carries its context |
| token_count | approximate: count of `\w+|[^\w\s]` matches in `content` (no tokenizer download needed) |

Words are `\S+` tokens; body text is re-joined with single spaces.

## Record shape (`ChunkRecord`, one JSON object per line of `chunks.jsonl`)

`doc_sha256`, `source_path`, `title`, `source_type`, `department`, `access_groups`, `language`,
`is_synthetic`, `chunk_index`, `page_start`, `page_end`, `content`, `word_count` (body words),
`token_count`, `metadata`. Defined once as a Pydantic model in `src/rag/common/schemas.py`.
