---
stage: core-ai-service/07_tests-ci
status: signed
check: pass (script); signed off by the tech lead 2026-12-07
date: 2026-12-07
---
# 07_tests-ci - report

## Plan
- Make the quality gate local and automatic: an offline suite with a coverage floor, the live tests behind a
  marker, `ruff` and `mypy` clean, and pre-commit hooks that run all of it and block secrets.
- GitHub Actions is not built here. D30's move (accepted 2026-12-07) gives it to deployment `04_ci`, which will run
  these same commands.

## What was built
| File | Purpose |
|---|---|
| `pyproject.toml` | `integration` marker; plain `pytest` = offline suite (`-m "not integration"`, `--strict-markers`); coverage on `rag.service` + `rag.common` with `fail_under = 85`; `[tool.mypy]` |
| `../.pre-commit-config.yaml` | hygiene hooks (pre-commit-hooks v6.0.0); ruff lint and format, mypy and the offline suite from the project venv; `no-env-file`; `no-langfuse-keys`; never touches `data/raw/` or stage outputs |
| `tests/integration/test_retrieval.py` | marked `integration`; the stack probe is a fixture that **fails** (not skips) when the stack is down |
| `tests/unit/test_settings.py` | defaults, URLs, env overrides, required secrets, `SecretStr` never in `repr`/`str` |
| `tests/unit/test_schemas.py` | manifest and chunk records reject bad input (empty groups, bad sha, page order, extra fields) |
| `tests/unit/graph/test_structured.py` | fenced JSON parsed; one retry carrying the error; `StructuredOutputError` after two bad replies |
| `tests/api/test_auth.py` | groups: dev header, 401 outside dev, session groups; caller id |
| `src/rag/ingestion/load.py`, `src/rag/common/llm.py`, `src/rag/service/graph/workflow.py` | mypy fixes: separate insert/upsert variables; `_create` annotated instead of a stale ignore; a `Node` protocol for LangGraph nodes |
| `_tools/check_tests.py` | the stage check |
| `.gitignore` | `.coverage`, `htmlcov/` |
| `_shared/coding-standards.md`, `_shared/stack.md` | test layout, commands, the floor, pre-commit; dev tools |

Dev dependencies: `pytest-cov` 7.1, `pre-commit` 4.7 (pinned in `poetry.lock`). The git hook was installed in this
clone with `pre-commit install`.

## Results
- Offline suite: 88 tests (61 before this stage, +27) in about 3 s, about 13 s with coverage. It passes with every
  container address pointed at a non-routable host.
- Coverage (offline, branch): `rag.service` + `rag.common` **88.6 %**, floor 85 %. Ingestion is 36 % offline
  (its CLI and loader need the database; ingestion stage checks cover them) and is left out of the floor.
- Integration: 7 pass against the stack in 2.5 s. With Postgres unreachable: 7 errors, 0 skipped.
- `mypy src`: 0 errors in 24 files (it had 2). `ruff check` and `ruff format --check`: clean (49 files).
- pre-commit: every hook passes on all tracked files and on the 7 new files. It rejects `.env` and a
  Langfuse-shaped key. The `api` image still builds.

## Decisions made in this stage
| Decision | Why | Governance ref |
|---|---|---|
| Plain `pytest` is offline; live tests only with `-m integration`, and they fail when the stack is down | a fast default; a green live run always means it ran | none |
| Coverage floor 85 % on `rag.service` + `rag.common` (measured 88.6 %, rounded down to 5); ingestion out of the floor | ingestion's DB code is verified by its own stage checks; a floor that the offline suite cannot reach would be gamed | none |
| Pre-commit's Python hooks use the project venv (`language: system`) | the same versions as `poetry.lock`, nothing downloaded twice; works offline | none |
| Hooks never modify `data/raw/` or stage `output/` folders | verbatim sources and signed records must not change | none |
| Secret guards in pre-commit (`.env`, Langfuse key pattern); a full scanner (gitleaks) stays in CI | cheap local guard for the keys this project has; CI is deployment `04_ci` | D30 |
| mypy fixed with types, not ignores (`Node` protocol, separate variables) | the standard says type hints everywhere | none |

## Check
Command: `.venv/bin/python _tools/check_tests.py` -> `check.md` first line: `pass` (attempt 2).
Attempt 1 failed in a useful way: the `no-langfuse-keys` hook caught the probe key written literally in
`check_tests.py`. The probe is now built at run time.

## For the next stage
- Stage 08 (evals) needs the live stack. Its scripts go in `_tools/`; any unit-testable logic (score functions) gets
  offline tests under `tests/unit/`, and the coverage floor must hold.
- Deployment `04_ci` can run: `ruff check`, `ruff format --check`, `mypy`, `pytest --cov` (offline) and the
  pre-commit hooks. The integration tests need a service container with loaded chunks, or they stay local.
- Every commit in this clone now runs the hooks (about 15 s when Python files change).
