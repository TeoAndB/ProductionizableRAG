"""Deployment checks: the hosted assistant is locked down (D29). One script, split by stage.

Run from knowledge-assistant/ with the stack up:
  .venv/bin/python _tools/check_hosting.py --stage login       stage 01: login, sessions, groups, headers
  .venv/bin/python _tools/check_hosting.py --stage hardening   stage 02: container and database account
  .venv/bin/python _tools/check_hosting.py --stage access      stage 03: host.sh, firewall, Tailscale
  .venv/bin/python _tools/check_hosting.py                     all three (stage 03's check); `sudo -v` first
  .venv/bin/python _tools/check_hosting.py --smoke             the deployer's smoke test (stage 05), no file
Never prints a password or a secret.

--stage login
  1. ruff, the login and hosted-mode tests
  2. rebuild and restart the `api` container in hosted mode (compose.yml [+ gpu] + compose.hosted.yml)
  3. over HTTP on 127.0.0.1:8000:
     - without a session: pages redirect to /login, every API route 401, Swagger and OpenAPI 404
     - security headers (CSP, frame, nosniff, referrer, no-store)
     - a session for each of the 5 accounts (signed with SESSION_SECRET, as a login would): /me groups and
       /topics counts match governance section 11; the X-User-Groups header is ignored
     - /ask: `employee` gets a labelled general answer without the trading figure, `trading` gets the document
     - wrong password -> 401; 5 failures lock a probe username -> 429; tampered cookie -> 401;
       cross-site POST -> 403
--stage hardening
  1. secrets in .env (mode 600), the `rag_reader` account applied, the `api` restarted with the overlay
  2. the api container: non-root, read-only filesystem, no capabilities, no-new-privileges, 128 processes, no
     mounts, not privileged; writing /app fails; a file copied to /tmp cannot run
  3. the API's database account reads but cannot update, insert, delete, truncate, create, drop, COPY TO
     PROGRAM or escalate; the same harmless probes as the owner are allowed (so the probe is real)
  4. every published port bound to 127.0.0.1; every service has no-new-privileges
--stage access
  1. shellcheck on host.sh; the host.sh and hosting.py tests
  2. firewall (ufw, sudo without a prompt): active, deny incoming, the only allow rule 443/tcp on tailscale0
  3. Tailscale installed; once signed in: `serve` proxies 443 to the api only, Funnel (public internet) off;
     until then that row is `pending` for the tech lead
Writes the stage's output/check.md (all stages: stage 03's). The first line is `fail: <why>` when a script
check fails, otherwise `pass`, or `provisional: awaiting human review` when the stage also has a person check.
"""

from __future__ import annotations

import argparse
import json
import secrets
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "_tools"))

import hosting  # noqa: E402

from rag.service.graph import GENERAL_LABEL  # noqa: E402
from rag.service.login import COOKIE, SessionSigner, load_accounts  # noqa: E402

STAGES = {"login": "01_login", "hardening": "02_hardening", "access": "03_tailnet-access"}
BASE = "http://127.0.0.1:8000"
CONTAINER = "knowledge-assistant-api-1"
TOPICS = {"employee": 2, "trading": 4, "investment": 3, "compliance": 6, "admin": 6}  # governance section 11
VAR_Q = "What is the daily VaR limit for the Nordic power desk?"

rows: list[tuple[str, str, str]] = []  # (name, "ok" | "fail" | "pending", detail)


def record(name: str, ok: bool | None, detail: str = "") -> None:
    state = "pending" if ok is None else ("ok" if ok else "fail")
    rows.append((name, state, detail))
    print(f"[{state:>7}] {name}: {detail}")


def run(cmd: list[str], timeout: int = 900, stdin: str | None = None) -> tuple[bool, str]:
    try:
        p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=timeout, input=stdin)
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, f"{cmd[0]}: {e}"
    return p.returncode == 0, (p.stdout + p.stderr).strip()


def last(text: str) -> str:
    lines = text.splitlines()
    return lines[-1][:120] if lines else ""


def _short(result: tuple[bool, str]) -> tuple[bool, str]:
    return result[0], last(result[1]) or "clean"


def compose_cmd() -> list[str]:
    return hosting.compose_cmd()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:  # noqa: ANN401
        return None


OPENER = urllib.request.build_opener(NoRedirect)


def http(
    method: str, path: str, body: dict | None = None, headers: dict[str, str] | None = None
) -> tuple[int, dict[str, str], Any]:
    h = {"Content-Type": "application/json", **(headers or {})}
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data, h, method=method)
    try:
        with OPENER.open(req, timeout=240) as r:
            status, hdrs, raw = r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        status, hdrs, raw = e.code, dict(e.headers), e.read()
    except (urllib.error.URLError, ConnectionError, TimeoutError) as e:
        return 0, {}, str(e)
    try:
        parsed: Any = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        parsed = raw.decode(errors="replace")
    return status, hdrs, parsed


def wait_live(seconds: int = 180) -> bool:
    end = time.time() + seconds
    while time.time() < end:
        if http("GET", "/api/v1/health/live")[0] == 200:
            return True
        time.sleep(2)
    return False


# ---------------------------------------------------------------- stage 01: login


def check_login_code() -> None:
    record("ruff check", *_short(run([".venv/bin/ruff", "check", "src", "tests", "_tools"])))
    tests = ["tests/unit/test_login.py", "tests/api/test_hosted.py", "tests/api/test_ask.py"]
    record(
        "login and hosted-mode tests",
        *_short(run([".venv/bin/python", "-m", "pytest", "-q", "-p", "no:cacheprovider", *tests])),
    )


_restarted: list[bool] = []


def restart_hosted() -> None:
    """Rebuild and restart the api with the hosted overlay, once per run."""
    if _restarted:
        return
    _restarted.append(True)
    compose = compose_cmd()
    ok, out = run([*compose, "build", "-q", "api"])
    record("api image rebuilt", ok, last(out) or "built")
    ok, out = run([*compose, "up", "-d", "api"])
    record("api restarted in hosted mode and live", ok and wait_live(), last(out) or "live")


def check_unauthenticated() -> None:
    s, h, _ = http("GET", "/")
    record(
        "no session: / redirects to /login",
        s == 303 and h.get("location") == "/login",
        f"{s} {h.get('location')}",
    )
    codes = {
        p: http(m, p, b)[0]
        for m, p, b in [
            ("GET", "/api/v1/me", None),
            ("GET", "/api/v1/topics", None),
            ("GET", "/api/v1/health", None),
            ("POST", "/api/v1/ask", {"question": VAR_Q}),
        ]
    }
    record("no session: every API route 401", set(codes.values()) == {401}, json.dumps(codes))
    hidden = {p: http("GET", p)[0] for p in ("/docs", "/redoc", "/openapi.json")}
    record("Swagger and OpenAPI hidden (404)", set(hidden.values()) == {404}, json.dumps(hidden))
    s, h, _ = http("GET", "/login")
    want = {"x-frame-options": "DENY", "x-content-type-options": "nosniff", "referrer-policy": "no-referrer"}
    lower = {k.lower(): v for k, v in h.items()}
    ok = (
        s == 200
        and all(lower.get(k) == v for k, v in want.items())
        and "default-src 'self'" in lower.get("content-security-policy", "")
        and "no-store" in lower.get("cache-control", "")
    )
    record("security headers on the login page", ok, lower.get("content-security-policy", "missing")[:80])


def session_cookies() -> dict[str, str]:
    """A session cookie per account, signed exactly as POST /login signs it (no password needed or shown)."""
    accounts = load_accounts(hosting.get("HOSTED_USERS") or "{}")
    signer = SessionSigner(hosting.get("SESSION_SECRET") or "", 3600)
    return {name: f"{COOKIE}={signer.issue(acc)}" for name, acc in accounts.items()}


def check_accounts(cookies: dict[str, str]) -> None:
    record("5 accounts configured", sorted(cookies) == sorted(hosting.ACCOUNTS), ", ".join(sorted(cookies)))
    seen_groups, seen_topics = {}, {}
    for name, cookie in cookies.items():
        # The header asks for every group: it must change nothing in hosted mode.
        hdrs = {"Cookie": cookie, "X-User-Groups": "compliance,trading-desk,investment-committee"}
        me = http("GET", "/api/v1/me", headers=hdrs)[2]
        seen_groups[name] = sorted(me.get("groups", [])) if isinstance(me, dict) else []
        topics = http("GET", "/api/v1/topics", headers=hdrs)[2]
        seen_topics[name] = len(topics.get("documents", [])) if isinstance(topics, dict) else -1
    want_groups = {n: sorted(g) for n, g in hosting.ACCOUNTS.items()}
    record(
        "/me groups per account (header ignored)", seen_groups == want_groups, json.dumps(seen_groups)[:200]
    )
    record("/topics per account = section 11 (2/4/3/6/6)", seen_topics == TOPICS, json.dumps(seen_topics))


def check_ask(cookies: dict[str, str]) -> None:
    http(
        "POST",
        "/api/v1/ask",
        {"question": "Warm-up: what is the average cost method?"},
        {"Cookie": cookies["employee"]},
    )
    s, _, b = http("POST", "/api/v1/ask", {"question": VAR_Q}, {"Cookie": cookies["trading"]})
    b = b if isinstance(b, dict) else {}
    cited = any(c["source_path"].endswith("trading-desk-limits.md") for c in b.get("citations", []))
    record(
        "trading asks the VaR question -> documents, cited",
        s == 200 and b.get("answer_source") == "documents" and cited,
        f"{s}, {b.get('answer_source')}: {str(b.get('answer', ''))[:80]}",
    )
    s, _, b = http(
        "POST",
        "/api/v1/ask",
        {"question": VAR_Q},
        {"Cookie": cookies["employee"], "X-User-Groups": "trading-desk"},
    )
    b = b if isinstance(b, dict) else {}
    ok = (
        s == 200
        and b.get("answer_source") == "general_knowledge"
        and str(b.get("answer", "")).startswith(GENERAL_LABEL)
        and not b.get("citations")
        and "2.4 million" not in str(b.get("answer", ""))
    )
    record(
        "employee (+ forged header) -> labelled general answer, no figure",
        ok,
        f"{s}, {b.get('answer_source')}",
    )


def check_login_defences(cookies: dict[str, str]) -> None:
    s = http("POST", "/login", {"username": "employee", "password": "not-the-password"})[0]
    record("wrong password -> 401", s == 401, str(s))
    probe = f"probe-{secrets.token_hex(3)}"  # a name no account has, so no real login is locked
    codes = [http("POST", "/login", {"username": probe, "password": "x" * 8})[0] for _ in range(6)]
    record("5 failures lock the username (6th -> 429)", codes == [401] * 5 + [429], str(codes))
    name, value = cookies["admin"].split("=", 1)
    tampered = f"{name}={value[:-2]}{'AA' if not value.endswith('AA') else 'BB'}"
    s = http("GET", "/api/v1/me", headers={"Cookie": tampered})[0]
    record("tampered cookie -> 401", s == 401, str(s))
    s = http(
        "POST",
        "/api/v1/ask",
        {"question": VAR_Q},
        {"Cookie": cookies["admin"], "Origin": "https://evil.example"},
    )[0]
    record("cross-site POST with a valid cookie -> 403", s == 403, str(s))


def stage_login(person: bool) -> list[str]:
    check_login_code()
    restart_hosted()
    check_unauthenticated()
    cookies = session_cookies()
    check_accounts(cookies)
    if set(cookies) >= {"employee", "trading", "admin"}:
        check_login_defences(cookies)
        check_ask(cookies)
    return [
        "- open http://127.0.0.1:8000 in the laptop browser, sign in as `employee` (password in",
        "  `~/knowledge-assistant-logins.txt`), ask the VaR question (labelled general answer), sign out,",
        "  sign in as `trading`, ask again (answer from trading-desk-limits.md); review the page",
    ]


# ---------------------------------------------------------------- stage 02: hardening


def check_secrets() -> None:
    ok, out = run([".venv/bin/python", "_tools/hosting.py", "ensure-secrets"])
    mode = oct((ROOT / ".env").stat().st_mode & 0o777)
    have = all(hosting.get(k) for k in ("SESSION_SECRET", "RAG_READER_PASSWORD", "HOSTED_USERS"))
    record(".env: hosted secrets set, mode 600", ok and have and mode == "0o600", f"mode {mode}")
    ok, out = run([".venv/bin/python", "_tools/hosting.py", "apply-reader"])
    record("rag_reader account applied (idempotent)", ok, last(out))


def check_container() -> None:
    ok, raw = run(["docker", "inspect", CONTAINER])
    if not ok:
        record("api container hardened", False, last(raw))
        return
    c = json.loads(raw)[0]
    hc, cfg = c["HostConfig"], c["Config"]
    env = dict(e.split("=", 1) for e in cfg["Env"])
    facts = {
        "user": cfg.get("User") or "root",
        "read_only": hc.get("ReadonlyRootfs"),
        "cap_drop": hc.get("CapDrop"),
        "cap_add": hc.get("CapAdd"),
        "no_new_privs": "no-new-privileges:true" in (hc.get("SecurityOpt") or []),
        "pids": hc.get("PidsLimit"),
        "mounts": [m["Destination"] for m in c.get("Mounts", [])],
        "privileged": hc.get("Privileged"),
        "app_env": env.get("APP_ENV"),
        "db_user": env.get("POSTGRES_USER"),
    }
    ok = (
        facts["user"] not in ("", "root", "0")
        and facts["read_only"] is True
        and facts["cap_drop"] == ["ALL"]
        and not facts["cap_add"]
        and facts["no_new_privs"]
        and facts["pids"] == 128
        and facts["mounts"] == []
        and facts["privileged"] is False
        and facts["app_env"] == "hosted"
        and facts["db_user"] == "rag_reader"
    )
    record("api container: non-root, read-only, no caps, no mounts", ok, json.dumps(facts))
    w_app = run(["docker", "exec", CONTAINER, "sh", "-c", "touch /app/x 2>&1; echo rc=$?"])[1]
    w_tmp = run(
        [
            "docker",
            "exec",
            CONTAINER,
            "sh",
            "-c",
            "cp /bin/true /tmp/t && /tmp/t 2>&1; echo rc=$?; rm -f /tmp/t",
        ]
    )[1]
    ok = w_app.endswith("rc=1") and w_tmp.endswith("rc=126")
    record(
        "cannot write the app files or run files from /tmp", ok, f"app: {last(w_app)} | tmp: {last(w_tmp)}"
    )


# Every statement runs in its own transaction, which is rolled back. Reader probes include destructive
# statements: they must be refused; were one ever allowed, the rollback undoes it (DDL is transactional).
DB_PROBE = r"""
import json, sys, psycopg
from rag.common.settings import get_settings
s = get_settings()
probes = json.loads(sys.argv[1])
out = {"user": s.postgres_user}
with psycopg.connect(s.psycopg_dsn, autocommit=False) as c:
    out["read_chunks"] = c.execute("select count(*) from chunks").fetchone()[0]
    out["role"] = list(c.execute(
        "select rolsuper, rolcreaterole, rolcreatedb from pg_roles where rolname = current_user").fetchone())
    c.rollback()
    for name, sql in probes.items():
        try:
            for stmt in sql.split("; "):
                c.execute(stmt)
            out[name] = "ALLOWED"
        except psycopg.Error as e:
            out[name] = type(e).__name__
        c.rollback()
print(json.dumps(out))
"""
HARMLESS = {
    "update": "set transaction read write; update chunks set content = content where false",
    "delete": "set transaction read write; delete from chunks where false",
    "create": "set transaction read write; create table public.x_probe (i int)",
}
DESTRUCTIVE = {
    "update_default": "update chunks set content = content where false",
    "insert": "set transaction read write; insert into documents default values",
    "truncate": "set transaction read write; truncate chunks",
    "drop": "set transaction read write; drop table chunks",
    "copy_program": "copy (select 1) to program 'true'",
}


def _probe(cmd: list[str], probes: dict[str, str]) -> dict[str, Any]:
    ok, raw = run([*cmd, json.dumps(probes)], stdin=DB_PROBE)
    try:
        return dict(json.loads(raw.splitlines()[-1]))
    except (json.JSONDecodeError, IndexError):
        return {"error": last(raw)}


def check_database() -> None:
    reader = _probe(["docker", "exec", "-i", CONTAINER, "python", "-"], HARMLESS | DESTRUCTIVE)
    writes = {k: v for k, v in reader.items() if k in HARMLESS or k in DESTRUCTIVE}
    ok = (
        reader.get("user") == "rag_reader"
        and reader.get("read_chunks", 0) > 0
        and reader.get("role") == [False, False, False]
        and len(writes) == len(HARMLESS) + len(DESTRUCTIVE)
        and "ALLOWED" not in writes.values()
    )
    record("API database account reads, cannot write/create/escalate", ok, json.dumps(reader)[:240])
    # The same harmless probes as the owner (host, .env) must be allowed, or the probe proves nothing.
    owner = _probe([".venv/bin/python", "-"], HARMLESS)
    ok = all(owner.get(k) == "ALLOWED" for k in HARMLESS) and owner.get("user") != "rag_reader"
    record("the same probes as the owner are allowed (probe is real)", ok, json.dumps(owner)[:200])


def check_ports() -> None:
    raw = run(
        [
            "docker",
            "ps",
            "--filter",
            "label=com.docker.compose.project=knowledge-assistant",
            "--format",
            "{{.Names}} {{.Ports}}",
        ]
    )[1]
    bindings = [
        port.strip()
        for line in raw.splitlines()
        for port in (line.split(" ", 1) + [""])[1].split(",")
        if "->" in port
    ]
    ok = bool(bindings) and all(b.startswith("127.0.0.1:") for b in bindings)
    record("every published port on 127.0.0.1 only", ok, "; ".join(bindings))
    names = run(["docker", "ps", "-q", "--filter", "label=com.docker.compose.project=knowledge-assistant"])[1]
    opts = run(["docker", "inspect", "--format", "{{.Name}} {{.HostConfig.SecurityOpt}}", *names.split()])[1]
    missing = [line.split()[0] for line in opts.splitlines() if "no-new-privileges:true" not in line]
    record(
        "no-new-privileges on every running service", bool(names) and not missing, ", ".join(missing) or "all"
    )


def stage_hardening(person: bool) -> list[str]:
    check_secrets()
    _restarted.clear()  # the overlay may have changed: restart even if the login stage already did
    restart_hosted()
    check_container()
    check_database()
    check_ports()
    cookies = session_cookies()
    topics = http("GET", "/api/v1/topics", headers={"Cookie": cookies.get("admin", "")})[2]
    n = len(topics.get("documents", [])) if isinstance(topics, dict) else -1
    record("the api still answers as rag_reader (/topics for admin = 6)", n == 6, str(n))
    return []


# ---------------------------------------------------------------- stage 03: tailnet access


def check_access_code() -> None:
    record("shellcheck host.sh", *_short(run(["shellcheck", "host.sh"])))
    usage = run(["./host.sh"])[1]
    record(
        "host.sh prints its usage", all(c in usage for c in ("up", "down", "status", "users", "policy")), ""
    )
    tests = ["tests/unit/test_hosting_tool.py"]
    record(
        "hosting tool tests",
        *_short(run([".venv/bin/python", "-m", "pytest", "-q", "-p", "no:cacheprovider", *tests])),
    )


def check_firewall() -> None:
    name = "firewall: deny incoming, only 443/tcp on tailscale0"
    ok, fw = run(["sudo", "-n", "ufw", "status", "verbose"])
    if not ok:
        record(name, False, "could not read (run `sudo -v` first)")
        return
    lines = fw.splitlines()
    start = next((i + 1 for i, line in enumerate(lines) if line.startswith("--")), len(lines))
    rules = [line for line in lines[start:] if line.strip()]
    allow_in = [r for r in rules if "ALLOW IN" in r]
    ok = (
        "Status: active" in fw
        and "deny (incoming)" in fw
        and len(allow_in) >= 1
        and all(r.startswith("443/tcp") and " on tailscale0 " in r for r in allow_in)
    )
    record(name, ok, " | ".join(" ".join(r.split()) for r in rules))


def check_tailscale() -> None:
    ok, ver = run(["tailscale", "version"])
    record("Tailscale installed", ok, ver.splitlines()[0] if ver else "")
    if not ok:
        return
    ok, raw = run(["tailscale", "status", "--json"])
    state = json.loads(raw).get("BackendState") if ok and raw.startswith("{") else "unknown"
    if state != "Running":
        record(
            "Tailscale signed in, link open", None, f"{state}: the tech lead runs ./host.sh up and signs in"
        )
        return
    ok, raw = run(["tailscale", "serve", "status", "--json"])
    cfg = json.loads(raw) if ok and raw.startswith("{") else {}
    proxies = [
        h.get("Proxy") for web in cfg.get("Web", {}).values() for h in web.get("Handlers", {}).values()
    ]
    funnel = any(cfg.get("AllowFunnel", {}).values())
    ok = proxies == [BASE] and set(cfg.get("TCP", {})) == {"443"} and not funnel
    record(
        "tailscale serve: 443 -> api only, Funnel off", ok, json.dumps({"proxies": proxies, "funnel": funnel})
    )


def stage_access(person: bool) -> list[str]:
    check_access_code()
    check_firewall()
    check_tailscale()
    return [
        "- `./host.sh up`: sign the laptop in to Tailscale (same account as the phone); if it asks, turn on",
        "  MagicDNS and HTTPS certificates in the admin console and run it again",
        "- on the phone, with the Tailscale app signed in: open the link, sign in as `employee`, ask the VaR",
        "  question (labelled general answer), sign out, sign in as `trading`, ask again (answer from",
        "  trading-desk-limits.md)",
        "- paste the access rule from `./host.sh policy` at https://login.tailscale.com/admin/acls; turn on",
        "  two-factor sign-in for the Tailscale account",
        "- save the passwords from `~/knowledge-assistant-logins.txt` in a password manager, then delete it",
        "- then re-run `sudo -v && .venv/bin/python _tools/check_hosting.py`: the Tailscale row must say ok",
    ]


# ---------------------------------------------------------------- the deployer's smoke test (stage 05)


def smoke() -> int:
    """After a deploy: the running api as it is (no rebuild, tests or sudo; one /ask). Exit 1 on failure."""
    check_unauthenticated()
    cookies = session_cookies()
    check_accounts(cookies)
    if set(cookies) >= {"employee", "trading", "admin"}:
        check_login_defences(cookies)
        s, _, b = http("POST", "/api/v1/ask", {"question": VAR_Q}, {"Cookie": cookies["trading"]})
        b = b if isinstance(b, dict) else {}
        record(
            "one /ask (trading, VaR) answers from the documents",
            s == 200 and b.get("answer_source") == "documents",
            f"{s}, {b.get('answer_source')}",
        )
    check_container()
    check_database()
    failed = [n for n, state, _ in rows if state == "fail"]
    print(
        f"smoke: {len(rows) - len(failed)}/{len(rows)} ok"
        + (f"; failed: {', '.join(failed)}" if failed else "")
    )
    return 1 if failed else 0


# ---------------------------------------------------------------- main

RUNNERS: dict[str, Callable[[bool], list[str]]] = {
    "login": stage_login,
    "hardening": stage_hardening,
    "access": stage_access,
}
PERSON = {"login", "access"}  # stages with a person check: their verdict is provisional until signed


def write_check(stage: str, ran: list[str], person_steps: list[str]) -> str:
    failed = [n for n, state, _ in rows if state == "fail"]
    pending = [n for n, state, _ in rows if state == "pending"]
    has_person = bool(PERSON & set(ran)) or bool(pending)
    if failed:
        verdict = f"fail: {', '.join(failed)}"
    else:
        verdict = "provisional: awaiting human review" if has_person else "pass"
    args = "" if ran == list(RUNNERS) else f" --stage {stage}"
    out = [
        verdict,
        "",
        f"# {STAGES[stage]} - check ({datetime.now(UTC):%Y-%m-%d %H:%M} UTC)",
        "",
        f"Command: `.venv/bin/python _tools/check_hosting.py{args}` (stages: {', '.join(ran)}).",
        "",
        "| Check | Result | Detail |",
        "|---|---|---|",
        *[f"| {n} | {state} | {d.replace('|', '/')} |" for n, state, d in rows],
    ]
    if has_person:
        out += ["", "Still for a person (the tech lead):", *[f"- {n}" for n in pending], *person_steps]
        out += ["", "When these are done and the tech lead signs off, the first line becomes `pass`."]
    path = ROOT / f"pipelines/deployment/stages/{STAGES[stage]}/output/check.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(out) + "\n")
    print(f"\n{verdict}\nwrote {path.relative_to(ROOT)}")
    return verdict


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--stage", choices=list(RUNNERS), help="run one stage's checks (default: all)")
    parser.add_argument("--smoke", action="store_true", help="the deployer's smoke test (stage 05); no file")
    args = parser.parse_args()
    if args.smoke:
        return smoke()
    ran = [args.stage] if args.stage else list(RUNNERS)
    person_steps: list[str] = []
    for stage in ran:
        person_steps += RUNNERS[stage](stage in PERSON)
    verdict = write_check(ran[-1], ran, person_steps)
    return 1 if verdict.startswith("fail") else 0


if __name__ == "__main__":
    sys.exit(main())
