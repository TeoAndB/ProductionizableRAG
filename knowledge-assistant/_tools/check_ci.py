"""Deployment stage 04 check: the CI workflow is safe, and its 4 jobs pass here before GitHub runs them (D30).

Run from knowledge-assistant/:  .venv/bin/python _tools/check_ci.py
Needs Docker (actionlint and gitleaks run from images pinned by digest; nothing is installed on the laptop).

1. actionlint on ../.github/workflows/ci.yml
2. the safety rules, read from the YAML: `permissions: contents: read` and no job widens it; no
   `pull_request_target` or `workflow_run`; only GitHub-hosted `ubuntu-*` runners (never `self-hosted`);
   every action pinned to a 40-character commit SHA, every image to a digest; no `secrets.` at all; checkout
   never keeps the token; the 4 jobs `lint`, `test`, `secrets`, `image`; triggers on PRs and pushes to `main`
3. the same 4 jobs, locally, on a clean copy of the files git would commit (no .env, no .venv, no caches):
   lint (ruff at the poetry.lock version, shellcheck, links), test (offline pytest with the coverage floor,
   mypy), secrets (gitleaks over the whole history and the uncommitted files), image (compose config with a
   dummy env, docker build, tag removed afterwards)
Writes pipelines/deployment/stages/04_ci/output/check.md: `fail: <why>` or
`provisional: awaiting human review` (the tech lead pushes, opens a PR and sees 4 green checks).
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
WORKFLOW = REPO / ".github/workflows/ci.yml"
OUT = ROOT / "pipelines/deployment/stages/04_ci/output/check.md"
ACTIONLINT = "rhysd/actionlint@sha256:b1934ee5f1c509618f2508e6eb47ee0d3520686341fec936f3b79331f9315667"
GITLEAKS = "ghcr.io/gitleaks/gitleaks@sha256:c00b6bd0aeb3071cbcb79009cb16a60dd9e0a7c60e2be9ab65d25e6bc8abbb7f"
JOBS = {"lint", "test", "secrets", "image"}
PINNED_ACTION = re.compile(r"^[\w.-]+/[\w./-]+@[0-9a-f]{40}$")
IMAGE_REF = re.compile(r"\b((?:[\w.-]+/)+[\w.-]+:[\w.-]+(?:@sha256:[0-9a-f]{64})?)")

rows: list[tuple[str, bool, str]] = []


def record(name: str, ok: bool, detail: str = "") -> None:
    rows.append((name, ok, detail))
    print(f"[{'ok' if ok else 'fail':>4}] {name}: {detail}")


def run(
    cmd: list[str], cwd: Path = ROOT, timeout: int = 1200, env: dict[str, str] | None = None
) -> tuple[bool, str]:
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, env=env)
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, f"{cmd[0]}: {e}"
    return p.returncode == 0, (p.stdout + p.stderr).strip()


def last(text: str) -> str:
    lines = [line for line in text.splitlines() if line.strip()]
    return lines[-1][:140] if lines else "clean"


# ---------------------------------------------------------------- 1-2: the workflow


def check_workflow() -> None:
    ok, out = run(
        [
            "docker",
            "run",
            "--rm",
            "-v",
            f"{REPO}:/repo:ro",
            "-w",
            "/repo",
            ACTIONLINT,
            "-no-color",
            "-oneline",
        ]
    )
    record("actionlint", ok, last(out))
    # actions/checkout runs `git submodule foreach`: a submodule link with no .gitmodules entry fails each job
    # before it starts (found on the first GitHub run, 2026-12-08). The clean copy below cannot see this.
    ok, out = run(["git", "submodule", "status"], cwd=REPO)
    links = run(["git", "ls-files", "-s"], cwd=REPO)[1]
    gitlinks = [line.split("\t")[-1] for line in links.splitlines() if line.startswith("160000")]
    record(
        "the repository checks out on GitHub (submodules valid)",
        ok,
        last(out) if not ok else f"{len(gitlinks)} submodules",
    )

    raw_text = WORKFLOW.read_text()
    wf: dict[Any, Any] = yaml.safe_load(raw_text)
    # Text checks look at the YAML without comments (the header comment names the forbidden things).
    text = yaml.safe_dump(wf, sort_keys=False)
    on = wf.get(True) or wf.get("on") or {}  # YAML 1.1 reads the key `on` as True
    jobs: dict[str, Any] = wf.get("jobs", {})

    record(
        "triggers: pull_request and push to main only (+ manual)",
        set(on) <= {"pull_request", "push", "workflow_dispatch"}
        and on.get("pull_request", {}).get("branches") == ["main"]
        and on.get("push", {}).get("branches") == ["main"],
        ", ".join(on),
    )
    record(
        "no pull_request_target / workflow_run", not re.search(r"pull_request_target|workflow_run", text), ""
    )
    job_perms = {n: j.get("permissions") for n, j in jobs.items() if "permissions" in j}
    record(
        "token read-only: permissions contents: read, no job widens it",
        wf.get("permissions") == {"contents": "read"}
        and all(p in ({"contents": "read"}, {}) for p in job_perms.values()),
        f"workflow {wf.get('permissions')}, jobs {job_perms or 'inherit'}",
    )
    runners = {n: j.get("runs-on") for n, j in jobs.items()}
    record(
        "GitHub-hosted ubuntu runners only, never self-hosted",
        all(isinstance(r, str) and r.startswith("ubuntu-") for r in runners.values())
        and "self-hosted" not in text,
        str(sorted({str(r) for r in runners.values()})),
    )
    record("the 4 jobs: lint, test, secrets, image", set(jobs) == JOBS, ", ".join(jobs))
    uses = [s["uses"] for j in jobs.values() for s in j.get("steps", []) if "uses" in s]
    unpinned = [u for u in uses if not PINNED_ACTION.match(u)]
    record(
        "every action pinned to a full commit SHA",
        bool(uses) and not unpinned,
        f"{len(uses)} uses; {unpinned or 'all pinned'}",
    )
    images = [
        m for j in jobs.values() for s in j.get("steps", []) for m in IMAGE_REF.findall(str(s.get("run", "")))
    ]
    loose = [i for i in images if "@sha256:" not in i]
    record(
        "every container image pinned to a digest",
        not loose,
        f"{len(images)} images; {loose or 'all pinned'}",
    )
    record("no secrets used", "secrets." not in text, "")
    checkouts = [
        s
        for j in jobs.values()
        for s in j.get("steps", [])
        if str(s.get("uses", "")).startswith("actions/checkout@")
    ]
    record(
        "checkout never keeps the token",
        bool(checkouts) and all(s.get("with", {}).get("persist-credentials") is False for s in checkouts),
        f"{len(checkouts)} checkouts",
    )
    deps = REPO / ".github/dependabot.yml"
    eco = (
        {u["package-ecosystem"] for u in (yaml.safe_load(deps.read_text()) or {}).get("updates", [])}
        if deps.exists()
        else set()
    )
    record("dependabot: github-actions and pip", {"github-actions", "pip"} <= eco, ", ".join(sorted(eco)))


# ---------------------------------------------------------------- 3: the jobs, locally


def clean_copy(dest: Path) -> None:
    """The files git would commit now (tracked + untracked, minus .gitignore'd): what CI checks out."""
    ok, out = run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=REPO)
    for rel in filter(None, out.split("\0")):
        src = REPO / rel
        if src.is_file() and not src.is_symlink():
            target = dest / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, target)


def job_lint(ws: Path) -> None:
    locked = run([sys.executable, "-I", "_tools/locked_version.py", "ruff"], cwd=ws)[1]
    have = run([str(ROOT / ".venv/bin/ruff"), "--version"])[1]
    record("lint: ruff is the poetry.lock version", have.endswith(locked), f"{have} / lock {locked}")
    ruff = str(ROOT / ".venv/bin/ruff")
    ok1, o1 = run([ruff, "check", "src", "tests", "_tools"], cwd=ws)
    ok2, o2 = run([ruff, "format", "--check", "src", "tests", "_tools"], cwd=ws)
    record("lint: ruff check + format --check", ok1 and ok2, f"{last(o1)} | {last(o2)}")
    record(
        "lint: shellcheck host.sh", *(lambda r: (r[0], last(r[1])))(run(["shellcheck", "host.sh"], cwd=ws))
    )
    ok, out = run(["python3", "-I", "_tools/links.py", "--skip", "core-ai-service"], cwd=ws)
    record("lint: links.py (signed core contracts skipped, as in CI)", ok, last(out))


def job_test(ws: Path) -> None:
    # The project venv's packages, but the copy's source (PYTHONPATH beats the editable install); no .env.
    env = {"PATH": f"{ROOT / '.venv/bin'}:/usr/bin:/bin", "PYTHONPATH": str(ws / "src"), "HOME": str(ws)}
    ok, out = run(
        [
            str(ROOT / ".venv/bin/python"),
            "-m",
            "pytest",
            "-q",
            "--cov",
            "--no-header",
            "-p",
            "no:cacheprovider",
        ],
        cwd=ws,
        env=env,
    )
    total = next((line for line in out.splitlines() if line.startswith("TOTAL")), "")
    record("test: offline pytest, coverage floor", ok, f"{last(out)} | {' '.join(total.split())}")
    ok, out = run([str(ROOT / ".venv/bin/mypy")], cwd=ws, env=env)
    record("test: mypy", ok, last(out))


def job_secrets(ws: Path) -> None:
    ok, out = run(
        [
            "docker",
            "run",
            "--rm",
            "-v",
            f"{REPO}:/repo:ro",
            GITLEAKS,
            "git",
            "/repo",
            "--no-banner",
            "--redact",
            "--exit-code",
            "1",
        ]
    )
    record("secrets: gitleaks, whole git history", ok, last(out))
    ok, out = run(
        [
            "docker",
            "run",
            "--rm",
            "-v",
            f"{ws}:/scan:ro",
            GITLEAKS,
            "dir",
            "/scan",
            "--no-banner",
            "--redact",
            "--exit-code",
            "1",
        ]
    )
    record("secrets: gitleaks, files about to be committed", ok, last(out))


def job_image(ws: Path) -> None:
    env_file = ws / "ci.env"
    env_file.write_text(run(["python3", "-I", "_tools/dummy_env.py"], cwd=ws)[1] + "\n")
    base = ["docker", "compose", "-f", "infra/compose.yml"]
    ok1, o1 = run([*base, "--env-file", str(env_file), "config", "-q"], cwd=ws)
    hosted = [*base, "-f", "infra/compose.gpu.yml", "-f", "infra/compose.hosted.yml"]
    ok2, o2 = run([*hosted, "--env-file", str(env_file), "config", "-q"], cwd=ws)
    record(
        "image: compose config (dev; gpu + hosted) with a dummy env", ok1 and ok2, f"{last(o1)} | {last(o2)}"
    )
    ok, out = run(
        ["docker", "build", "-q", "--build-arg", "GIT_SHA=ci", "-t", "knowledge-assistant-api:ci", "."],
        cwd=ws,
    )
    record("image: docker build of the api", ok, last(out)[:80])
    run(["docker", "image", "rm", "knowledge-assistant-api:ci"])


def main() -> int:
    check_workflow()
    with tempfile.TemporaryDirectory(prefix="ka-ci-") as tmp:
        clean_copy(Path(tmp))
        ws = Path(tmp) / "knowledge-assistant"
        record(
            "clean copy has no .env and no .venv",
            not (ws / ".env").exists() and not (ws / ".venv").exists(),
            tmp,
        )
        job_lint(ws)
        job_test(ws)
        job_secrets(ws)
        job_image(ws)

    failed = [n for n, ok, _ in rows if not ok]
    verdict = f"fail: {', '.join(failed)}" if failed else "provisional: awaiting human review"
    lines = [
        verdict,
        "",
        f"# 04_ci - check ({datetime.now(UTC):%Y-%m-%d %H:%M} UTC)",
        "",
        "Command: `.venv/bin/python _tools/check_ci.py` (the workflow's rules, then its 4 jobs run locally).",
        "",
        "| Check | Result | Detail |",
        "|---|---|---|",
        *[f"| {n} | {'ok' if ok else 'fail'} | {d.replace('|', '/')} |" for n, ok, d in rows],
        "",
        "Still for a person (the tech lead), on GitHub:",
        "- push `secure-hosting` and open a pull request to `main`: 4 green checks",
        "  (lint, test, secrets, image)",
        "- one-time settings (see `HOSTING.md` section 8): a ruleset on `main` (pull request required,",
        "  the 4 checks must pass, no force-push, no deletion); Actions > fork pull request workflows:",
        "  require approval for all outside collaborators",
        "- a throw-away PR with a deliberately failing test shows red and cannot be merged; close it",
        "",
        "When these are done and the tech lead signs off, the first line becomes `pass`.",
    ]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines) + "\n")
    print(f"\n{verdict}\nwrote {OUT.relative_to(ROOT)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
