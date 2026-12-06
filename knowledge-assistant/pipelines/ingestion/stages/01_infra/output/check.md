pass

# 01_infra - check (2026-12-06 13:38 UTC)

Command: `.venv/bin/python _tools/check_infra.py`

| Check | Result | Detail |
|---|---|---|
| pg_isready | ok | /var/run/postgresql:5432 - accepting connections |
| CREATE EXTENSION vector | ok | vector 0.8.7 |
| ollama-init exited 0 | ok | state=exited exit=0 |
| LiteLLM /health | ok | healthy=1 unhealthy=0 |
| embed returns 768 floats | ok | dim=768 model=embed |
