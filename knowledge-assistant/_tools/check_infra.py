"""Ingestion stage 01 check: the shared containers are up and the `embed` alias works.

Run from knowledge-assistant/:  .venv/bin/python _tools/check_infra.py
Writes pipelines/ingestion/stages/01_infra/output/check.md (first line `pass` or `fail: <why>`).
"""

from __future__ import annotations

import json
import subprocess
import sys
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import psycopg  # noqa: E402

from rag.common.settings import get_settings  # noqa: E402

OUT = ROOT / "pipelines/ingestion/stages/01_infra/output/check.md"
COMPOSE = ["docker", "compose", "-f", str(ROOT / "infra/compose.yml"), "--env-file", str(ROOT / ".env")]
EXPECTED_DIM = 768


def http_json(url: str, key: str, body: dict | None = None, timeout: int = 180) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method="POST" if body is not None else "GET")
    req.add_header("Authorization", f"Bearer {key}")
    req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def main() -> int:
    s = get_settings()
    results: list[tuple[str, bool, str]] = []

    # 1. pg_isready inside the postgres container
    p = subprocess.run(
        [*COMPOSE, "exec", "-T", "postgres", "pg_isready", "-U", s.postgres_user, "-d", s.postgres_db],
        capture_output=True,
        text=True,
    )
    results.append(("pg_isready", p.returncode == 0, (p.stdout + p.stderr).strip()))

    # 2. CREATE EXTENSION vector from the host
    try:
        with psycopg.connect(s.psycopg_dsn, connect_timeout=10) as conn:
            conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
            row = conn.execute("SELECT extversion FROM pg_extension WHERE extname = 'vector'").fetchone()
        results.append(("CREATE EXTENSION vector", row is not None, f"vector {row[0] if row else '?'}"))
    except Exception as e:  # noqa: BLE001
        results.append(("CREATE EXTENSION vector", False, repr(e)))

    # 3. ollama-init finished with exit code 0 (models pulled)
    p = subprocess.run(
        [*COMPOSE, "ps", "-a", "--format", "json", "ollama-init"], capture_output=True, text=True
    )
    try:
        rows = [json.loads(line) for line in p.stdout.splitlines() if line.strip()]
        st = rows[0] if rows else {}
        ok = st.get("State") == "exited" and st.get("ExitCode") == 0
        results.append(("ollama-init exited 0", ok, f"state={st.get('State')} exit={st.get('ExitCode')}"))
    except Exception as e:  # noqa: BLE001
        results.append(("ollama-init exited 0", False, repr(e)))

    # 4. LiteLLM /health (probes every alias with a real call)
    try:
        h = http_json(f"{s.litellm_base_url}/health", s.litellm_master_key)
        ok = h.get("healthy_count", 0) >= 1 and h.get("unhealthy_count", 1) == 0
        results.append(
            ("LiteLLM /health", ok, f"healthy={h.get('healthy_count')} unhealthy={h.get('unhealthy_count')}")
        )
    except Exception as e:  # noqa: BLE001
        results.append(("LiteLLM /health", False, repr(e)))

    # 5. one embed call returns 768 floats
    try:
        r = http_json(
            f"{s.litellm_base_url}/v1/embeddings",
            s.litellm_master_key,
            {"model": s.embed_alias, "input": ["search_query: deadline for share purchase information"]},
        )
        vec = r["data"][0]["embedding"]
        ok = len(vec) == EXPECTED_DIM and all(isinstance(x, float) for x in vec)
        results.append(("embed returns 768 floats", ok, f"dim={len(vec)} model={r.get('model')}"))
    except Exception as e:  # noqa: BLE001
        results.append(("embed returns 768 floats", False, repr(e)))

    failed = [name for name, ok, _ in results if not ok]
    verdict = "pass" if not failed else f"fail: {', '.join(failed)}"
    lines = [
        verdict,
        "",
        f"# 01_infra - check ({datetime.now(UTC):%Y-%m-%d %H:%M} UTC)",
        "",
        "Command: `.venv/bin/python _tools/check_infra.py`",
        "",
        "| Check | Result | Detail |",
        "|---|---|---|",
    ]
    lines += [f"| {n} | {'ok' if ok else 'FAIL'} | {d.replace('|', '/')} |" for n, ok, d in results]
    OUT.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
