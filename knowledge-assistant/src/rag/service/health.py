"""Health endpoints: liveness for the container, readiness of every dependency for people and probes."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import Literal

import httpx
from fastapi import APIRouter, Request, Response
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.engine import Engine

from rag.common.settings import Settings

logger = logging.getLogger(__name__)

# A check returns a short detail string on success and raises on failure.
CheckFn = Callable[[], str]

router = APIRouter(prefix="/health", tags=["health"])


class CheckResult(BaseModel):
    ok: bool
    latency_ms: float
    detail: str


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    version: str
    env: str
    checks: dict[str, CheckResult]


class LiveResponse(BaseModel):
    status: Literal["ok"] = "ok"
    release: str = "unknown"  # the git commit the image was built from (GIT_SHA); the deployer reads it


def database_check(engine: Engine, timeout_s: float) -> CheckFn:
    """Connect, run a query, and confirm the pgvector extension is installed."""

    def check() -> str:
        with engine.connect() as conn:
            conn.execute(text(f"SET LOCAL statement_timeout = {int(timeout_s * 1000)}"))
            version = conn.execute(
                text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
            ).scalar_one_or_none()
        if version is None:
            raise RuntimeError("pgvector extension missing")
        return f"pgvector {version}"

    return check


def litellm_check(settings: Settings) -> CheckFn:
    """LiteLLM liveliness: the proxy process answers. Model health is checked by the model-gateway stage."""

    def check() -> str:
        url = f"{settings.litellm_base_url.rstrip('/')}/health/liveliness"
        response = httpx.get(url, timeout=settings.health_timeout_s)
        response.raise_for_status()
        return "proxy alive"

    return check


def run_check(fn: CheckFn) -> CheckResult:
    start = time.perf_counter()
    try:
        detail, ok = fn(), True
    except Exception as exc:  # every failure becomes a readable "not ok", never a 500
        detail, ok = f"{type(exc).__name__}: {exc}"[:200], False
        logger.warning("health check failed: %s", detail)
    return CheckResult(ok=ok, latency_ms=round((time.perf_counter() - start) * 1000, 1), detail=detail)


@router.get("/live", response_model=LiveResponse, summary="Liveness: the process is up")
def live(request: Request) -> LiveResponse:
    return LiveResponse(release=request.app.state.settings.git_sha)


@router.get(
    "",
    response_model=HealthResponse,
    summary="Readiness: database (with pgvector) and LiteLLM proxy",
    responses={503: {"model": HealthResponse, "description": "a dependency is down"}},
)
def health(request: Request, response: Response) -> HealthResponse:
    checks: dict[str, CheckFn] = request.app.state.health_checks
    results = {name: run_check(fn) for name, fn in checks.items()}
    all_ok = all(r.ok for r in results.values())
    if not all_ok:
        response.status_code = 503
    settings: Settings = request.app.state.settings
    return HealthResponse(
        status="ok" if all_ok else "degraded",
        version=settings.app_version,
        env=settings.app_env,
        checks=results,
    )
