# 07_tests-ci - a test suite, type checks and pre-commit hooks that keep every commit clean

One job: make the quality gate local and automatic. A fast offline suite (unit + API) with a coverage floor, the
live integration tests behind a marker, `ruff` and `mypy` clean, and pre-commit hooks that run them, and block
secrets, before every commit. The GitHub Actions workflow is **not** built here: D30's move (accepted 2026-12-07)
gives it to deployment stage `04_ci`, which will call the same commands. Branch `core-ai-service-tracing-and-evals`.

## Inputs
- Working (this run): `pipelines/core-ai-service/stages/06_tracing/output/report.md`
- Reference (every run): `../plans/core_ai_service_icm_plan.md` (stage 07), `_shared/coding-standards.md`,
  `_shared/stack.md`
- Reference (every run): `pyproject.toml`, `tests/` (all), `src/rag/` (what the tests cover)

Do NOT load: the ingestion stage contracts, the deployment pipeline, `.github/` (deployment `04_ci`), stage 08 work.

## Process
1. If an input is missing or empty, stop and say which.
2. Markers: register `integration` in `pyproject.toml`; mark `tests/integration/`; the plain `pytest` run is offline
   (`-m "not integration"` by default) and touches no container; `pytest -m integration` runs the live tests and
   fails (not skips) when the stack is down.
3. Fill the unit gaps: settings (defaults, URLs, secrets never in `repr`), schemas (manifest and chunk records),
   structured output (`parse`, `ask_json` retry), `auth` (groups and caller id). API tests keep faking the graph
   and the database.
4. Coverage with `pytest-cov`: measure, then set a floor in `pyproject.toml` that the suite must keep.
5. `mypy src` clean (fix the 2 current errors without `type: ignore` where a real fix exists).
6. `.pre-commit-config.yaml` at the repository root: ruff (lint + format), mypy and the fast suite through the
   project venv (the same versions as `poetry.lock`); file hygiene; a block on committing `.env`; a pattern check
   for Langfuse keys. Never touches `data/raw/` (verbatim sources). `pre-commit install` in this clone.
7. `_shared/coding-standards.md`: how to run tests, coverage floor, pre-commit.

## Outputs
- `report.md` -> `output/`
- `check.md` -> `output/`

## Check
Run `.venv/bin/python _tools/check_tests.py`: ruff check and format check clean; `mypy src` clean; the offline
suite passes at or above the coverage floor and makes no network call to a container; `pytest -m integration`
passes against the running stack; `pre-commit run --all-files` passes; pre-commit rejects a staged `.env` and a
file holding a Langfuse-shaped key; `docker compose build api` succeeds. Writes `check.md`. Then the **tech lead
signs off** the stage.
