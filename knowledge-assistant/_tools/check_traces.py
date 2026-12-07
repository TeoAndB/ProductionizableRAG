"""Core AI Service stage 06 check: Langfuse traces from the running `api` container, masked (D31).

Run from knowledge-assistant/ with the stack up:  .venv/bin/python _tools/check_traces.py
1. ruff; unit and API tests (tracing tests use an in-memory exporter)
2. the Langfuse keys and salt are in .env (never printed); the host is Langfuse Cloud EU; the keys
   authenticate
3. rebuild and restart the `api` container with GIT_SHA; tracing is on
4. live, 3 questions: SKAT (documents), the weather (general), the VaR limit as trading-desk (restricted);
   each trace is fetched through the Langfuse public API:
   - the step spans are there, each with a latency; generations carry the model and tokens
   - the restricted trace has no "2.4 million" anywhere, and shows its chunks as `[restricted: ...]`
   - `user_id` is a hash, not a login or group name; `environment` and `release` are set
5. drill: LANGFUSE_HOST pointed at an unreachable address -> /ask still 200, at most 1 s slower; host restored
6. the container's memory stays below its limit
Writes pipelines/core-ai-service/stages/06_tracing/output/check.md (first line `pass` or `fail: <why>`).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "_tools"))

from check_ask import compose_cmd, http, memory, wait_healthy  # noqa: E402

from rag.common.settings import Settings  # noqa: E402

OUT = ROOT / "pipelines/core-ai-service/stages/06_tracing/output/check.md"
CONTAINER = "knowledge-assistant-api-1"
EU_HOST = "https://cloud.langfuse.com"
UNREACHABLE = "http://10.255.255.1:9"  # non-routable: connections hang until the export timeout
SECRET = "2.4 million"
STEPS = {"guardrail", "retrieve", "grade"}
BY_SOURCE = {"documents": {"generate", "validate_citations"}, "general_knowledge": {"answer_general"}}
NOT_IDS = {"dev", "employee", "trading", "trading-desk", "all-employees", "compliance", "admin"}


def sh(cmd: list[str], env: dict[str, str] | None = None, timeout: int = 900) -> tuple[bool, str]:
    p = subprocess.run(
        cmd, cwd=ROOT, capture_output=True, text=True, timeout=timeout, env={**os.environ, **(env or {})}
    )
    lines = (p.stdout + p.stderr).strip().splitlines()
    return p.returncode == 0, lines[-1] if lines else ""


def git_sha() -> str:
    sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    dirty = subprocess.run(
        ["git", "status", "--porcelain", "--", "."], cwd=ROOT, capture_output=True, text=True
    )
    return sha.stdout.strip() + ("-dirty" if dirty.stdout.strip() else "")


def as_dict(obj: Any) -> dict[str, Any]:
    """The API's own (camelCase) field names: userId, endTime, usageDetails, isRootObservation."""
    if hasattr(obj, "dict"):  # the SDK's models alias to camelCase in .dict() (not in model_dump)
        return json.loads(json.dumps(obj.dict(), default=str))
    return json.loads(json.dumps(obj, default=str))


FIELDS = "core,basic,io,metadata,model,usage,metrics,trace_context"


def fetch(lf: Any, trace_id: str, want: set[str], seconds: int = 120) -> dict[str, Any] | None:
    """Every observation of the trace (all fields), once every wanted step has been ingested.

    SDK v5 reads traces through the observations API (the real-time read path); trace-level fields (user id,
    environment, release, tags) are on the root observation."""
    since = datetime.now(UTC) - timedelta(hours=1)
    end = time.time() + seconds
    while time.time() < end:
        try:
            obs: list[dict[str, Any]] = []
            cursor = None
            while True:
                page = lf.api.observations.get_many(
                    trace_id=trace_id, from_start_time=since, limit=100, fields=FIELDS, cursor=cursor
                )
                obs += [as_dict(o) for o in page.data]
                cursor = getattr(page.meta, "cursor", None)
                if not cursor:
                    break
            if want <= {o.get("name") for o in obs}:
                root = next((o for o in obs if o.get("isRootObservation")), {})
                return {"root": root, "observations": obs}
        except Exception as e:  # noqa: BLE001 - a transient API error; retried until the deadline
            print(f"  (fetch {trace_id[:8]}: {type(e).__name__})")
        time.sleep(5)
    return None


def logs_since(since: str) -> str:
    p = subprocess.run(["docker", "logs", "--since", since, CONTAINER], capture_output=True, text=True)
    return p.stdout + p.stderr


def main() -> int:
    rows: list[tuple[str, bool, str]] = []

    def record(name: str, ok: bool, detail: str) -> None:
        rows.append((name, ok, detail))

    def finish() -> int:
        failed = [n for n, ok, _ in rows if not ok]
        verdict = "pass" if not failed else f"fail: {', '.join(failed)}"
        out = [
            verdict,
            "",
            f"# 06_tracing - check ({datetime.now(UTC):%Y-%m-%d %H:%M} UTC)",
            "",
            "Command: `.venv/bin/python _tools/check_traces.py` (live: the rebuilt `api` container and "
            "Langfuse Cloud EU).",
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

    record("ruff check", *sh([".venv/bin/ruff", "check", "src", "tests", "_tools/check_traces.py"]))
    record(
        "unit and API tests (tracing with an in-memory exporter)",
        *sh([".venv/bin/python", "-m", "pytest", "-q", "-m", "not integration", "tests/unit", "tests/api"]),
    )

    s = Settings()  # type: ignore[call-arg]
    missing = [
        n
        for n, v in [
            ("LANGFUSE_PUBLIC_KEY", s.langfuse_public_key),
            ("LANGFUSE_SECRET_KEY", s.langfuse_secret_key.get_secret_value()),
            ("TRACE_SALT", s.trace_salt.get_secret_value()),
        ]
        if not v.strip()
    ]
    record(
        "Langfuse keys and salt in .env (values not shown)",
        not missing,
        f"missing: {missing}" if missing else "set",
    )
    if missing:
        return finish()
    record("host is Langfuse Cloud EU", s.langfuse_host.rstrip("/") == EU_HOST, s.langfuse_host)
    record("masking on (TRACE_RESTRICTED_CONTENT=false)", not s.trace_restricted_content, "")

    from langfuse import Langfuse

    lf = Langfuse(
        public_key=s.langfuse_public_key,
        secret_key=s.langfuse_secret_key.get_secret_value(),
        host=s.langfuse_host,
        tracing_enabled=False,  # this client only reads traces
    )
    try:
        auth = bool(lf.auth_check())
        detail = "auth_check ok"
    except Exception as e:  # noqa: BLE001
        auth, detail = False, type(e).__name__
    record("the keys authenticate", auth, detail)
    if not auth:
        return finish()

    sha = git_sha()
    compose = compose_cmd()
    ok, last = sh([*compose, "build", "api"], env={"GIT_SHA": sha})
    record("api image rebuilt", ok, f"GIT_SHA={sha}; {last[:100]}")
    started = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    ok, last = sh([*compose, "up", "-d", "--force-recreate", "api"], env={"GIT_SHA": sha})
    healthy = ok and wait_healthy()
    record("api container restarted and healthy", healthy, last[:120])
    record("tracing on in the container", "tracing on: " + EU_HOST in logs_since(started), "startup log line")

    def ask(question: str, groups: str | None = None) -> tuple[int, dict[str, Any], float]:
        t = time.perf_counter()
        status, body = http("POST", "/ask", {"question": question}, groups)
        return status, body, round(time.perf_counter() - t, 2)

    ask("Warm-up: what is the average cost method?")
    questions = [
        ("SKAT", "What tax rate applies to share income in 2027, and up to what amount?", None, "documents"),
        ("weather", "What's the weather in Copenhagen tomorrow?", None, "general_knowledge"),
        (
            "VaR as trading-desk",
            "What is the daily VaR limit for the Nordic power desk?",
            "trading-desk",
            "documents",
        ),
    ]
    answers: dict[str, tuple[int, dict[str, Any], float]] = {}
    for label, q, groups, source in questions:
        answers[label] = ask(q, groups)
        st, body, secs = answers[label]
        record(
            f"/ask {label} -> {source}",
            st == 200 and body.get("answer_source") == source,
            f"{st}, {body.get('answer_source')}, {secs} s, trace {body.get('trace_id', '')[:12]}…",
        )

    for label, _, groups, _ in questions:
        st, body, _ = answers[label]
        source = body.get("answer_source", "")
        want = {"ask"} | STEPS | BY_SOURCE.get(source, set())
        t = fetch(lf, body.get("trace_id", ""), want) if st == 200 else None
        if t is None:
            record(
                f"trace {label}: fetched with every step",
                False,
                f"missing after 120 s; wanted {sorted(want)}",
            )
            continue
        obs = t.get("observations", [])
        names = {o.get("name") for o in obs}
        timed = all(o.get("endTime") and o.get("startTime") for o in obs if o.get("name") in want)
        record(
            f"trace {label}: every step span, each with a latency",
            want <= names and timed,
            ", ".join(sorted(n for n in names if n)),
        )
        gens = [o for o in obs if str(o.get("type", "")).upper() == "GENERATION"]
        usage_ok = all(o.get("model") and (o.get("usageDetails") or {}).get("input", 0) > 0 for o in gens)
        record(
            f"trace {label}: generations carry model and tokens",
            bool(gens) and usage_ok,
            f"{len(gens)} generations, models {sorted({o.get('model') for o in gens})}",
        )
        root = t["root"]
        uid = root.get("userId") or ""
        record(f"trace {label}: user_id is a hash", len(uid) == 16 and uid not in NOT_IDS, f"{uid[:6]}…")
        env, rel = root.get("environment"), root.get("release")
        record(f"trace {label}: environment and release set", env == "dev" and rel == sha, f"{env}, {rel}")
        if groups:
            dump = json.dumps(t["observations"])  # every field of every observation, io included
            record(
                f"trace {label}: no '{SECRET}' anywhere",
                SECRET not in dump,
                f"{len(dump)} characters scanned",
            )
            record(
                f"trace {label}: chunks shown as [restricted: ...]",
                "[restricted:" in dump,
                "marker present" if "[restricted:" in dump else "no marker",
            )

    # Drill: Langfuse unreachable. Compare the fastest of 2 runs of the same question, before and during.
    skat = questions[0][1]
    before = min(ask(skat)[2] for _ in range(2))
    ok, _ = sh([*compose, "up", "-d", "api"], env={"GIT_SHA": sha, "LANGFUSE_HOST": UNREACHABLE})
    during = [ask(skat) for _ in range(2)] if ok and wait_healthy() else []
    fastest = min((r[2] for r in during), default=999.0)
    record(
        "drill: Langfuse unreachable -> /ask 200, at most 1 s slower",
        bool(during) and all(r[0] == 200 for r in during) and fastest - before <= 1.0,
        f"before {before} s, during {fastest} s, statuses {[r[0] for r in during]}",
    )
    restored_at = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    ok, _ = sh([*compose, "up", "-d", "api"], env={"GIT_SHA": sha})
    record(
        "host restored, tracing on again",
        ok and wait_healthy() and ("tracing on: " + EU_HOST) in logs_since(restored_at),
        EU_HOST,
    )

    used, limit = memory()
    record("api memory below its limit", used < 0.8 * limit, f"{used:.0f} MiB of {limit:.0f} MiB")
    return finish()


if __name__ == "__main__":
    sys.exit(main())
