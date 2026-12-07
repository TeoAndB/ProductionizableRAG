"""Core AI Service stage 07 check: the local quality gate (tests, coverage, types, pre-commit).

Run from knowledge-assistant/ with the stack up:  .venv/bin/python _tools/check_tests.py
1. ruff check and ruff format --check clean; mypy src clean
2. the offline suite passes at or above the coverage floor with every container address pointed at a
   non-routable host (proves it needs no container)
3. `pytest -m integration` passes against the running stack, nothing skipped
4. pre-commit: every hook passes on all tracked files and on the new (untracked) files of this stage
5. pre-commit rejects a `.env` file and a file holding a Langfuse-shaped key (probes, removed afterwards)
6. the api image still builds
Writes pipelines/core-ai-service/stages/07_tests-ci/output/check.md (first line `pass` or `fail: <why>`).
GitHub Actions is deployment stage 04_ci (D30); it will run the same commands.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]  # knowledge-assistant/
REPO = ROOT.parent
sys.path.insert(0, str(ROOT / "_tools"))

from check_ask import compose_cmd  # noqa: E402

OUT = ROOT / "pipelines/core-ai-service/stages/07_tests-ci/output/check.md"
PRE_COMMIT = str(ROOT / ".venv/bin/pre-commit")
NOWHERE = "203.0.113.1"  # TEST-NET-3: never routed
OFFLINE_ENV = {
    "POSTGRES_HOST": NOWHERE,
    "LITELLM_BASE_URL": f"http://{NOWHERE}:4000",
    "LANGFUSE_PUBLIC_KEY": "",
    "LANGFUSE_SECRET_KEY": "",
    "LANGFUSE_HOST": f"http://{NOWHERE}",
}


def sh(
    cmd: list[str], cwd: Path = ROOT, env: dict[str, str] | None = None, timeout: int = 900
) -> tuple[int, str]:
    p = subprocess.run(
        cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, env={**os.environ, **(env or {})}
    )
    return p.returncode, (p.stdout + p.stderr).strip()


def last(text: str) -> str:
    lines = [line for line in text.splitlines() if line.strip()]
    return lines[-1][:140] if lines else ""


def passed(text: str) -> str:
    m = re.search(r"^\d+ passed.*$", text, re.M)
    return m.group(0)[:140] if m else last(text)


def main() -> int:
    rows: list[tuple[str, bool, str]] = []

    def record(name: str, ok: bool, detail: str) -> None:
        rows.append((name, ok, detail))

    rc, out = sh([".venv/bin/ruff", "check", "src", "tests", "_tools"])
    record("ruff check", rc == 0, last(out))
    rc, out = sh([".venv/bin/ruff", "format", "--check", "src", "tests", "_tools"])
    record("ruff format --check", rc == 0, last(out))
    rc, out = sh([".venv/bin/mypy"])
    record("mypy src", rc == 0, last(out))

    rc, out = sh(
        [".venv/bin/python", "-m", "pytest", "-q", "--cov", "-p", "no:cacheprovider"], env=OFFLINE_ENV
    )
    cov = re.search(r"Total coverage: ([\d.]+)%", out)
    floor = re.search(r"Required test coverage of ([\d.]+)%", out)
    record(
        "offline suite, containers unreachable, coverage at or above the floor",
        rc == 0 and bool(cov),
        f"{passed(out)}; coverage {cov.group(1) if cov else '?'} % "
        f"(floor {floor.group(1) if floor else '?'} %, rag.service + rag.common)",
    )
    (ROOT / ".coverage").unlink(missing_ok=True)

    rc, out = sh([".venv/bin/python", "-m", "pytest", "-q", "-m", "integration", "-p", "no:cacheprovider"])
    summary = passed(out)
    record(
        "integration tests against the running stack, none skipped",
        rc == 0 and "passed" in summary and "skipped" not in summary,
        summary,
    )

    rc, out = sh([PRE_COMMIT, "run", "--all-files"], cwd=REPO)
    record(
        "pre-commit run --all-files (tracked files)", rc == 0, "every hook passed" if rc == 0 else last(out)
    )
    rc, untracked = sh(
        ["git", "ls-files", "--others", "--exclude-standard", "--", "knowledge-assistant"], cwd=REPO
    )
    new = [f for f in untracked.splitlines() if f.strip()]
    rc, out = sh([PRE_COMMIT, "run", "--files", *new], cwd=REPO) if new else (0, "no new files")
    record("pre-commit on this stage's new files", rc == 0, f"{len(new)} files" if rc == 0 else last(out))

    rc, out = sh([PRE_COMMIT, "run", "no-env-file", "--files", "knowledge-assistant/.env"], cwd=REPO)
    record("pre-commit rejects .env", rc != 0 and "Failed" in out, "rejected" if rc != 0 else "NOT rejected")
    probe = ROOT / "_tools" / "_probe_langfuse_key.txt"
    # Built at run time, so this file itself holds nothing key-shaped for the hook to find.
    probe.write_text("LANGFUSE_SECRET_KEY=" + "-".join(["sk", "lf", "0123abcd", "0000", "4000"]) + "\n")
    try:
        rc, out = sh(
            [PRE_COMMIT, "run", "no-langfuse-keys", "--files", str(probe.relative_to(REPO))], cwd=REPO
        )
    finally:
        probe.unlink(missing_ok=True)
    record("pre-commit rejects a Langfuse-shaped key", rc != 0 and "Failed" in out, "rejected; probe removed")

    sha = sh(["git", "rev-parse", "--short", "HEAD"], cwd=REPO)[1]
    rc, out = sh([*compose_cmd(), "build", "api"], env={"GIT_SHA": sha})
    record("api image builds", rc == 0, last(out))

    (ROOT / ".coverage").unlink(missing_ok=True)  # left by the pre-commit pytest hook (gitignored anyway)
    failed = [n for n, ok, _ in rows if not ok]
    verdict = "pass" if not failed else f"fail: {', '.join(failed)}"
    lines = [
        verdict,
        "",
        f"# 07_tests-ci - check ({datetime.now(UTC):%Y-%m-%d %H:%M} UTC)",
        "",
        "Command: `.venv/bin/python _tools/check_tests.py` (local gate; GitHub Actions: deployment `04_ci`).",
        "",
        "| Check | Result | Detail |",
        "|---|---|---|",
        *[f"| {n} | {'ok' if ok else 'FAIL'} | {d.replace('|', '/')} |" for n, ok, d in rows],
        "",
        "Script check only: the stage is complete when the tech lead signs it off.",
    ]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
