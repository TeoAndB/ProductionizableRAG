# RUN_SUMMARY - autonomous ingestion run, 2026-12-06

Run: the knowledge ingestion plan (`../plans/knowledge_ingestion_icm_plan.md`) executed as an ICM pipeline,
scaffold to stage 06, while the tech lead was away. Branch `ingestion-run`, 7 commits, **not pushed**.
Agent time: about 20 minutes of commits (14:35-14:50 local), plus reading and setup before them.
Result: **no stage blocked** (no `BLOCKED.md`). 4 script checks pass, 2 person checks are provisional.

## Per stage

| Stage | Check verdict | Commit | Key numbers |
|---|---|---|---|
| 00 scaffold | links.py: 0 broken | `b68f375` | 21 files: entry, contracts, 7 factory files, template, links.py, SKAT PDF copy |
| 01_infra | **pass** (attempt 2) | `5ef34b3` | 4 services up; models pulled in 33 s (274 MB + 986 MB); RAM: litellm 1.04 GiB, ollama 451 MiB, postgres 28 MiB |
| 02_schema | **pass** (attempt 1) | `78f726a` | 3 tables (10 / 11 / 8 columns), 4 contract indexes + 2 unique, `vector(768)`; fresh-volume init verified |
| 03_inventory | **provisional: awaiting human review** (script pre-check pass) | `88fc12c` | 6 docs: SKAT PDF (17 pages) + 5 synthetic; 4 access groups |
| 04_parse-chunk | **pass** (attempt 1) | `ac41363` | 6,593 words -> **20 chunks** (SKAT 15, synthetic 1 each), 250-400 words; parse 0.77 s; 6 unit tests pass |
| 05_embed-load | **pass** (attempt 1) | `6e59cf6` | **6 documents, 20 chunks** loaded, 0 null embeddings; load 10.55 s (embedding 10.31 s on CPU); reload 9.2 s, counts and ids unchanged; 3/3 smoke queries rank the expected doc #1; 0 leaks |
| 06_golden-set | **provisional: awaiting human review** (script pre-check pass) | `b41ccfc` | 20 items: 7 SKAT, 7 synthetic, 4 access refusals, 2 out of scope; baseline vector-only doc+page hit@5 = 12/14 = 0.86, 0 leaks |
| this summary + governance | - | see `git log -1` | `../project_governance.md` updated (instruction log, D12-D17, changelog) |

Only failure in the run: stage 01, attempt 1. LiteLLM was cgroup-OOM-killed on the first embedding call at
a 1 GiB limit (it idles at ~965 MiB). Fixed by raising its limit to 1.5 GiB. Attempt 2 passed.

## State left behind

- Containers **stopped** (not removed) at the end to give RAM back (host went from ~0.7 GB to ~2.1 GB
  available). Volumes kept: `knowledge-assistant_postgres_data` (the loaded data),
  `knowledge-assistant_ollama_models`. Restart: `docker compose -f infra/compose.yml --env-file .env up -d`.
- No Docker volume was deleted, nothing was pruned, no other containers were touched (two old `trainer`
  containers were already exited).
- `.env` (generated DB password and LiteLLM key, mode 600) is gitignored and not committed; `.env.example` is.
- Installed for the user: Poetry 2.5.2 in `~/.local/share/pypoetry/venv`, linked at `~/.local/bin/poetry` (D16).
  The project venv is `knowledge-assistant/.venv` (gitignored).
- Docker images pulled: `pgvector/pgvector:pg16` (456 MB), `ollama/ollama:latest` (5.14 GB),
  `ghcr.io/berriai/litellm:main-stable` (2.37 GB). Disk was 30 GB free before the run.

## Decisions made without you

Governance-level (logged in `../project_governance.md`, section 6):

| # | Decision |
|---|---|
| D12 | **CPU profile.** `nvidia-smi` fails (driver/library version mismatch: kernel module 580.178.04 vs NVML 580.196, needs a reboot), no `nvidia-ctk`, `docker --gpus all` exits 125. Models: `nomic-embed-text` + `qwen2.5:1.5b-instruct` only. GPU reservation moved to `infra/compose.gpu.yml`. |
| D13 | Person checks done while you're away say `provisional: awaiting human review`, never `pass`, and later stages proceed. |
| D14 | `project_governance.md` stays at the repo root (your instruction). This supersedes the plan's "move it". |
| D15 | Compose memory limits: postgres 512 MB, ollama 3 GB, litellm 1.5 GB, ollama-init 256 MB. Ollama is set to 1 parallel request and 1 loaded model. |
| D16 | Poetry installed into its own user venv. `poetry.toml` sets `use-poetry-python = true` because `/usr/bin/python` is Python 2 on this host. |
| D17 | Access labels live in `data/labels.yaml` (the one human-edited home). `data/manifest.yaml` is generated from it. A 5th synthetic doc (`compliance-review-2026-h1.md`, `[compliance]` only) tests the compliance-only label. |

Smaller decisions (each is recorded in its stage report):
- A separate `stage(ingestion/00)` commit for the scaffold, and a final non-stage commit for this summary.
- Contract paths are relative to the workspace root, so the same path works in `## Inputs` and in commands. Stated in `AGENTS.md`.
- The Ollama pull list is `OLLAMA_PULL_MODELS`, because `OLLAMA_MODELS` is Ollama's own models-directory variable.
- Ports are bound to 127.0.0.1. `LITELLM_LOCAL_MODEL_COST_MAP=True` so the proxy starts offline. `/health` probes `embed` in embedding mode.
- Schema extras beyond the plan: CHECK constraints (source_type, non-empty access_groups, page order, run status), a btree index on `chunks.document_id`, and `ingestion_runs.id` as bigint identity.
- Chunking: the short-tail rule now reads "the last window adds < 40 new words -> merge" (the literal rule could never fire). Boilerplate = a line on >= 50% of pages. `metadata.word_range` and `metadata.section` are stored on each chunk.
- Embedding prefixes `search_document:` / `search_query:` (nomic-embed-text's training format). The stored content has no prefix.
- One transaction per document. Embedding happens before the transaction. Documents missing from the JSONL are **not** deleted (upsert, not sync).
- The smoke queries search with all four groups, so documents compete. A third smoke query (best execution) was added.
- Golden set: 20 items with extra fields `id`, `evidence`, `also_on_pages`. For `deny-*` items, `expected_doc` is the protected document. Every `user_groups` lists `all-employees`. Items were not tuned to the retriever.
- Synthetic company "Halvfjord Energy Trading A/S" and its people are fictional and marked as such.
- Containers stopped at the end to free RAM (volumes kept).

## What you must review (also in `REVIEW.md`)

1. **Stage 03 access labels**: the docs x access-groups table in `REVIEW.md` section 1 (6 docs x 4 groups).
   Sign `pipelines/ingestion/stages/03_inventory/output/check.md`.
2. **Stage 06 golden set**: each of the 20 questions with its expected answer, document, page and evidence,
   in `REVIEW.md` section 3. Open the SKAT PDF at pages 1, 2, 3, 9, 10 and 17. Sign
   `pipelines/ingestion/stages/06_golden-set/output/check.md`.
3. **Stage 04 spot-check** (the plan's person step after a passing script): the 5 chunks in
   `pipelines/ingestion/stages/04_parse-chunk/output/spot_check.md`.
4. **Decisions D12-D17** and the smaller decisions above: accept or reverse them.
5. Open points for you: should retired documents ever be deleted from the DB (stage 05 only upserts)? Do you
   want a reboot + NVIDIA toolkit install to switch to the GPU profile before core-ai-service stage 02?

If a label or golden item changes: edit `data/labels.yaml` or `eval/golden_set.yaml`. Then re-run
`_tools/build_manifest.py`, stage 04 (`poetry run ingest parse ...`) and stage 05 (`poetry run ingest load ...`),
and their checks.
