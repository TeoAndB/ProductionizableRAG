"""Secrets and logins for hosted mode (deployment stages 01-03, D29). Called by ./host.sh and the checks.

Run from knowledge-assistant/ with .venv/bin/python:
  _tools/hosting.py ensure-secrets       SESSION_SECRET in .env, if missing (stage 01)
  _tools/hosting.py users [--reset NAME] [--to-file PATH]
      no option: all five accounts get new passwords; --reset: one account. Passwords are printed once
      (or written to PATH, mode 600) and never stored; .env keeps only scrypt hashes.
  _tools/hosting.py has-users            exit 0 when HOSTED_USERS is set
  _tools/hosting.py get NAME             print one value from .env (for host.sh)
"""

from __future__ import annotations

import json
import os
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rag.service.login import hash_password  # noqa: E402

ENV = ROOT / ".env"
ACCOUNTS = {  # tech lead's instruction of 2026-12-06: one login per group, plus admin with all four
    "employee": ["all-employees"],
    "trading": ["all-employees", "trading-desk"],
    "investment": ["all-employees", "investment-committee"],
    "compliance": ["all-employees", "compliance"],
    "admin": ["all-employees", "trading-desk", "investment-committee", "compliance"],
}
ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"  # no 0/o, 1/l/i: easy to type on a phone


def new_password(groups_of_4: int = 4) -> str:
    """e.g. 'k7mq-2xpt-9fha-w3ze': 16 random characters from 31 = about 79 bits."""
    return "-".join("".join(secrets.choice(ALPHABET) for _ in range(4)) for _ in range(groups_of_4))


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
    os.chmod(ENV, 0o600)


def users(reset: str | None, to_file: str | None) -> None:
    current = json.loads(get("HOSTED_USERS") or "{}")
    if reset and reset not in ACCOUNTS:
        sys.exit(f"unknown account {reset!r}; accounts: {', '.join(ACCOUNTS)}")
    names = [reset] if reset else list(ACCOUNTS)
    shown: list[tuple[str, str, list[str]]] = []
    for name in names:
        password = new_password(5 if name == "admin" else 4)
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
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(text)
        print(f"{len(shown)} account(s) written to {path} (only you can read it); hashes in .env.")
    else:
        print(text)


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
    elif cmd == "has-users":
        return 0 if get("HOSTED_USERS") else 1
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
