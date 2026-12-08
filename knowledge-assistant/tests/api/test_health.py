"""API tests for the health endpoints, with fake dependency checks (no containers, no .env needed)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from rag.common.settings import Settings
from rag.service.main import create_app


def fake_settings() -> Settings:
    return Settings(postgres_password="test", litellm_master_key="test", app_version="9.9.9")


def ok() -> str:
    return "fine"


def boom() -> str:
    raise ConnectionError("connection refused")


def client(checks: dict) -> TestClient:
    return TestClient(create_app(settings=fake_settings(), health_checks=checks))


def test_live_needs_no_dependencies() -> None:
    with client({"database": boom}) as c:
        r = c.get("/api/v1/health/live")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "release": "unknown"}  # the image's GIT_SHA (deployment 05)


def test_health_ok_when_all_checks_pass() -> None:
    with client({"database": ok, "litellm": ok}) as c:
        r = c.get("/api/v1/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["version"] == "9.9.9"
    assert set(body["checks"]) == {"database", "litellm"}
    assert all(check["ok"] for check in body["checks"].values())


def test_health_503_and_readable_detail_when_a_check_fails() -> None:
    with client({"database": ok, "litellm": boom}) as c:
        r = c.get("/api/v1/health")
    assert r.status_code == 503
    body = r.json()
    assert body["status"] == "degraded"
    assert body["checks"]["database"]["ok"] is True
    assert body["checks"]["litellm"]["ok"] is False
    assert "ConnectionError" in body["checks"]["litellm"]["detail"]


def test_openapi_lists_health_routes_and_version() -> None:
    with client({"database": ok}) as c:
        spec = c.get("/openapi.json").json()
    assert {"/api/v1/health", "/api/v1/health/live"} <= set(spec["paths"])
    assert spec["info"]["version"] == "9.9.9"
