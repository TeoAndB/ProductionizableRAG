pass

# 04_parse-chunk - check (2026-12-06 13:45 UTC)

Command: `.venv/bin/python _tools/check_chunks.py`

| Check | Result | Detail |
|---|---|---|
| 20 lines validate as ChunkRecord | ok | all valid |
| every manifest doc has >= 1 chunk | ok | 6/6 docs |
| contiguous chunk_index | ok | ok for all chunks |
| title prefix | ok | ok for all chunks |
| no empty chunk | ok | ok for all chunks |
| body <= 440 words | ok | ok for all chunks |
| word_count matches body | ok | ok for all chunks |
| pages within document | ok | ok for all chunks |
| labels equal manifest | ok | ok for all chunks |
| no header/footer boilerplate | ok | ok for all chunks |
| word_range matches body | ok | ok for all chunks |
| chunks cover every parsed word | ok | ok for all chunks |

Person spot-check of `spot_check.md` (5 chunks, seed 42): **OK, read and approved by Teodora Andreea 2026-12-06**.
Accepted as is: the page-1 site-menu line in SKAT chunk 0, markdown marks in synthetic chunks.
