"""`_tools/hosting.py`: secrets, the five logins, the access rule (deployment stages 01-03). No containers.

Runs against a temporary .env, never the real one."""

from __future__ import annotations

import json
import stat
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_tools"))

import hosting  # noqa: E402

from rag.service.login import load_accounts, verify_password  # noqa: E402


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / ".env"
    path.write_text("POSTGRES_USER=rag\nPOSTGRES_DB=rag\n")
    monkeypatch.setattr(hosting, "ENV", path)
    return path


def _logins(path: Path) -> dict[str, str]:
    out = {}
    for line in path.read_text().splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[0] in hosting.ACCOUNTS:
            out[parts[0]] = parts[1]
    return out


def test_ensure_secrets_creates_once_and_keeps_mode_600(env: Path) -> None:
    hosting.ensure_secrets()
    first = (hosting.get("SESSION_SECRET"), hosting.get("RAG_READER_PASSWORD"))
    assert first[0] and len(first[0]) >= 32 and first[1]
    hosting.ensure_secrets()
    assert (hosting.get("SESSION_SECRET"), hosting.get("RAG_READER_PASSWORD")) == first
    assert stat.S_IMODE(env.stat().st_mode) == 0o600
    assert hosting.get("POSTGRES_USER") == "rag"  # other lines kept


def test_users_writes_hashes_to_env_and_passwords_only_to_the_file(
    env: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    logins = tmp_path / "logins.txt"
    hosting.users(None, str(logins))
    assert stat.S_IMODE(logins.stat().st_mode) == 0o600
    passwords = _logins(logins)
    assert sorted(passwords) == sorted(hosting.ACCOUNTS)
    accounts = load_accounts(hosting.get("HOSTED_USERS") or "")
    for name, password in passwords.items():
        assert len(password) == hosting.PASSWORD_LENGTH and set(password) <= set(hosting.ALPHABET)
        assert verify_password(password, accounts[name].password_hash)
        assert accounts[name].groups == hosting.ACCOUNTS[name]
        assert password not in env.read_text()  # .env holds hashes only
        assert password not in capsys.readouterr().out  # nothing printed


def test_reset_changes_one_account_and_appends(env: Path, tmp_path: Path) -> None:
    logins = tmp_path / "logins.txt"
    hosting.users(None, str(logins))
    before = load_accounts(hosting.get("HOSTED_USERS") or "")
    hosting.users("trading", str(logins))
    after = load_accounts(hosting.get("HOSTED_USERS") or "")
    assert after["trading"].password_hash != before["trading"].password_hash
    assert all(after[n].password_hash == before[n].password_hash for n in hosting.ACCOUNTS if n != "trading")
    text = logins.read_text()
    assert text.count("employee ") == 1 and text.count("trading ") == 2  # the old file content is kept


def test_unknown_account_is_refused(env: Path) -> None:
    with pytest.raises(SystemExit):
        hosting.users("root", None)


def test_put_refuses_quotes_and_newlines(env: Path) -> None:
    with pytest.raises(ValueError):
        hosting.put("X", "a'b")
    with pytest.raises(ValueError):
        hosting.put("X", "a\nb")


def test_policy_opens_only_443(capsys: pytest.CaptureFixture[str]) -> None:
    hosting.policy("100.64.0.7")
    rule = json.loads(capsys.readouterr().out)
    assert rule["acls"] == [{"action": "accept", "src": ["autogroup:member"], "dst": ["100.64.0.7:443"]}]
    assert rule["ssh"] == []


def test_cli_usage_errors(env: Path) -> None:
    assert hosting.main([]) == 2
    assert hosting.main(["users", "--reset"]) == 2
    assert hosting.main(["nope"]) == 2
