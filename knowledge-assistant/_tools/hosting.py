"""Secrets and logins for hosted mode (deployment stages 01-03, D29). Called by ./host.sh and the checks.

Run from knowledge-assistant/ with .venv/bin/python:
  _tools/hosting.py ensure-secrets       SESSION_SECRET (stage 01) and RAG_READER_PASSWORD (stage 02) in .env
  _tools/hosting.py apply-reader         create or update the read-only database account (stage 02)
  _tools/hosting.py users [--reset NAME] [--to-file PATH]
      no option: all five accounts get new passwords; --reset: one account. Passwords are printed once
      (or written to PATH, mode 600) and never stored; .env keeps only scrypt hashes.
  _tools/hosting.py has-users            exit 0 when HOSTED_USERS is set
  _tools/hosting.py get NAME             print one value from .env (for host.sh)
  _tools/hosting.py policy TAILSCALE_IP  the Tailscale access rule to paste in the admin console (stage 03)
"""

from __future__ import annotations

import json
import os
import secrets
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rag.service.login import hash_password  # noqa: E402

ENV = ROOT / ".env"
READER_SQL = ROOT / "infra/db/hosted_reader.sql"
ACCOUNTS = {  # tech lead's instruction of 2026-12-06: one login per group, plus admin with all four
    "employee": ["all-employees"],
    "trading": ["all-employees", "trading-desk"],
    "investment": ["all-employees", "investment-committee"],
    "compliance": ["all-employees", "compliance"],
    "admin": ["all-employees", "trading-desk", "investment-committee", "compliance"],
}
# Tech lead's instruction (2026-12-08): 4 lowercase letters per login, quick to type on a phone. No i/l/o
# (they look like 1/0). 23^4 = 279,841 passwords (~18 bits): OK only because the login page is reachable
# from the tech lead's tailnet alone (D29) and 5 wrong tries lock an account for 15 min (~20 guesses an hour).
ALPHABET = "abcdefghjkmnpqrstuvwxyz"
PASSWORD_LENGTH = 4


def new_password(length: int = PASSWORD_LENGTH) -> str:
    """e.g. 'kmqx': `length` random letters from ALPHABET."""
    return "".join(secrets.choice(ALPHABET) for _ in range(length))


def read_env() -> list[str]:
    if not ENV.exists():
        sys.exit("No .env: copy .env.example to .env and fill it in first.")
    return ENV.read_text().splitlines()


def get(name: str) -> str | None:
    for line in read_env():
        if line.startswith(f"{name}="):
            value = line.split("=", 1)[1].strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
                value = value[1:-1]
            return value
    return None


def put(name: str, value: str) -> None:
    """Set NAME in .env (single-quoted, so compose and dotenv read it literally), keep every other line."""
    if "'" in value or "\n" in value:
        raise ValueError(f"{name}: value must not contain quotes or newlines")
    lines = [line for line in read_env() if not line.startswith(f"{name}=")]
    lines.append(f"{name}='{value}'")
    ENV.write_text("\n".join(lines) + "\n")
    os.chmod(ENV, 0o600)


def ensure_secrets() -> None:
    if not get("SESSION_SECRET"):
        put("SESSION_SECRET", secrets.token_urlsafe(48))
        print("created SESSION_SECRET in .env")
    if not get("RAG_READER_PASSWORD"):
        put("RAG_READER_PASSWORD", secrets.token_hex(24))
        print("created RAG_READER_PASSWORD in .env")
    os.chmod(ENV, 0o600)


def compose_cmd(env_file: Path = ENV) -> list[str]:
    """`docker compose` with the dev file, the GPU file when NVIDIA is there, and the hosted overlay."""
    cmd = ["docker", "compose", "-f", str(ROOT / "infra/compose.yml")]
    runtimes = subprocess.run(
        ["docker", "info", "--format", "{{json .Runtimes}}"], capture_output=True, text=True, check=False
    ).stdout
    if "nvidia" in runtimes:
        cmd += ["-f", str(ROOT / "infra/compose.gpu.yml")]
    return [*cmd, "-f", str(ROOT / "infra/compose.hosted.yml"), "--env-file", str(env_file)]


def apply_reader() -> int:
    """Run hosted_reader.sql as the owner inside the postgres container; the password goes in on stdin."""
    password = get("RAG_READER_PASSWORD")
    if not password:
        sys.exit("RAG_READER_PASSWORD is not set: run `_tools/hosting.py ensure-secrets` first")
    owner, db = get("POSTGRES_USER") or "postgres", get("POSTGRES_DB") or "rag"
    script = f"\\set reader_password '{password}'\n" + READER_SQL.read_text()
    psql = ["psql", "-q", "-v", "ON_ERROR_STOP=1", "-U", owner, "-d", db, "-f", "-"]
    cmd = [*compose_cmd(), "exec", "-T", "postgres", *psql]
    p = subprocess.run(cmd, input=script, capture_output=True, text=True, check=False)
    if p.returncode != 0:
        print(p.stderr.strip(), file=sys.stderr)
        return 1
    print("rag_reader: SELECT on documents and chunks only")
    return 0


def users(reset: str | None, to_file: str | None) -> None:
    current = json.loads(get("HOSTED_USERS") or "{}")
    if reset and reset not in ACCOUNTS:
        sys.exit(f"unknown account {reset!r}; accounts: {', '.join(ACCOUNTS)}")
    names = [reset] if reset else list(ACCOUNTS)
    shown: list[tuple[str, str, list[str]]] = []
    for name in names:
        password = new_password()
        current[name] = {"groups": ACCOUNTS[name], "hash": hash_password(password)}
        shown.append((name, password, ACCOUNTS[name]))
    put("HOSTED_USERS", json.dumps(current, separators=(",", ":")))
    lines = [
        "Knowledge Assistant logins (shown once; save them in a password manager, then delete this):",
        "",
    ]
    lines += [f"  {n:<11} {p:<26} sees: {', '.join(g)}" for n, p, g in shown]
    lines += [
        "",
        "Changing a password ends that account's open sessions. New password: ./host.sh users --reset NAME",
    ]
    text = "\n".join(lines) + "\n"
    if to_file:
        path = Path(to_file).expanduser()
        # --reset appends, so the other accounts' passwords in the file are kept
        flags = os.O_WRONLY | os.O_CREAT | (os.O_APPEND if reset else os.O_TRUNC)
        fd = os.open(path, flags, 0o600)
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(text if not reset else "\n" + text)
        print(f"{len(shown)} account(s) written to {path} (only you can read it); hashes in .env.")
    else:
        print(text)


def policy(ip: str) -> None:
    """Tailnet members may reach this laptop on 443 only. It replaces the default "everything may reach
    everything", so SSH and every other port of the laptop are closed to the tailnet too."""
    rule = {
        "acls": [{"action": "accept", "src": ["autogroup:member"], "dst": [f"{ip}:443"]}],
        "ssh": [],
    }
    print(json.dumps(rule, indent=2))


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    cmd, args = argv[0], argv[1:]
    if cmd == "ensure-secrets":
        ensure_secrets()
    elif cmd == "users":
        try:
            reset = args[args.index("--reset") + 1] if "--reset" in args else None
            to_file = args[args.index("--to-file") + 1] if "--to-file" in args else None
        except IndexError:
            print(__doc__)
            return 2
        users(reset, to_file)
    elif cmd == "apply-reader":
        return apply_reader()
    elif cmd == "has-users":
        return 0 if get("HOSTED_USERS") else 1
    elif cmd == "policy" and args:
        policy(args[0])
    elif cmd == "get" and args:
        value = get(args[0])
        if value is None:
            return 1
        print(value)
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
