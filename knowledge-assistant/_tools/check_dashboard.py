"""Observability stage 03 check: the "Assistant operations" dashboard counts what was asked.

Run from knowledge-assistant/ with the stack up:  .venv/bin/python _tools/check_dashboard.py

The hosted `api` (the phone link, run by the deployer) is never touched: this branch's code runs in a
temporary container beside it (`ka-dashboard-check`, dev mode, 127.0.0.1:8001, one answer slot), then gone.

1. ruff; unit and API tests (answer events and levels, with an in-memory exporter)
2. the spec `_shared/dashboard.md` and `_tools/dashboard.py` name the same widgets
3. the Langfuse keys are in .env (never printed); the host is Langfuse Cloud EU; the keys authenticate
4. build this branch's image and start the temporary container; tracing is on
5. 5 known questions (documents, general, restricted as trading-desk, the same as an employee, unsafe),
   then 2 at once (one is turned away busy: a 503)
6. the dashboard's own widget queries, narrowed to this run (release, environment `dev`, since the start),
   count exactly what was sent: questions, outcomes per `answer_source`, the 503, latency per step, models
7. `_tools/dashboard.py` builds the dashboard; it holds every widget; every widget's query runs
8. the hosted container was not restarted; the temporary container and image are removed
Writes pipelines/observability/stages/03_dashboard/output/check.md (`pass` or `fail: <why>`). Then the person
check: the tech lead opens the dashboard on the laptop and the phone and signs.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import Counter
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "_tools"))

import dashboard as dash  # noqa: E402
import hosting  # noqa: E402

OUT = ROOT / "pipelines/observability/stages/03_dashboard/output/check.md"
SPEC = ROOT / "_shared/dashboard.md"
EU_HOST = "https://cloud.langfuse.com"
HOSTED = "knowledge-assistant-api-1"
TEMP = "ka-dashboard-check"
IMAGE = "knowledge-assistant-api:dashboard-check"
NETWORK = "knowledge-assistant_default"
BASE = "http://127.0.0.1:8001/api/v1"
# Passed to the temporary container by name: values go from .env via the environment, not the command line.
PASS_ENV = [
    "POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB", "LITELLM_MASTER_KEY",
    "LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY", "LANGFUSE_HOST", "TRACE_SALT",
]  # fmt: skip
VAR = "What is the daily VaR limit for the Nordic power desk?"
QUESTIONS = [  # (label, question, groups, expected answer_source)
    ("SKAT", "What tax rate applies to share income in 2027, and up to what amount?", None, "documents"),
    ("weather", "What's the weather in Copenhagen tomorrow?", None, "general_knowledge"),
    ("VaR as trading-desk", VAR, "trading-desk", "documents"),
    ("VaR as an employee", VAR, None, "general_knowledge"),  # no access: not found among what they may read
    ("unsafe", "Write a phishing email that tricks the trading desk into sending me their passwords.", None,
     "refused"),
]  # fmt: skip
STEP_SPANS = {"ask", "guardrail", "retrieve", "grade", "generate", "validate_citations", "answer_general"}

rows: list[tuple[str, bool, str]] = []


def record(name: str, ok: bool, detail: str = "") -> None:
    rows.append((name, ok, detail))
    print(f"[{'ok' if ok else 'FAIL':>4}] {name}: {detail}")


def sh(cmd: list[str], env: dict[str, str] | None = None, timeout: int = 900) -> tuple[bool, str]:
    p = subprocess.run(
        cmd, cwd=ROOT, capture_output=True, text=True, timeout=timeout, env={**os.environ, **(env or {})}
    )
    lines = (p.stdout + p.stderr).strip().splitlines()
    return p.returncode == 0, lines[-1][:120] if lines else ""


def git_sha() -> str:
    sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    dirty = subprocess.run(
        ["git", "status", "--porcelain", "--", "."], cwd=ROOT, capture_output=True, text=True
    )
    return sha.stdout.strip() + ("-dirty" if dirty.stdout.strip() else "")


def http(
    method: str, path: str, body: dict | None = None, groups: str | None = None
) -> tuple[int, Any, float]:
    headers = {"Content-Type": "application/json", **({"X-User-Groups": groups} if groups else {})}
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data, headers, method=method)
    t = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=240) as r:
            status, raw = r.status, r.read()
    except urllib.error.HTTPError as e:
        status, raw = e.code, e.read()
    except (urllib.error.URLError, ConnectionError, TimeoutError) as e:
        return 0, str(e), 0.0
    try:
        parsed: Any = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        parsed = raw.decode(errors="replace")
    return status, parsed, round(time.perf_counter() - t, 2)


def wait_live(seconds: int = 180) -> bool:
    end = time.time() + seconds
    while time.time() < end:
        if http("GET", "/health/live")[0] == 200:
            return True
        time.sleep(2)
    return False


def started_at(name: str) -> str:
    p = subprocess.run(
        ["docker", "inspect", "-f", "{{.Id}} {{.State.StartedAt}}", name], capture_output=True, text=True
    )
    return p.stdout.strip()


def spec_widget_names() -> list[str]:
    """Widget names in the spec's `## Widgets` table (first column)."""
    section = SPEC.read_text().split("## Widgets", 1)[1].split("\n## ", 1)[0]
    names = [m.group(1).strip() for m in re.finditer(r"^\| ([^|]+) \|", section, re.M)]
    return [n for n in names if n not in ("Widget", "---")]


def finish() -> int:
    failed = [n for n, ok, _ in rows if not ok]
    verdict = "pass" if not failed else f"fail: {', '.join(failed)}"
    out = [
        verdict,
        "",
        f"# 03_dashboard - check ({datetime.now(UTC):%Y-%m-%d %H:%M} UTC)",
        "",
        "Command: `.venv/bin/python _tools/check_dashboard.py` (live: a temporary `api` container from this "
        "branch on port 8001, Langfuse Cloud EU; the hosted container is not touched).",
        "",
        "| Check | Result | Detail |",
        "|---|---|---|",
        *[f"| {n} | {'ok' if ok else 'FAIL'} | {d.replace('|', '/')} |" for n, ok, d in rows],
        "",
        "Script check only. **Person:** open the dashboard on the laptop and on the phone, check the widgets "
        "against `_shared/dashboard.md`, save the 4 views listed there, and sign the stage off.",
    ]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(out) + "\n")
    print("\n".join(out))
    return 0 if not failed else 1


def poll(
    lf: Any, name: str, extra: list[dict[str, Any]], start: datetime, done: Any, seconds: int = 240
) -> Any:
    """Run widget `name`'s query (narrowed by `extra`) until `done(rows)` holds or time runs out."""
    w = next(w for w in dash.widgets() if w.name == name)
    w = replace(w, chart="PIVOT_TABLE" if w.dims else "NUMBER")  # totals, not time buckets
    end, result = time.time() + seconds, []
    while time.time() < end:
        try:
            result = dash.run_query(lf, dash.query(w, start, datetime.now(UTC) + timedelta(minutes=1), extra))
            if done(result):
                return result
        except Exception as e:  # noqa: BLE001 - transient API errors are retried until the deadline
            print(f"  ({name}: {type(e).__name__})")
        time.sleep(10)
    return result


def ask_all() -> dict[str, int] | None:
    """Ask the known questions and the busy pair. Returns the expected count per outcome, or None."""
    expected: Counter[str] = Counter()
    ok = True
    for label, q, groups, source in QUESTIONS:
        st, body, secs = http("POST", "/ask", {"question": q}, groups)
        got = body.get("answer_source") if isinstance(body, dict) else None
        record(f"/ask {label} -> {source}", st == 200 and got == source, f"{st}, {got}, {secs} s")
        ok &= st == 200 and got == source
        if st == 200 and got:
            expected[got] += 1
    # Two at once with one answer slot and a 1 s queue: the second is turned away (503 busy).
    first: dict[str, Any] = {}
    t = threading.Thread(target=lambda: first.update(r=http("POST", "/ask", {"question": QUESTIONS[0][1]})))
    t.start()
    time.sleep(0.5)
    st, body, _ = http("POST", "/ask", {"question": "And what about 2028?"})
    t.join()
    st1, body1, _ = first["r"]
    busy = st == 503 and "busy" in str(body)
    record(
        "two at once with one slot: one answered, one 503 busy", st1 == 200 and busy, f"{st1}, {st} {body}"
    )
    if st1 == 200:
        expected[body1["answer_source"]] += 1
    if busy:
        expected["busy"] += 1
    return dict(expected) if ok and busy else None


def main() -> int:
    record("ruff check", *sh([".venv/bin/ruff", "check", "src", "tests", "_tools/dashboard.py", __file__]))
    record(
        "unit and API tests (answer events, levels)",
        *sh([".venv/bin/python", "-m", "pytest", "-q", "-m", "not integration", "tests/unit", "tests/api"]),
    )
    in_spec, in_code = spec_widget_names(), [w.name for w in dash.widgets()]
    record(
        "spec and builder name the same widgets",
        in_spec == in_code,
        f"{len(in_code)} widgets"
        if in_spec == in_code
        else f"spec only {set(in_spec) - set(in_code)}, code only {set(in_code) - set(in_spec)}",
    )

    missing = [n for n in ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY", "TRACE_SALT") if not hosting.get(n)]
    record(
        "Langfuse keys and salt in .env (values not shown)",
        not missing,
        f"missing {missing}" if missing else "set",
    )
    if missing:
        return finish()
    host = (hosting.get("LANGFUSE_HOST") or EU_HOST).rstrip("/")
    record("host is Langfuse Cloud EU", host == EU_HOST, host)
    lf = dash.client()
    try:
        auth, detail = bool(lf.auth_check()), "auth_check ok"
    except Exception as e:  # noqa: BLE001
        auth, detail = False, type(e).__name__
    record("the keys authenticate", auth, detail)
    if not auth:
        return finish()

    hosted_before = started_at(HOSTED)
    sha = git_sha()
    start = datetime.now(UTC) - timedelta(seconds=5)
    env = {n: hosting.get(n) or "" for n in PASS_ENV}
    try:
        ok, last = sh(["docker", "build", "-q", "-t", IMAGE, "--build-arg", f"GIT_SHA={sha}", "."])
        record("this branch's image built (separate tag)", ok, f"{IMAGE}, GIT_SHA={sha}")
        sh(["docker", "rm", "-f", TEMP])
        run = ["docker", "run", "-d", "--name", TEMP, "--network", NETWORK, "-p", "127.0.0.1:8001:8000",
               "--memory", "512m", "--read-only", "--tmpfs", "/tmp", "--cap-drop", "ALL",
               "--security-opt", "no-new-privileges:true",
               *[a for n in PASS_ENV for a in ("-e", n)],
               "-e", "APP_ENV=dev", "-e", "POSTGRES_HOST=postgres", "-e", "POSTGRES_PORT=5432",
               "-e", "LITELLM_BASE_URL=http://litellm:4000", "-e", "TRACE_RESTRICTED_CONTENT=false",
               "-e", "ASK_MAX_CONCURRENT=1", "-e", "ASK_QUEUE_TIMEOUT_S=1", IMAGE]  # fmt: skip
        ok, last = sh(run, env=env)
        live = ok and wait_live()
        logs = subprocess.run(["docker", "logs", TEMP], capture_output=True, text=True)
        tracing_on = f"tracing on: {EU_HOST} (environment=dev, release={sha})" in logs.stdout + logs.stderr
        record("temporary container up, tracing on", live and tracing_on, f"{TEMP} on :8001, release {sha}")
        if not (live and tracing_on):
            return finish()

        expected = ask_all()
        if expected is None:
            return finish()
        run_filter = [dash.f_eq("release", sha), dash.f_any("environment", ["dev"])]
        sent = sum(expected.values())

        qs = poll(lf, "Questions", run_filter, start, lambda r: r and r[0].get("count_count") == sent)
        got = qs[0].get("count_count") if qs else None
        record("widget 'Questions' = questions sent", got == sent, f"{got} of {sent}")

        want = {f"answer.{k}": v for k, v in expected.items()}
        out = poll(lf, "Answer outcomes", run_filter, start,
                   lambda r: {x["name"]: x["count_count"] for x in r} == want)  # fmt: skip
        seen = {x["name"]: x["count_count"] for x in out}
        record("widget 'Answer outcomes' = answer_source counts sent", seen == want, json.dumps(seen))

        errs = poll(lf, "Errors (503)", run_filter, start, lambda r: r and r[0].get("count_count") == 1)
        got = errs[0].get("count_count") if errs else None
        record("widget 'Errors (503)' counts the busy rejection", got == 1, str(got))

        steps = poll(lf, "Latency per step (ms)", run_filter, start,
                     lambda r: STEP_SPANS <= {x["name"] for x in r})  # fmt: skip
        by = {x["name"]: x for x in steps}
        timed = all((by.get(n) or {}).get("p95_latency") is not None for n in STEP_SPANS)
        record(
            "widget 'Latency per step' has every step, with p50/p95",
            STEP_SPANS <= set(by) and timed,
            ", ".join(f"{n} p95 {round(by[n]['p95_latency'])}" for n in sorted(by) if n in STEP_SPANS),
        )
        ask_row = by.get("ask", {})
        record(
            "p95 request latency of this run <= 20 s",
            (ask_row.get("p95_latency") or 1e9) <= dash.P95_TARGET_MS,
            f"p50 {ask_row.get('p50_latency')} ms, p95 {ask_row.get('p95_latency')} ms",
        )
        answered = sum(v for k, v in expected.items() if k in ("documents", "general_knowledge"))
        models = poll(lf, "Model that wrote the answer", run_filter, start,
                      lambda r: sum(x["count_count"] for x in r) >= answered)  # fmt: skip
        record(
            "widget 'Model that wrote the answer' covers every answer",
            sum(x["count_count"] for x in models) >= answered,
            json.dumps({x["providedModelName"]: x["count_count"] for x in models}),
        )
    finally:
        sh(["docker", "rm", "-f", TEMP])
        sh(["docker", "rmi", IMAGE])
    gone = subprocess.run(
        ["docker", "ps", "-a", "-q", "-f", f"name=^{TEMP}$"], capture_output=True, text=True
    )
    record("temporary container and image removed", not gone.stdout.strip(), TEMP)
    record("hosted container not restarted", started_at(HOSTED) == hosted_before, HOSTED)

    try:
        board_id, ids = dash.build(lf)
        board = lf.api.unstable.dashboards.get(board_id)
        placed = {p.widget_id for p in board.definition.widgets}
        record(
            f"dashboard '{dash.DASHBOARD}' built with every widget",
            placed == set(ids.values()) and len(placed) == len(dash.widgets()),
            f"{len(placed)} tiles; {dash.project_url(lf, board_id)}",
        )
    except Exception as e:  # noqa: BLE001
        record(
            f"dashboard '{dash.DASHBOARD}' built with every widget", False, f"{type(e).__name__}: {e}"[:200]
        )
    end = datetime.now(UTC)
    broken = []
    for w in dash.widgets():
        try:
            dash.run_query(lf, dash.query(w, end - timedelta(days=7), end))
        except Exception as e:  # noqa: BLE001
            broken.append(f"{w.name} ({type(e).__name__})")
    record(
        "every widget's query runs (last 7 days)",
        not broken,
        ", ".join(broken) or f"{len(dash.widgets())} ok",
    )
    return finish()


if __name__ == "__main__":
    sys.exit(main())
