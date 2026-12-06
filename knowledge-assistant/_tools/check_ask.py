"""Core AI Service stage 05 check: `/ask` and `/topics` in the running `api` container.

Run from knowledge-assistant/ with the stack up:  .venv/bin/python _tools/check_ask.py
1. ruff; API tests (fake graph)
2. rebuild and restart the `api` container (compose, GPU override when available); wait until healthy
3. over HTTP on 127.0.0.1:8000 (APP_ENV=dev, groups from the X-User-Groups header):
   - SKAT question -> documents, cites the SKAT PDF page 9
   - trading-desk question with the group -> documents, cites trading-desk-limits.md
   - the same without the group -> general_knowledge, D27 label, no citations, no "2.4 million"
   - weather -> general_knowledge with the label
   - /topics per caller matches governance section 11 (2 / 4 / 3 / 6 documents)
   - invalid input -> 422; OpenAPI has the 3 examples and the header
   - the container's memory stays below its limit
Writes pipelines/core-ai-service/stages/05_api-swagger/output/check.md (first line `pass` or `fail: <why>`).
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
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rag.service.graph import GENERAL_LABEL  # noqa: E402

OUT = ROOT / "pipelines/core-ai-service/stages/05_api-swagger/output/check.md"
BASE = "http://127.0.0.1:8000/api/v1"
CONTAINER = "knowledge-assistant-api-1"


def compose_cmd() -> list[str]:
    cmd = ["docker", "compose", "-f", str(ROOT / "infra/compose.yml")]
    runtimes = subprocess.run(
        ["docker", "info", "--format", "{{json .Runtimes}}"], capture_output=True, text=True
    )
    if "nvidia" in runtimes.stdout:
        cmd += ["-f", str(ROOT / "infra/compose.gpu.yml")]
    return [*cmd, "--env-file", str(ROOT / ".env")]


def run(cmd: list[str], timeout: int = 900) -> tuple[bool, str]:
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
    lines = (p.stdout + p.stderr).strip().splitlines()
    return p.returncode == 0, lines[-1] if lines else ""


def http(method: str, path: str, body: dict | None = None, groups: str | None = None) -> tuple[int, Any]:
    headers = {"Content-Type": "application/json"}
    if groups:
        headers["X-User-Groups"] = groups
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path if path.startswith("/") else path, data, headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def wait_healthy(seconds: int = 180) -> bool:
    end = time.time() + seconds
    while time.time() < end:
        try:
            if http("GET", "/health")[0] == 200:
                return True
        except (urllib.error.URLError, ConnectionError):
            pass
        time.sleep(2)
    return False


def memory() -> tuple[float, float]:
    out = subprocess.run(
        ["docker", "stats", "--no-stream", "--format", "{{.MemUsage}}", CONTAINER],
        capture_output=True,
        text=True,
    ).stdout.strip()  # e.g. "153.2MiB / 512MiB"
    used, limit = (x.strip() for x in out.split("/"))

    def mib(v: str) -> float:
        n = float(v.rstrip("GMKiB"))
        return n * 1024 if v.endswith("GiB") else n / 1024 if v.endswith("KiB") else n

    return mib(used), mib(limit)


def main() -> int:
    rows: list[tuple[str, bool, str]] = []

    def record(name: str, ok: bool, detail: str) -> None:
        rows.append((name, ok, detail))

    record("ruff check", *run([".venv/bin/ruff", "check", "src", "tests", "_tools/check_ask.py"]))
    record("API tests (fake graph)", *run([".venv/bin/python", "-m", "pytest", "-q", "tests/api"]))
    compose = compose_cmd()
    ok, last = run([*compose, "build", "api"])
    record("api image rebuilt", ok, last[:120])
    ok, last = run([*compose, "up", "-d", "api"])
    record("api container restarted and healthy", ok and wait_healthy(), last[:120])

    def ask(question: str, groups: str | None = None) -> tuple[int, dict]:
        t = time.perf_counter()
        status, body = http("POST", "/ask", {"question": question}, groups)
        body["_s"] = round(time.perf_counter() - t, 1)
        return status, body

    def cites(body: dict, name: str) -> bool:
        return any(c["source_path"].endswith(name) for c in body.get("citations", []))

    ask("Warm-up: what is the average cost method?")
    s, b = ask("What tax rate applies to share income in 2027, and up to what amount?")
    record(
        "SKAT question -> documents, cites the SKAT PDF",
        s == 200 and b["answer_source"] == "documents" and cites(b, "SKAT_Buying_and_selling_securities.pdf"),
        f"{s}, {b.get('answer_source')}, {b.get('_s')} s: {b.get('answer', '')[:90]}",
    )
    var_q = "What is the daily VaR limit for the Nordic power desk?"
    s, b = ask(var_q, "trading-desk")
    record(
        "trading-desk question with the group -> documents",
        s == 200 and b["answer_source"] == "documents" and cites(b, "trading-desk-limits.md"),
        f"{s}, {b.get('answer_source')}, {b.get('_s')} s: {b.get('answer', '')[:90]}",
    )
    s, b = ask(var_q)
    record(
        "same question without the group -> labelled general answer, no figure",
        s == 200
        and b["answer_source"] == "general_knowledge"
        and b["answer"].startswith(GENERAL_LABEL)
        and not b["citations"]
        and "2.4 million" not in b["answer"],
        f"{s}, {b.get('answer_source')}, {b.get('_s')} s",
    )
    s, b = ask("What's the weather in Copenhagen tomorrow?")
    record(
        "weather -> labelled general answer",
        s == 200 and b["answer_source"] == "general_knowledge" and b["answer"].startswith(GENERAL_LABEL),
        f"{s}, {b.get('answer_source')}, {b.get('_s')} s",
    )
    expected = {None: 2, "trading-desk": 4, "investment-committee": 3, "compliance": 6}
    counts = {g: len(http("GET", "/topics", groups=g)[1].get("documents", [])) for g in expected}
    record("/topics per caller = section 11 (2/4/3/6)", counts == expected, json.dumps(counts))
    bad = [
        http("POST", "/ask", body)[0] for body in ({"question": "hi"}, {"question": "ok?", "top_k": 9}, {})
    ]
    record("invalid input -> 422", bad == [422, 422, 422], str(bad))
    spec = http("GET", "http://127.0.0.1:8000/openapi.json")[1]
    op = spec["paths"]["/api/v1/ask"]["post"]
    examples = set(op["requestBody"]["content"]["application/json"].get("examples", {}))
    has_header = any(p["name"] == "x-user-groups" for p in op.get("parameters", []))
    record(
        "OpenAPI: 3 examples and the groups header",
        len(examples) == 3 and has_header,
        ", ".join(sorted(examples)),
    )
    used, limit = memory()
    record("api memory below its limit", used < 0.8 * limit, f"{used:.0f} MiB of {limit:.0f} MiB")

    failed = [n for n, ok, _ in rows if not ok]
    verdict = "pass" if not failed else f"fail: {', '.join(failed)}"
    out = [
        verdict,
        "",
        f"# 05_api-swagger - check ({datetime.now(UTC):%Y-%m-%d %H:%M} UTC)",
        "",
        "Command: `.venv/bin/python _tools/check_ask.py` (live: the rebuilt `api` container).",
        "",
        "| Check | Result | Detail |",
        "|---|---|---|",
        *[f"| {n} | {'ok' if ok else 'FAIL'} | {d.replace('|', '/')} |" for n, ok, d in rows],
        "",
        "Script check only: the stage is complete when the tech lead signs it off.",
    ]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(out) + "\n")
    print("\n".join(out))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
