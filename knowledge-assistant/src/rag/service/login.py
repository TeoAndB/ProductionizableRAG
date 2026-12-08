"""Logins for hosted mode (deployment stage 01, D29): accounts, password hashes, signed sessions, lockout.

- Accounts come from `HOSTED_USERS` in `.env`: `{"username": {"groups": [...], "hash": "scrypt:..."}}`,
  written by `host.sh users`. Only hashes are stored; the plain passwords are shown once and never saved.
- Passwords: scrypt (standard library), a random salt per password, constant-time comparison.
- Sessions: a cookie holding `username|expiry|fingerprint`, signed with HMAC-SHA256 (`SESSION_SECRET`). The
  fingerprint comes from the current password hash, so changing a password ends that account's open sessions.
  Groups are looked up on every request, never trusted from the cookie.
- Lockout: after `max_failures` wrong passwords for a username, that username is locked for `lockout_s`.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import threading
import time
from dataclasses import dataclass, field

SCRYPT_N, SCRYPT_R, SCRYPT_P = 2**14, 8, 1
COOKIE = "ka_session"


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P, dklen=32)
    return f"scrypt:{SCRYPT_N}:{SCRYPT_R}:{SCRYPT_P}:{_b64(salt)}:{_b64(digest)}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, n, r, p, salt, digest = stored.split(":")
        if algo != "scrypt":
            return False
        got = hashlib.scrypt(password.encode(), salt=_unb64(salt), n=int(n), r=int(r), p=int(p), dklen=32)
        return hmac.compare_digest(got, _unb64(digest))
    except (ValueError, TypeError):
        return False


# Checked against when the username does not exist, so a wrong username takes as long as a wrong password.
_DUMMY_HASH = hash_password(secrets.token_urlsafe(16))


@dataclass(frozen=True)
class Account:
    username: str
    groups: list[str]
    password_hash: str

    @property
    def fingerprint(self) -> str:
        return hashlib.sha256(self.password_hash.encode()).hexdigest()[:16]


def load_accounts(raw_json: str) -> dict[str, Account]:
    data = json.loads(raw_json or "{}")
    accounts = {}
    for name, entry in data.items():
        valid_hash = str(entry.get("hash", "")).startswith("scrypt:")
        if not name or not isinstance(entry.get("groups"), list) or not valid_hash:
            raise ValueError(f"HOSTED_USERS: account {name!r} needs groups and a scrypt hash")
        accounts[name] = Account(name, [str(g) for g in entry["groups"]], entry["hash"])
    return accounts


class SessionSigner:
    def __init__(self, secret: str, max_age_s: int) -> None:
        if len(secret) < 32:
            raise ValueError("SESSION_SECRET must be at least 32 characters")
        self._key = secret.encode()
        self.max_age_s = max_age_s

    def _mac(self, payload: str) -> str:
        return _b64(hmac.new(self._key, payload.encode(), hashlib.sha256).digest())

    def issue(self, account: Account, now: float | None = None) -> str:
        expires = int((now or time.time()) + self.max_age_s)
        payload = _b64(f"{account.username}|{expires}|{account.fingerprint}".encode())
        return f"{payload}.{self._mac(payload)}"

    def verify(self, token: str, accounts: dict[str, Account], now: float | None = None) -> Account | None:
        try:
            payload, mac = token.split(".", 1)
            if not hmac.compare_digest(mac, self._mac(payload)):
                return None
            username, expires_text, fingerprint = _unb64(payload).decode().split("|")
            expires = int(expires_text)
        except (ValueError, UnicodeDecodeError):
            return None
        account = accounts.get(username)
        if account is None or expires < (now or time.time()):
            return None
        if not hmac.compare_digest(fingerprint, account.fingerprint):  # password changed since login
            return None
        return account


@dataclass
class LoginGuard:
    """Counts wrong passwords per username (also for usernames that don't exist) and locks after too many."""

    max_failures: int
    lockout_s: float
    max_tracked: int = 1000
    _failures: dict[str, tuple[int, float]] = field(default_factory=dict)  # username -> (count, locked_until)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def locked(self, username: str, now: float | None = None) -> bool:
        with self._lock:
            _, until = self._failures.get(username, (0, 0.0))
            return until > (now or time.time())

    def failed(self, username: str, now: float | None = None) -> None:
        now = now or time.time()
        with self._lock:
            if len(self._failures) >= self.max_tracked and username not in self._failures:
                self._failures.pop(next(iter(self._failures)))  # oldest first; bounded memory
            count, until = self._failures.get(username, (0, 0.0))
            if until and until <= now:
                count = 0  # the lock ran out: start counting again
            count += 1
            self._failures[username] = (count, now + self.lockout_s if count >= self.max_failures else 0.0)

    def succeeded(self, username: str) -> None:
        with self._lock:
            self._failures.pop(username, None)


def authenticate(accounts: dict[str, Account], username: str, password: str) -> Account | None:
    account = accounts.get(username)
    ok = verify_password(password, account.password_hash if account else _DUMMY_HASH)
    return account if ok and account else None
