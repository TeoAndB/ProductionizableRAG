"""The laptop deployer (deployment stage 05_cd, D30): the laptop pulls, GitHub never reaches in.

Called by ./host.sh deploy. Run from knowledge-assistant/ with .venv/bin/python:
  _tools/deploy.py run        one pass: fetch main; if it moved and CI passed for that commit, deploy it
  _tools/deploy.py init       create the deploy clone (~/knowledge-assistant-deploy) from this copy's origin
  _tools/deploy.py install    init + systemd user units: a pass every 5 minutes (ka-deploy.timer)
  _tools/deploy.py uninstall  remove the units (the clone and the state are kept)
  _tools/deploy.py pause      passes do nothing until `resume` (for dev work on the same containers)
  _tools/deploy.py resume
  _tools/deploy.py status     what is deployed, from the state file
Options for run: --clone DIR, --state DIR, --fake-ci FILE (drill only), --health-timeout S.

One pass:
  1. lock (one pass at a time); paused -> nothing
  2. `git fetch origin main` in the deploy clone (the working copy you edit is never touched)
  3. origin/main = the deployed commit -> nothing; a commit that failed before -> skipped
  4. ask GitHub's public API whether workflow ci.yml passed for that exact commit (event push);
     still running -> wait for the next pass; failed -> skipped
  5. tag the running image `knowledge-assistant-api:previous`; check out the commit; build the api (GIT_SHA);
     apply the read-only database account; restart the api only (postgres, litellm and ollama are not touched:
     a change under infra/ is reported, and `./host.sh up` applies it)
  6. wait until /api/v1/health/live reports the new commit, then the smoke test (`check_hosting.py --smoke`)
  7. anything fails -> restart the `previous` image, check the old commit out again, remember the failure
  8. write deployed.json (commit, previous, time, result, message) and append to deploy.log
The `tailscale serve` link keeps pointing at 127.0.0.1:8000 throughout.
"""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]  # this copy's knowledge-assistant/
HOME = Path.home()
DEFAULT_CLONE = HOME / "knowledge-assistant-deploy"
DEFAULT_STATE = HOME / ".local/state/knowledge-assistant"
UNIT_DIR = HOME / ".config/systemd/user"
IMAGE = "knowledge-assistant-api:local"
PREVIOUS = "knowledge-assistant-api:previous"
LIVE = "http://127.0.0.1:8000/api/v1/health/live"
WORKFLOW = "ci.yml"
# Changes here need `./host.sh up` (they touch postgres, litellm or ollama), not just an api restart.
INFRA_NEEDS_UP = re.compile(
    r"^knowledge-assistant/(infra/(?!compose\.hosted\.yml$|db/hosted_reader\.sql$)|\.env\.example$)"
)


class Deployer:
    def __init__(
        self, clone: Path, state: Path, fake_ci: Path | None = None, health_timeout: int = 120
    ) -> None:
        self.clone = clone
        self.ws = clone / "knowledge-assistant"
        self.state_dir = state
        self.state_file = state / "deployed.json"
        self.fake_ci = fake_ci
        self.health_timeout = health_timeout

    # ------------------------------------------------------------ helpers

    def log(self, message: str) -> None:
        line = f"{datetime.now(UTC):%Y-%m-%dT%H:%M:%SZ} {message}"
        print(line, flush=True)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        with (self.state_dir / "deploy.log").open("a") as f:
            f.write(line + "\n")

    def sh(
        self, cmd: list[str], cwd: Path | None = None, env: dict[str, str] | None = None, timeout: int = 900
    ) -> tuple[bool, str]:
        try:
            p = subprocess.run(
                cmd,
                cwd=cwd or self.ws,
                capture_output=True,
                text=True,
                timeout=timeout,
                env={**os.environ, **(env or {})},
            )
        except (OSError, subprocess.TimeoutExpired) as e:
            return False, f"{cmd[0]}: {e}"
        return p.returncode == 0, (p.stdout + p.stderr).strip()

    def git(self, *args: str) -> tuple[bool, str]:
        return self.sh(["git", "-C", str(self.clone), *args])

    def compose(self) -> list[str]:
        cmd = ["docker", "compose", "-f", "infra/compose.yml"]
        if "nvidia" in self.sh(["docker", "info", "--format", "{{json .Runtimes}}"])[1]:
            cmd += ["-f", "infra/compose.gpu.yml"]
        return [*cmd, "-f", "infra/compose.hosted.yml", "--env-file", ".env"]

    def load(self) -> dict[str, Any]:
        try:
            return dict(json.loads(self.state_file.read_text()))
        except (OSError, json.JSONDecodeError):
            return {}

    def save(self, state: dict[str, Any]) -> None:
        self.state_dir.mkdir(parents=True, exist_ok=True)
        tmp = self.state_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(state, indent=2) + "\n")
        tmp.replace(self.state_file)

    @property
    def paused(self) -> bool:
        return (self.state_dir / "paused").exists()

    # ------------------------------------------------------------ CI status

    def ci_status(self, sha: str) -> str:
        """'success', 'failure' or 'pending' for workflow ci.yml on a push of this exact commit."""
        if self.fake_ci is not None:  # the drill (check_cd.py): {sha: conclusion}
            fake = json.loads(self.fake_ci.read_text()) if self.fake_ci.exists() else {}
            return str(fake.get(sha, "pending"))
        url = self.git("remote", "get-url", "origin")[1]
        m = re.search(r"github\.com[:/]([\w.-]+)/([\w.-]+?)(?:\.git)?$", url)
        if not m:
            self.log(f"origin is not a GitHub repository ({url}); cannot ask for CI status")
            return "pending"
        api = (
            f"https://api.github.com/repos/{m[1]}/{m[2]}/actions/workflows/{WORKFLOW}/runs"
            f"?head_sha={sha}&event=push&per_page=20"
        )
        # Public repository: no token. A generic client name, nothing about the user.
        req = urllib.request.Request(
            api, headers={"Accept": "application/vnd.github+json", "User-Agent": "ka-deployer"}
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                runs = json.load(r).get("workflow_runs", [])
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            self.log(f"GitHub API unreachable ({e}); will ask again next pass")
            return "pending"
        if any(r.get("conclusion") == "success" for r in runs):
            return "success"
        if runs and all(r.get("status") == "completed" for r in runs):
            return "failure"
        return "pending"

    # ------------------------------------------------------------ health and smoke

    def live_release(self) -> str | None:
        try:
            with urllib.request.urlopen(LIVE, timeout=3) as r:
                return str(json.load(r).get("release"))
        except (urllib.error.URLError, TimeoutError, ConnectionError, json.JSONDecodeError, OSError):
            return None

    def wait_release(self, short: str, timeout: int) -> bool:
        end = time.time() + timeout
        while time.time() < end:
            if self.live_release() == short:
                return True
            time.sleep(3)
        return False

    def smoke(self) -> tuple[bool, str]:
        return self.sh([str(self.ws / ".venv/bin/python"), "_tools/check_hosting.py", "--smoke"], timeout=600)

    # ------------------------------------------------------------ one pass

    def run(self) -> int:
        self.state_dir.mkdir(parents=True, exist_ok=True)
        with (self.state_dir / "lock").open("w") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                print("another deploy pass is running")
                return 0
            return self._run()

    def _run(self) -> int:
        if self.paused:
            print("paused (./host.sh deploy --resume)")
            return 0
        if not (self.clone / ".git").exists():
            self.log(f"no deploy clone at {self.clone}: run ./host.sh deploy --install")
            return 1
        ok, out = self.git("fetch", "--quiet", "origin", "main")
        if not ok:
            self.log(f"fetch failed (offline?): {out[-200:]}")
            return 0
        target = self.git("rev-parse", "origin/main")[1]
        state = self.load()
        current = state.get("commit")
        if target == current:
            print(f"up to date: {target[:7]}")
            return 0
        if target in state.get("failed", []):
            print(f"{target[:7]} failed before; waiting for a new commit on main")
            return 0
        ci = self.ci_status(target)
        if ci == "pending":
            if state.get("waiting") != target:
                state["waiting"] = target
                self.save(state)
                self.log(f"{target[:7]}: CI not finished yet; waiting")
            return 0
        if ci != "success":
            state.setdefault("failed", []).append(target)
            state.pop("waiting", None)
            state["last_skipped"] = {"commit": target, "reason": f"CI {ci}", "time": _now()}
            self.save(state)
            self.log(f"{target[:7]}: skipped, CI {ci}")
            return 0
        return self.deploy(target, current, state)

    def deploy(self, target: str, current: str | None, state: dict[str, Any]) -> int:
        short = target[:7]
        self.log(f"{short}: CI passed; deploying (running: {(current or 'none')[:7]})")
        start = time.time()
        if current:
            changed = self.git("diff", "--name-only", current, target)[1].splitlines()
            infra = [f for f in changed if INFRA_NEEDS_UP.match(f)]
            if infra:
                self.log(f"{short}: infra changed ({', '.join(infra)}): run ./host.sh up to apply it")
        had_previous = self.sh(["docker", "image", "tag", IMAGE, PREVIOUS])[0]
        step, ok, out = "checkout", *self.git("checkout", "--quiet", "--detach", target)
        if ok:
            step, (ok, out) = (
                "build",
                self.sh([*self.compose(), "build", "-q", "api"], env={"GIT_SHA": short}),
            )
        if ok:
            py = str(self.ws / ".venv/bin/python")
            step, (ok, out) = "reader account", self.sh([py, "_tools/hosting.py", "apply-reader"])
        if ok:
            step, (ok, out) = (
                "restart",
                self.sh([*self.compose(), "up", "-d", "--no-deps", "--no-build", "api"]),
            )
        if ok:
            step, ok, out = (
                "health",
                self.wait_release(short, self.health_timeout),
                "health/live did not report " + short,
            )
        if ok:
            step, (ok, out) = "smoke test", self.smoke()
        if ok:
            state.update(
                commit=target,
                previous=current,
                result="ok",
                time=_now(),
                seconds=round(time.time() - start),
                message=f"deployed {short}",
            )
            state.pop("waiting", None)
            self.save(state)
            self.log(f"{short}: deployed and healthy in {round(time.time() - start)} s")
            return 0
        detail = out.strip().splitlines()[-1][:200] if out.strip() else ""
        self.log(f"{short}: {step} failed: {detail}; rolling back")
        rolled = self.rollback(current, had_previous)
        state.setdefault("failed", []).append(target)
        state.pop("waiting", None)
        state.update(
            last_failure={
                "commit": target,
                "step": step,
                "detail": detail,
                "time": _now(),
                "rolled_back": rolled,
            },
            result="rolled back" if rolled else "down",
            time=_now(),
            seconds=round(time.time() - start),
        )
        self.save(state)
        self.log(
            f"{short}: rollback {'ok, running ' + (current or 'previous image')[:7] if rolled else 'FAILED'}"
            f" after {round(time.time() - start)} s"
        )
        return 1

    def rollback(self, current: str | None, had_previous: bool) -> bool:
        if current:
            self.git("checkout", "--quiet", "--detach", current)
        if had_previous:
            self.sh(["docker", "image", "tag", PREVIOUS, IMAGE])
        ok, _ = self.sh([*self.compose(), "up", "-d", "--no-deps", "--no-build", "--force-recreate", "api"])
        if not ok:
            return False
        if current:
            return self.wait_release(current[:7], self.health_timeout)
        end = time.time() + self.health_timeout  # first deploy: any answer from the old image will do
        while time.time() < end:
            if self.live_release() is not None:
                return True
            time.sleep(3)
        return False


# ---------------------------------------------------------------- setup commands


def _now() -> str:
    return f"{datetime.now(UTC):%Y-%m-%dT%H:%M:%SZ}"


def init(clone: Path) -> int:
    if (clone / ".git").exists():
        print(f"deploy clone exists: {clone}")
    else:
        url = subprocess.run(
            ["git", "-C", str(ROOT), "remote", "get-url", "origin"], capture_output=True, text=True
        ).stdout.strip()
        if not url:
            sys.exit("this copy has no `origin` remote")
        subprocess.run(["git", "clone", "--quiet", url, str(clone)], check=True)
        print(f"cloned {url} -> {clone}")
    ws = clone / "knowledge-assistant"
    for name in (".env", ".venv"):  # one .env and one venv for both copies (both gitignored)
        link = ws / name
        if not link.exists() and not link.is_symlink():
            link.symlink_to(ROOT / name)
            print(f"linked {link} -> {ROOT / name}")
    return 0


SERVICE = """[Unit]
Description=Knowledge Assistant deployer: deploy main when its CI passed (deployment stage 05, D30)
After=network-online.target

[Service]
Type=oneshot
WorkingDirectory={ws}
ExecStart={ws}/host.sh deploy --run
TimeoutStartSec=900
Nice=10
"""
TIMER = """[Unit]
Description=Knowledge Assistant deployer, every 5 minutes

[Timer]
OnBootSec=2min
OnCalendar=*:0/5
RandomizedDelaySec=20
Persistent=true

[Install]
WantedBy=timers.target
"""


def install(clone: Path) -> int:
    init(clone)
    ws = clone / "knowledge-assistant"
    UNIT_DIR.mkdir(parents=True, exist_ok=True)
    (UNIT_DIR / "ka-deploy.service").write_text(SERVICE.format(ws=ws))
    (UNIT_DIR / "ka-deploy.timer").write_text(TIMER)
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=True)
    subprocess.run(["systemctl", "--user", "enable", "--now", "ka-deploy.timer"], check=True)
    print("ka-deploy.timer enabled: a pass every 5 minutes. Logs: journalctl --user -u ka-deploy")
    print('To keep it running while you are logged out: loginctl enable-linger "$USER"')
    return 0


def uninstall() -> int:
    subprocess.run(["systemctl", "--user", "disable", "--now", "ka-deploy.timer"], check=False)
    for unit in ("ka-deploy.service", "ka-deploy.timer"):
        (UNIT_DIR / unit).unlink(missing_ok=True)
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=False)
    print("ka-deploy units removed (the clone and the state are kept)")
    return 0


def status(d: Deployer) -> int:
    state = d.load()
    print(f"deployer: {'paused' if d.paused else 'active'}; clone {d.clone}")
    if not state:
        print("nothing deployed yet")
        return 0
    print(f"deployed: {str(state.get('commit', 'none'))[:7]} ({state.get('result')}, {state.get('time')})")
    if state.get("waiting"):
        print(f"waiting for CI: {state['waiting'][:7]}")
    if state.get("last_failure"):
        f = state["last_failure"]
        print(
            f"last failure: {f['commit'][:7]} at {f['step']} ({f['time']}), rolled back: {f['rolled_back']}"
        )
    print(f"running now: {d.live_release() or 'not answering'}")
    return 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "command", choices=["run", "init", "install", "uninstall", "pause", "resume", "status"]
    )
    parser.add_argument("--clone", type=Path, default=DEFAULT_CLONE)
    parser.add_argument("--state", type=Path, default=DEFAULT_STATE)
    parser.add_argument("--fake-ci", type=Path, help="drill only: JSON {sha: success|failure}")
    parser.add_argument("--health-timeout", type=int, default=120)
    args = parser.parse_args(argv)
    d = Deployer(args.clone, args.state, args.fake_ci, args.health_timeout)
    if args.command == "run":
        return d.run()
    if args.command == "init":
        return init(args.clone)
    if args.command == "install":
        return install(args.clone)
    if args.command == "uninstall":
        return uninstall()
    if args.command == "pause":
        d.state_dir.mkdir(parents=True, exist_ok=True)
        (d.state_dir / "paused").touch()
        print("deployer paused: passes do nothing until ./host.sh deploy --resume")
        return 0
    if args.command == "resume":
        (d.state_dir / "paused").unlink(missing_ok=True)
        print("deployer resumed")
        return 0
    return status(d)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
