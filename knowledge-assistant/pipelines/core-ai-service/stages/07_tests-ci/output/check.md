pass

# 07_tests-ci - check (2026-12-07 14:08 UTC)

Command: `.venv/bin/python _tools/check_tests.py` (local gate; GitHub Actions: deployment `04_ci`).

| Check | Result | Detail |
|---|---|---|
| ruff check | ok | All checks passed! |
| ruff format --check | ok | 49 files already formatted |
| mypy src | ok | Success: no issues found in 24 source files |
| offline suite, containers unreachable, coverage at or above the floor | ok | 88 passed, 7 deselected in 12.87s; coverage 88.64 % (floor 85.0 %, rag.service + rag.common) |
| integration tests against the running stack, none skipped | ok | 7 passed, 88 deselected in 2.50s |
| pre-commit run --all-files (tracked files) | ok | every hook passed |
| pre-commit on this stage's new files | ok | 7 files |
| pre-commit rejects .env | ok | rejected |
| pre-commit rejects a Langfuse-shaped key | ok | rejected; probe removed |
| api image builds | ok |  Image knowledge-assistant-api:local Built |

Script check only: the stage is complete when the tech lead signs it off.

**Signed off by Teodora Andreea, 2026-12-07** (tech lead): stage 07 approved as built.
