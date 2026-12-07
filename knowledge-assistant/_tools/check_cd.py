"""Deployment stage 05 check: a drill of the laptop deployer (D30), with a local bare repository as `origin`.

Run from knowledge-assistant/ with the stack up:  .venv/bin/python _tools/check_cd.py
Uses the real containers (only the `api` is restarted), a temporary deploy clone and state folder, and a fake
CI status file instead of GitHub. Nothing is pushed anywhere; the real deploy clone and state are not touched.

  A  a commit whose CI passed      -> deployed, /health/live reports it, smoke test passes
  B  a commit whose CI failed      -> skipped, A keeps running
  C  a commit that breaks the app  -> rolled back to A's image within 3 minutes, remembered as failed
  D  a passing commit while paused -> nothing happens; after resume -> deployed
  E  nothing new                   -> nothing happens
Afterwards the api is rebuilt from this working copy in hosted mode, as before the drill.
Writes pipelines/deployment/stages/05_cd/output/check.md: `fail: <why>` or
`provisional: awaiting human review` (the tech lead merges a PR on GitHub and sees it live).
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
OUT = ROOT / "pipelines/deployment/stages/05_cd/output/check.md"
PY = str(ROOT / ".venv/bin/python")
GIT_ID = ["-c", "user.name=deploy-drill", "-c", "user.email=drill@localhost", "-c", "commit.gpgsign=false"]
LOGIN_HTML, TITLE, TITLE_B = (
    "knowledge-assistant/src/rag/service/web/login.html",
    "<h1>Knowledge Assistant</h1>",
    "<h1>Knowledge Assistant (B)</h1>",
)
MAIN_PY, LOGGER = "knowledge-assistant/src/rag/service/main.py", "logger = logging.getLogger(__name__)\n"
BROKEN = 'raise RuntimeError("drill: a broken release")\n'
HEALTH_TIMEOUT = 60  # the app starts in a few seconds; a broken release is given a minute

rows: list[tuple[str, bool, str]] = []


def record(name: str, ok: bool, detail: str = "") -> None:
    rows.append((name, ok, detail))
    print(f"[{'ok' if ok else 'fail':>4}] {name}: {detail}", flush=True)


def sh(cmd: list[str], cwd: Path = ROOT, timeout: int = 900) -> tuple[int, str]:
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    return p.returncode, (p.stdout + p.stderr).strip()


def release() -> str | None:
    try:
        with urllib.request.urlopen("http://127.0.0.1:8000/api/v1/health/live", timeout=3) as r:
            return str(json.load(r).get("release"))
    except OSError:
        return None


class Drill:
    def __init__(self, tmp: Path) -> None:
        self.seed = tmp / "seed"
        self.origin = tmp / "origin.git"
        self.clone = tmp / "clone"
        self.state = tmp / "state"
        self.ci = tmp / "ci.json"
        self.ci.write_text("{}")

    def setup(self) -> str:
        """The files git would commit now, as one commit on `main` of a bare repository."""
        _, out = sh(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=REPO)
        for rel in filter(None, out.split("\0")):
            src = REPO / rel
            if src.is_file() and not src.is_symlink():
                (self.seed / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, self.seed / rel)
        sh(["git", "init", "-q", "-b", "main", str(self.seed)])
        sh(["git", *GIT_ID, "-C", str(self.seed), "add", "-A"])
        sh(["git", *GIT_ID, "-C", str(self.seed), "commit", "-q", "-m", "drill: base"])
        sh(["git", "init", "-q", "--bare", "-b", "main", str(self.origin)])
        sh(["git", "-C", str(self.seed), "push", "-q", str(self.origin), "main"])
        # Clone the local bare repository first: `init` then only links .env and .venv (never GitHub).
        sh(["git", "clone", "-q", str(self.origin), str(self.clone)])
        sh([PY, "_tools/deploy.py", "init", "--clone", str(self.clone)])
        return self.head()

    def head(self) -> str:
        return sh(["git", "-C", str(self.seed), "rev-parse", "HEAD"])[1]

    def commit(self, edits: list[tuple[str, str, str]], message: str, ci: str) -> str:
        for path, old, new in edits:
            file = self.seed / path
            text = file.read_text()
            assert old in text, f"{path}: {old!r} not found"
            file.write_text(text.replace(old, new, 1))
        sh(["git", *GIT_ID, "-C", str(self.seed), "commit", "-q", "-am", message])
        sh(["git", "-C", str(self.seed), "push", "-q", str(self.origin), "main"])
        sha = self.head()
        self.set_ci(sha, ci)
        return sha

    def set_ci(self, sha: str, conclusion: str) -> None:
        data = json.loads(self.ci.read_text())
        data[sha] = conclusion
        self.ci.write_text(json.dumps(data))

    def run(self, *extra: str) -> tuple[int, str, float]:
        start = time.time()
        rc, out = sh(
            [
                PY, "_tools/deploy.py", *(extra or ("run",)),
                "--clone", str(self.clone), "--state", str(self.state),
                "--fake-ci", str(self.ci), "--health-timeout", str(HEALTH_TIMEOUT),
            ],
            timeout=1200,
        )  # fmt: skip
        return rc, out, time.time() - start

    def deployed(self) -> dict:
        try:
            return dict(json.loads((self.state / "deployed.json").read_text()))
        except (OSError, json.JSONDecodeError):
            return {}


def last(text: str) -> str:
    lines = [line for line in text.splitlines() if line.strip()]
    return lines[-1][:160] if lines else ""


def drill(d: Drill) -> None:
    a = d.setup()
    record(
        "drill set up: bare origin, deploy clone, .env and .venv linked",
        (d.clone / "knowledge-assistant/.env").exists(),
        a[:7],
    )

    # A: a passing commit
    d.set_ci(a, "success")
    rc, out, secs = d.run()
    st = d.deployed()
    record(
        "A: CI passed -> deployed, live reports it, smoke ok",
        rc == 0 and st.get("commit") == a and st.get("result") == "ok" and release() == a[:7],
        f"{secs:.0f} s; live {release()}; {last(out)}",
    )

    # B: CI failed
    b = d.commit([(LOGIN_HTML, TITLE, TITLE_B)], "drill: B, CI fails", "failure")
    rc, out, secs = d.run()
    st = d.deployed()
    record(
        "B: CI failed -> skipped, A keeps running",
        rc == 0 and st.get("commit") == a and b in st.get("failed", []) and release() == a[:7],
        f"live {release()}; {last(out)}",
    )

    # C: CI passed, but the release cannot start
    c = d.commit([(MAIN_PY, LOGGER, LOGGER + BROKEN)], "drill: C, breaks the app", "success")
    rc, out, secs = d.run()
    st = d.deployed()
    failure = st.get("last_failure", {})
    record(
        "C: broken release -> rolled back to A within 3 minutes",
        rc == 1
        and st.get("commit") == a
        and failure.get("commit") == c
        and failure.get("rolled_back") is True
        and release() == a[:7]
        and secs < 180,
        f"{secs:.0f} s; failed at {failure.get('step')}; live {release()}",
    )
    rc, out, _ = d.run()
    record(
        "C: not retried on the next pass",
        rc == 0 and "failed before" in out and release() == a[:7],
        last(out),
    )

    # D: paused, then resumed
    dd = d.commit(
        [(LOGIN_HTML, TITLE_B, TITLE), (MAIN_PY, LOGGER + BROKEN, LOGGER)], "drill: D, fixed", "success"
    )
    d.run("pause")
    rc, out, _ = d.run()
    record(
        "D: paused -> nothing deployed",
        rc == 0 and d.deployed().get("commit") == a and release() == a[:7],
        last(out),
    )
    d.run("resume")
    rc, out, secs = d.run()
    st = d.deployed()
    record(
        "D: resumed -> deployed after the failed one",
        rc == 0 and st.get("commit") == dd and st.get("previous") == a and release() == dd[:7],
        f"{secs:.0f} s; live {release()}",
    )

    # E: nothing new
    rc, out, secs = d.run()
    record(
        "E: nothing new -> nothing done",
        rc == 0 and "up to date" in out and secs < 30,
        f"{secs:.1f} s; {last(out)}",
    )
    log = (d.state / "deploy.log").read_text() if (d.state / "deploy.log").exists() else ""
    record(
        "deploy.log records every step",
        all(s[:7] in log for s in (a, b, c, dd)),
        f"{len(log.splitlines())} lines",
    )


def restore() -> None:
    """The api back to this working copy's code, hosted mode, as before the drill."""
    sys.path.insert(0, str(ROOT / "_tools"))
    import hosting

    sha = sh(["git", "rev-parse", "--short", "HEAD"])[1] + "-dirty"
    compose = hosting.compose_cmd()
    rc1, _ = sh(["env", f"GIT_SHA={sha}", *compose, "build", "-q", "api"])
    rc2, _ = sh([*compose, "up", "-d", "--no-deps", "api"])
    sh(["docker", "image", "rm", "knowledge-assistant-api:previous"])
    end = time.time() + 120
    while time.time() < end and release() != sha:
        time.sleep(2)
    record(
        "api restored from the working copy (hosted mode)",
        rc1 == 0 and rc2 == 0 and release() == sha,
        f"live {release()}",
    )


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="ka-cd-"))
    try:
        drill(Drill(tmp))
    except Exception as e:  # noqa: BLE001 - report, then restore the api regardless
        record("drill ran to the end", False, f"{type(e).__name__}: {e}")
    finally:
        restore()
        shutil.rmtree(tmp, ignore_errors=True)

    failed = [n for n, ok, _ in rows if not ok]
    verdict = f"fail: {', '.join(failed)}" if failed else "provisional: awaiting human review"
    lines = [
        verdict,
        "",
        f"# 05_cd - check ({datetime.now(UTC):%Y-%m-%d %H:%M} UTC)",
        "",
        "Command: `.venv/bin/python _tools/check_cd.py`",
        "(a drill: a local bare `origin`, a fake CI status, the real containers).",
        "",
        "| Check | Result | Detail |",
        "|---|---|---|",
        *[f"| {n} | {'ok' if ok else 'fail'} | {d.replace('|', '/')} |" for n, ok, d in rows],
        "",
        "Still for a person (the tech lead):",
        "- after `secure-hosting` is merged to `main` on GitHub (stage 04's PR):",
        "  `./host.sh deploy --install`, then",
        '  `loginctl enable-linger "$USER"` so the timer also runs while you are logged out',
        "- merge a small PR (for example a wording change on the login page); within 10 minutes",
        "  `./host.sh deploy --status` shows it deployed and the phone shows the change",
        "",
        "When these are done and the tech lead signs off, the first line becomes `pass`.",
    ]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines) + "\n")
    print(f"\n{verdict}\nwrote {OUT.relative_to(ROOT)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
