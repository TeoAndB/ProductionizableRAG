"""Hosted mode end to end through the app, with fake answers (deployment stage 01, D29). No containers."""

from __future__ import annotations

import json
from typing import Any

import pytest
from fastapi.testclient import TestClient

from rag.common.settings import Settings
from rag.service.graph import AskResult
from rag.service.login import COOKIE, hash_password
from rag.service.main import create_app

PASSWORDS = {"employee": "pw-employee-1", "trading": "pw-trading-1", "admin": "pw-admin-1"}
GROUPS = {
    "employee": ["all-employees"],
    "trading": ["all-employees", "trading-desk"],
    "admin": ["all-employees", "trading-desk", "investment-committee", "compliance"],
}
HOSTED_USERS = json.dumps({u: {"groups": GROUPS[u], "hash": hash_password(p)} for u, p in PASSWORDS.items()})
HOST = "assistant.example.ts.net"


class RecordingAsk:
    def __init__(self) -> None:
        self.groups: list[list[str]] = []
        self.callers: list[str] = []

    def __call__(self, question: str, groups: list[str], caller_id: str = "dev") -> AskResult:
        self.groups.append(groups)
        self.callers.append(caller_id)
        return AskResult(
            answer="ok [1]",
            answer_source="documents",
            citations=[],
            model_used="chat-primary",
            retrieval_attempts=1,
            timings_ms={"total": 1.0},
            models={},
        )


def make(ask: Any = None, **overrides: Any) -> TestClient:
    values: dict[str, Any] = {
        "postgres_password": "t",
        "litellm_master_key": "t",
        "app_env": "hosted",
        "session_secret": "s" * 48,
        "hosted_users": HOSTED_USERS,
        "login_max_failures": 3,
    }
    s = Settings(**(values | overrides))
    app = create_app(settings=s, health_checks={}, ask_fn=ask or RecordingAsk(), topics_fn=lambda g: g)
    # https: the session cookie is Secure, so a client only sends it back over HTTPS (as on tailscale serve)
    return TestClient(app, base_url=f"https://{HOST}")


def login(c: TestClient, user: str, password: str | None = None) -> int:
    r = c.post("/login", json={"username": user, "password": password or PASSWORDS[user]})
    return r.status_code


def test_everything_needs_a_login() -> None:
    with make() as c:
        assert c.post("/api/v1/ask", json={"question": "abc"}).status_code == 401
        assert c.get("/api/v1/topics").status_code == 401
        assert c.get("/api/v1/health").status_code == 401  # readiness details are not public
        assert c.get("/api/v1/me").status_code == 401
        page = c.get("/", follow_redirects=False)
        assert page.status_code == 303 and page.headers["location"] == "/login"
        assert c.get("/login").status_code == 200
        assert c.get("/static/login.js").status_code == 200
        assert c.get("/api/v1/health/live").status_code == 200  # container liveness only


def test_swagger_and_schema_are_not_served() -> None:
    with make() as c:
        login(c, "admin")
        for path in ("/docs", "/redoc", "/openapi.json"):
            assert c.get(path).status_code == 404


def test_each_account_gets_its_groups_and_the_header_is_ignored() -> None:
    ask = RecordingAsk()
    with make(ask) as c:
        assert login(c, "employee") == 204
        r = c.post("/api/v1/ask", json={"question": "abc"}, headers={"X-User-Groups": "compliance"})
        assert r.status_code == 200
        assert c.get("/api/v1/me").json() == {"username": "employee", "groups": ["all-employees"]}
    assert ask.groups == [["all-employees"]]
    assert ask.callers == ["employee"]  # the login name reaches tracing (hashed there), never "dev"
    with make(ask) as c:
        login(c, "admin")
        c.post("/api/v1/ask", json={"question": "abc"})
    assert ask.groups[-1] == ["all-employees", "compliance", "investment-committee", "trading-desk"]


def test_cookie_is_httponly_secure_strict() -> None:
    with make() as c:
        r = c.post("/login", json={"username": "trading", "password": PASSWORDS["trading"]})
    cookie = r.headers["set-cookie"].lower()
    assert r.status_code == 204 and COOKIE in cookie
    assert "httponly" in cookie and "secure" in cookie and "samesite=strict" in cookie


def test_wrong_password_and_unknown_user_look_the_same() -> None:
    with make() as c:
        a = c.post("/login", json={"username": "trading", "password": "nope"})
        b = c.post("/login", json={"username": "ghost", "password": "nope"})
    assert a.status_code == b.status_code == 401 and a.json() == b.json()


def test_lockout_even_with_the_right_password() -> None:
    with make() as c:
        for _ in range(3):
            assert login(c, "trading", "wrong") == 401
        assert login(c, "trading") == 429  # locked: the right password does not help now
        assert login(c, "employee") == 204  # other accounts are not affected


def test_forged_and_tampered_cookies_are_rejected() -> None:
    with make() as c:
        c.cookies.set(COOKIE, "dHJhZGluZ3w5OTk5OTk5OTk5fGFiYw.AAAA", domain=HOST)
        assert c.get("/api/v1/me").status_code == 401


def test_logout_ends_the_session() -> None:
    with make() as c:
        login(c, "trading")
        assert c.get("/api/v1/me").status_code == 200
        c.post("/logout")
        assert c.get("/api/v1/me").status_code == 401


def test_cross_site_post_is_refused() -> None:
    with make() as c:
        login(c, "trading")
        r = c.post("/api/v1/ask", json={"question": "abc"}, headers={"Origin": "https://evil.example"})
        ok = c.post("/api/v1/ask", json={"question": "abc"}, headers={"Origin": f"https://{HOST}"})
    assert r.status_code == 403 and ok.status_code == 200


def test_same_origin_behind_a_proxy_that_rewrites_host() -> None:
    with make() as c:
        login(c, "trading")
        proxied = {"Origin": "https://laptop.tail1234.ts.net", "X-Forwarded-Host": "laptop.tail1234.ts.net"}
        assert c.post("/api/v1/ask", json={"question": "abc"}, headers=proxied).status_code == 200
        forged = {"Origin": "https://evil.example", "X-Forwarded-Host": "laptop.tail1234.ts.net"}
        assert c.post("/api/v1/ask", json={"question": "abc"}, headers=forged).status_code == 403
        null = {"Origin": "null"}
        assert c.post("/api/v1/ask", json={"question": "abc"}, headers=null).status_code == 403


def test_security_headers_on_every_response() -> None:
    with make() as c:
        for r in (c.get("/login"), c.get("/api/v1/me"), c.get("/docs")):
            assert "script-src 'self'" in r.headers["content-security-policy"]
            assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
            assert r.headers["x-frame-options"] == "DENY" and r.headers["cache-control"] == "no-store"


def test_only_listed_assets_are_served() -> None:
    with make() as c:
        # not logged in: anything outside the public list goes to the login page, never to a file
        for path in ("/static/../login.py", "/static/%2e%2e%2fweb.py", "/static/chat.html"):
            r = c.get(path, follow_redirects=False)
            assert r.status_code == 303 and r.headers["location"] == "/login"
        login(c, "admin")
        # logged in: only the fixed asset list exists; source files and traversal tricks are 404
        for path in ("/static/%2e%2e%2fweb.py", "/static/chat.html", "/static/web.py", "/login.py"):
            assert c.get(path, follow_redirects=False).status_code == 404
        assert c.get("/static/chat.js").status_code == 200


def test_login_page_shows_the_release_without_a_session() -> None:
    with make(git_sha="abc1234") as c:
        assert 'id="version"' in c.get("/login").text
        assert "/api/v1/health/live" in c.get("/static/login.js").text
        assert c.get("/api/v1/health/live").json()["release"] == "abc1234"  # public, like the probe itself


def test_hosted_mode_refuses_to_start_without_accounts_or_secret() -> None:
    with pytest.raises(RuntimeError), make(hosted_users=""):
        pass
    with pytest.raises(ValueError), make(session_secret="short"):
        pass


def test_dev_mode_has_no_login_pages() -> None:
    s = Settings(postgres_password="t", litellm_master_key="t", app_env="dev")
    with TestClient(
        create_app(settings=s, health_checks={}, ask_fn=RecordingAsk(), topics_fn=lambda g: g)
    ) as c:
        assert c.get("/login").status_code == 404
        assert c.get("/docs").status_code == 200
