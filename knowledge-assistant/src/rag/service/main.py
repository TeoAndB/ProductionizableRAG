"""Core AI Service app factory. Run: uvicorn rag.service.main:app (see Dockerfile)."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from rag.common.db import get_engine
from rag.common.settings import Settings, get_settings
from rag.service.health import CheckFn, database_check, litellm_check
from rag.service.health import router as health_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)

API_PREFIX = "/api/v1"


def create_app(settings: Settings | None = None, health_checks: dict[str, CheckFn] | None = None) -> FastAPI:
    """Build the app. Tests pass `settings` and fake `health_checks`; production passes nothing."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.settings = settings or get_settings()
        app.version = app.state.settings.app_version  # OpenAPI is built lazily, after startup
        if health_checks is not None:
            app.state.health_checks = health_checks
            yield
            return
        engine = get_engine()
        app.state.engine = engine
        app.state.health_checks = {
            "database": database_check(engine, app.state.settings.health_timeout_s),
            "litellm": litellm_check(app.state.settings),
        }
        logger.info("Core AI Service started (env=%s)", app.state.settings.app_env)
        try:
            yield
        finally:
            engine.dispose()
            logger.info("Core AI Service stopped")

    app = FastAPI(
        title="Knowledge Assistant - Core AI Service",
        description=(
            "Cited, access-filtered answers from internal documents (Case C). "
            "Local stack: PostgreSQL + pgvector, LiteLLM proxy, Ollama. "
            "`/ask` arrives in core-ai-service stage 05."
        ),
        version="0.1.0",  # replaced at startup from settings.app_version
        lifespan=lifespan,
    )
    app.include_router(health_router, prefix=API_PREFIX)
    return app


app = create_app()
