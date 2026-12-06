# 06_golden-set - write the questions that prove it worked

One job: write 15-20 evaluation questions with expected answers, sources, pages and groups.

## Inputs
- Working (this run): `data/manifest.yaml`
- Working (this run): `pipelines/ingestion/stages/04_parse-chunk/output/chunks.jsonl` (read by `grep`
  or per document, not whole: it is larger than the context budget)
- Reference (every run): `_shared/access-model.md`

Do NOT load: the database, the embedding code, the core-ai-service plan beyond its stage 08 thresholds.

## Process
1. If an input is missing or empty, stop and say which.
2. Draft `eval/golden_set.yaml`: 15-20 items, each with `id`, `question`, `expected_answer` (short),
   `expected_doc` (manifest `path`, or null), `expected_page` (or null), `user_groups`, `expected_source` (`documents` | `general_knowledge`, D27), and for `deny-*` items
   `must_not_contain`. Cover: SKAT facts across several pages, each synthetic doc, questions from groups that may not see a
   doc, and out-of-scope questions ("what's the weather").
3. Run `.venv/bin/python _tools/check_golden.py`: schema valid, every expected answer's key phrase is
   found in a chunk of `expected_doc` whose pages cover `expected_page`, `deny-*` items are consistent
   with the manifest labels and their `must_not_contain` phrases are a real leak test.

## Outputs
- `eval/golden_set.yaml`
- `script_check.md` -> `output/` (the script pre-check verdict and question table)
- `report.md` -> `output/` (counts by type, the question table)

## Check
**Person.** The tech lead confirms each expected answer is actually in the cited doc and page, then writes
`output/check.md`: `pass, approved by <name> <date>`. This set is the acceptance test for the Core AI
Service (its stage 08). While the reviewer is away the agent writes `provisional: awaiting human
review` and lists every question with its expected page in `REVIEW.md`.
