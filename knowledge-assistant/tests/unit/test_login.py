"""Password hashing, signed sessions and the lockout (deployment stage 01, D29). No containers."""

from __future__ import annotations

import json

import pytest

from rag.service.login import (
    Account,
    LoginGuard,
    SessionSigner,
    authenticate,
    hash_password,
    load_accounts,
    verify_password,
)

SECRET = "x" * 40


def accounts(password: str = "correct horse battery staple") -> dict[str, Account]:
    raw = {"trading": {"groups": ["trading-desk"], "hash": hash_password(password)}}
    return load_accounts(json.dumps(raw))


def test_hash_verifies_and_is_salted() -> None:
    h1, h2 = hash_password("pw-123456"), hash_password("pw-123456")
    assert h1 != h2 and h1.startswith("scrypt:16384:8:1:")
    assert verify_password("pw-123456", h1) and not verify_password("pw-123457", h1)


def test_malformed_hash_never_verifies() -> None:
    assert not verify_password("x", "plain-text")
    assert not verify_password("x", "scrypt:1:2")
    assert not verify_password("x", "bcrypt:a:b:c:d:e")


def test_authenticate_unknown_user_and_wrong_password() -> None:
    accs = accounts()
    assert authenticate(accs, "trading", "correct horse battery staple") is not None
    assert authenticate(accs, "trading", "wrong") is None
    assert authenticate(accs, "nobody", "correct horse battery staple") is None


def test_accounts_need_groups_and_a_hash() -> None:
    with pytest.raises(ValueError):
        load_accounts(json.dumps({"a": {"groups": ["x"], "hash": "plaintext"}}))
    with pytest.raises(ValueError):
        load_accounts(json.dumps({"a": {"hash": hash_password("p")}}))
    assert load_accounts("") == {}


def test_session_round_trip() -> None:
    accs = accounts()
    signer = SessionSigner(SECRET, 3600)
    token = signer.issue(accs["trading"], now=1000)
    assert signer.verify(token, accs, now=1001).username == "trading"  # type: ignore[union-attr]


def test_session_expires() -> None:
    accs = accounts()
    signer = SessionSigner(SECRET, 3600)
    assert signer.verify(signer.issue(accs["trading"], now=1000), accs, now=1000 + 3601) is None


def test_tampered_or_foreign_session_is_rejected() -> None:
    accs = accounts()
    token = SessionSigner(SECRET, 3600).issue(accs["trading"])
    payload, mac = token.split(".")
    assert SessionSigner(SECRET, 3600).verify(payload + "." + mac[:-2] + "AA", accs) is None
    assert SessionSigner("y" * 40, 3600).verify(token, accs) is None  # other secret
    assert SessionSigner(SECRET, 3600).verify("garbage", accs) is None
    assert SessionSigner(SECRET, 3600).verify("a.b.c", accs) is None


def test_password_change_ends_open_sessions() -> None:
    signer = SessionSigner(SECRET, 3600)
    token = signer.issue(accounts("old password")["trading"])
    assert signer.verify(token, accounts("new password")) is None


def test_removed_account_session_is_rejected() -> None:
    signer = SessionSigner(SECRET, 3600)
    token = signer.issue(accounts()["trading"])
    assert signer.verify(token, {}) is None


def test_short_secret_is_refused() -> None:
    with pytest.raises(ValueError):
        SessionSigner("short", 3600)


def test_lockout_after_max_failures_then_expires() -> None:
    guard = LoginGuard(max_failures=3, lockout_s=60)
    for _ in range(2):
        guard.failed("trading", now=100)
    assert not guard.locked("trading", now=100)
    guard.failed("trading", now=100)
    assert guard.locked("trading", now=101) and not guard.locked("compliance", now=101)
    assert not guard.locked("trading", now=161)
    guard.failed("trading", now=162)  # after the lock ran out, counting starts again
    assert not guard.locked("trading", now=162)


def test_success_resets_the_count() -> None:
    guard = LoginGuard(max_failures=2, lockout_s=60)
    guard.failed("a", now=1)
    guard.succeeded("a")
    guard.failed("a", now=2)
    assert not guard.locked("a", now=2)


def test_guard_memory_is_bounded() -> None:
    guard = LoginGuard(max_failures=5, lockout_s=60, max_tracked=10)
    for i in range(100):
        guard.failed(f"user{i}")
    assert len(guard._failures) == 10
