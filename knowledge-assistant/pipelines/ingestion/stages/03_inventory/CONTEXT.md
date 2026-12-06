# 03_inventory - decide what goes in, and who may see it

One job: list every source document in `data/manifest.yaml` with its access labels, adding synthetic
finance documents so access control can be tested.

## Inputs
- Working (this run): `data/raw/`
- Reference (every run): `_shared/access-model.md`
- Reference (every run): `_shared/db-schema.md` (the `documents` columns the manifest must fill)

Do NOT load: the PDF's full text (title and page count are enough), chunking rules, later stages.

## Process
1. If an input is missing or empty, stop and say which.
2. Draft 5 **synthetic** markdown documents into `data/raw/synthetic/`. Each starts with the banner
   `> SYNTHETIC: generated for demo`, has YAML frontmatter (`title`, `is_synthetic: true`), and contains
   a few unique, checkable facts (amounts, dates, names) so retrieval can be verified:
   - `trading-desk-limits.md` -> `[trading-desk, compliance]`
   - `investment-committee-memo-q3.md` -> `[investment-committee, compliance]`
   - `market-abuse-policy.md` -> `[all-employees]`
   - `best-execution-procedure.md` -> `[trading-desk, compliance]`
   - `compliance-review-2026-h1.md` -> `[compliance]` (tests the compliance-only label)
3. Write the labels, the human decision, into `data/labels.yaml` (one entry per raw file: `department`,
   `access_groups`, `language`). The SKAT PDF -> `department: tax`, `access_groups: [all-employees]`.
4. Run `.venv/bin/python _tools/build_manifest.py` to generate `data/manifest.yaml` (never hand-edited):
   one entry per raw file (`path`, `title`, `source_type`, `department`, `access_groups`, `sha256`,
   `language`, `is_synthetic`). Titles come from PDF metadata / markdown frontmatter; hashes are computed.
5. Write the docs x groups table into the report.

## Outputs
- `data/labels.yaml` (human-edited), `data/manifest.yaml` (generated)
- `report.md` -> `output/` (table of docs x groups)

## Check
**Person.** The tech lead reads the docs x groups table and approves every access label (the GDPR/RBAC
decision). They write `output/check.md`: `pass, approved by <name> <date>`. While the reviewer is
away the agent writes `provisional: awaiting human review` and lists the table in `REVIEW.md`.
A script pre-check also runs: `.venv/bin/python _tools/build_manifest.py --verify` (every raw file listed,
hashes match, every group exists in the access model).
