# Coding standards

- **Python 3.12**, type hints on every function; `mypy` clean is the goal, `ruff check` clean is required.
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
