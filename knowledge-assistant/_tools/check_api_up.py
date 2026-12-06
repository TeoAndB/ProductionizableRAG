"""Core AI Service stage 01 check: the API image builds, starts healthy, and reports its dependencies.

Run from knowledge-assistant/:  .venv/bin/python _tools/check_api_up.py
- ruff clean on src/tests/_tools; API tests pass (tests/api)
- `docker compose up -d --build api` reaches healthy; /api/v1/health = 200 with database + litellm ok
- /openapi.json lists the health routes; /docs serves Swagger
- the container runs as non-root, has a memory limit, and publishes 8000 on 127.0.0.1 only
- drill: stop litellm -> /api/v1/health answers 503 (litellm not ok) within 5 s; litellm is restarted after
Uses the GPU compose override when Docker has the nvidia runtime (active host profile, D24).
Writes pipelines/core-ai-service/stages/01_scaffold/output/check.md (first line `pass` or `fail: <why>`).
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "pipelines/core-ai-service/stages/01_scaffold/output/check.md"
BASE = "http://127.0.0.1:8000"
MEMORY_LIMIT = 512 * 1024 * 1024


def compose_cmd() -> list[str]:
    cmd = ["docker", "compose", "-f", str(ROOT / "infra/compose.yml")]
    runtimes = subprocess.run(
        ["docker", "info", "--format", "{{json .Runtimes}}"], capture_output=True, text=True
    ).stdout
    if "nvidia" in runtimes:
        cmd += ["-f", str(ROOT / "infra/compose.gpu.yml")]
    return [*cmd, "--env-file", str(ROOT / ".env")]


COMPOSE = compose_cmd()


def run(cmd: list[str], timeout: int = 900) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT, timeout=timeout)


def get(path: str, timeout: float = 10) -> tuple[int, str, float]:
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(BASE + path, timeout=timeout) as r:
            return r.status, r.read().decode(), time.perf_counter() - start
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(), time.perf_counter() - start


def container_id(service: str) -> str:
    return run([*COMPOSE, "ps", "-q", service]).stdout.strip()


def wait_healthy(service: str, timeout_s: int) -> tuple[bool, float]:
    start = time.perf_counter()
    while time.perf_counter() - start < timeout_s:
        cid = container_id(service)
        if cid:
            state = run(["docker", "inspect", "-f", "{{.State.Health.Status}}", cid]).stdout.strip()
            if state == "healthy":
                return True, time.perf_counter() - start
        time.sleep(2)
    return False, time.perf_counter() - start


def main() -> int:
    results: list[tuple[str, bool, str]] = []
    facts: list[str] = []

    p = run([str(ROOT / ".venv/bin/ruff"), "check", "src", "tests", "_tools"])
    results.append(("ruff check", p.returncode == 0, (p.stdout.strip().splitlines() or ["clean"])[-1]))

    p = run([str(ROOT / ".venv/bin/pytest"), "tests/api", "-q"])
    results.append(("API tests (tests/api)", p.returncode == 0, (p.stdout.strip().splitlines() or ["?"])[-1]))

    t0 = time.perf_counter()
    p = run([*COMPOSE, "up", "-d", "--build", "api"])
    build_s = time.perf_counter() - t0
    results.append(
        (
            "compose up -d --build api",
            p.returncode == 0,
            f"{build_s:.0f} s" if not p.returncode else p.stderr.strip()[-300:],
        )
    )

    healthy, wait_s = wait_healthy("api", 180)
    results.append(("api container healthy", healthy, f"after {wait_s:.0f} s"))

    status, body, secs = get("/api/v1/health")
    try:
        health = json.loads(body)
        checks = health.get("checks", {})
        all_ok = status == 200 and health.get("status") == "ok" and all(c["ok"] for c in checks.values())
        detail = ", ".join(f"{k}: {v['detail']} ({v['latency_ms']} ms)" for k, v in checks.items())
    except (ValueError, KeyError, TypeError):
        all_ok, detail = False, body[:200]
    results.append(
        ("/api/v1/health = 200, all checks ok", all_ok, f"HTTP {status} in {secs * 1000:.0f} ms; {detail}")
    )

    status, body, _ = get("/openapi.json")
    try:
        paths = set(json.loads(body)["paths"])
    except (ValueError, KeyError):
        paths = set()
    want = {"/api/v1/health", "/api/v1/health/live"}
    results.append(
        ("/openapi.json lists health routes", status == 200 and want <= paths, ", ".join(sorted(paths)))
    )

    status, body, _ = get("/docs")
    results.append(("/docs serves Swagger UI", status == 200 and "swagger" in body.lower(), f"HTTP {status}"))

    cid = container_id("api")
    uid = run(["docker", "exec", cid, "id", "-u"]).stdout.strip() if cid else "?"
    results.append(("runs as non-root", uid not in ("", "0", "?"), f"uid {uid}"))

    inspect = json.loads(run(["docker", "inspect", cid]).stdout or "[{}]")[0] if cid else {}
    mem = inspect.get("HostConfig", {}).get("Memory", 0)
    results.append(("memory limit 512 MB", mem == MEMORY_LIMIT, f"{mem / 2**20:.0f} MiB"))
    bindings = inspect.get("HostConfig", {}).get("PortBindings", {}).get("8000/tcp") or []
    ips = sorted({b.get("HostIp", "") for b in bindings})
    results.append(("port 8000 on 127.0.0.1 only", ips == ["127.0.0.1"], f"host ips {ips}"))

    # Drill: LiteLLM down -> fast, honest 503; then bring it back.
    run([*COMPOSE, "stop", "litellm"])
    status, body, secs = get("/api/v1/health", timeout=15)
    try:
        lite = json.loads(body)["checks"]["litellm"]
        drill_ok = status == 503 and lite["ok"] is False and secs < 5
        drill_detail = f"HTTP {status} in {secs * 1000:.0f} ms; litellm: {lite['detail'][:80]}"
    except (ValueError, KeyError, TypeError):
        drill_ok, drill_detail = False, f"HTTP {status}: {body[:120]}"
    results.append(("drill: litellm stopped -> 503 within 5 s", drill_ok, drill_detail))
    run([*COMPOSE, "start", "litellm"])
    back, back_s = wait_healthy("litellm", 240)
    status, _, _ = get("/api/v1/health")
    results.append(("litellm restarted, health back to 200", back and status == 200, f"after {back_s:.0f} s"))

    # Facts for the report (not pass/fail)
    size = run(
        ["docker", "image", "inspect", "-f", "{{.Size}}", "knowledge-assistant-api:local"]
    ).stdout.strip()
    if size.isdigit():
        facts.append(f"image size: {int(size) / 2**20:.0f} MiB")
    stats = (
        run(["docker", "stats", "--no-stream", "--format", "{{.MemUsage}}", cid]).stdout.strip()
        if cid
        else ""
    )
    facts.append(f"api memory: {stats}")
    facts.append(f"compose files: {' '.join(a for a in COMPOSE if a.endswith('.yml'))}")

    failed = [name for name, ok, _ in results if not ok]
    verdict = "pass" if not failed else f"fail: {', '.join(failed)}"
    lines = [
        verdict,
        "",
        f"# 01_scaffold - check ({datetime.now(UTC):%Y-%m-%d %H:%M} UTC)",
        "",
        "Command: `.venv/bin/python _tools/check_api_up.py`",
        "",
        "| Check | Result | Detail |",
        "|---|---|---|",
        *[f"| {n} | {'ok' if ok else 'FAIL'} | {d.replace('|', '/')} |" for n, ok, d in results],
        "",
        *[f"- {f}" for f in facts],
        "",
        "Script check only: the stage is complete when the tech lead signs it off.",
    ]
    OUT.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
