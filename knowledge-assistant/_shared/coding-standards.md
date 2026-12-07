# Coding standards

- **Python 3.12**, type hints on every function; `mypy src` clean and `ruff check` / `ruff format` clean are required
  (core-ai-service stage 07).
  Ruff: line length 110, rules `E,F,I,B,UP`.
- **Pydantic everywhere data crosses a boundary**: CLI inputs, JSONL records, manifest entries,
  settings (`pydantic-settings` reading `.env`).
- **No secrets in code or in git.** Secrets and connection details come from `.env` (gitignored);
  `.env.example` lists every variable with a safe placeholder. Never print secrets in reports.
- **Idempotent writes.** Any loader can run twice without creating duplicates (upsert by a natural key,
  replace children in one transaction).
- **One home per fact.** Model names live in `infra/litellm/config.yaml` + `_shared/models.md`, schema in
  `_shared/db-schema.md` + `infra/db/init/001_schema.sql`, chunk rules in `_shared/chunking.md`.
- Retry only at the edge that can fail transiently (HTTP to the proxy) with `tenacity`
  (3 attempts, exponential backoff). Don't stack retries on top of LiteLLM's own.
- Check scripts in `_tools/` use the project venv (`.venv/bin/python _tools/check_x.py`), run from the
  workspace root, print what they checked, write `check.md` beside the stage output, and exit non-zero on fail.
- Logging via `logging`, not `print`, inside `src/`; CLIs may print a short summary.

## Tests and the commit gate (core-ai-service stage 07)

| Folder | What | Needs |
|---|---|---|
| `tests/unit/` | pure functions, the graph with a fake model and fake retrieval, tracing with an in-memory exporter, settings, schemas | nothing |
| `tests/api/` | FastAPI `TestClient` with the graph and the database faked; auth | nothing |
| `tests/integration/` | retrieval against the live stack; marked `integration` | the running stack with loaded chunks |

- `.venv/bin/python -m pytest` is the offline suite (the default excludes `integration`); add `--cov` for coverage.
  The floor is in `pyproject.toml` (`fail_under = 85`, `rag.service` + `rag.common`); raise it, never lower it.
- `.venv/bin/python -m pytest -m integration` runs the live tests. They **fail** when the stack is down.
- Pre-commit (`.pre-commit-config.yaml` at the repo root, installed with `.venv/bin/pre-commit install` from the
  repo root): file hygiene, ruff lint and format, mypy, the offline suite with the coverage floor, and two secret
  guards (no `.env`, no Langfuse-shaped keys). Python hooks use this venv, so their versions are `poetry.lock`'s.
  Stage outputs (signed records) and `data/raw/` (verbatim sources) are never touched.
- GitHub Actions (deployment stage `04_ci`, D30) runs the same commands; no new tool is added there.
