"""Core AI Service app factory. Run: uvicorn rag.service.main:app (see Dockerfile)."""

from __future__ import annotations

import logging
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from rag.common.db import get_engine
from rag.common.settings import Settings, get_settings
from rag.service import retrieval
from rag.service.ask import AskFn, TopicsFn
from rag.service.ask import router as ask_router
from rag.service.health import CheckFn, database_check, litellm_check
from rag.service.health import router as health_router
from rag.service.tracing import Tracing
from rag.service.web import hosted_guard, setup_hosted
from rag.service.web import router as web_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)

API_PREFIX = "/api/v1"


def create_app(
    settings: Settings | None = None,
    health_checks: dict[str, CheckFn] | None = None,
    ask_fn: AskFn | None = None,
    topics_fn: TopicsFn | None = None,
) -> FastAPI:
    """Build the app. Tests pass `settings` and fakes; production passes nothing."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.settings = settings or get_settings()
        app.version = app.state.settings.app_version  # OpenAPI is built lazily, after startup
        app.state.ask_slots = threading.BoundedSemaphore(app.state.settings.ask_max_concurrent)
        app.state.tracing = Tracing.disabled() if ask_fn else Tracing.from_settings(app.state.settings)
        app.state.ask_fn = ask_fn or _default_ask_fn(app.state.settings, app.state.tracing)
        app.state.topics_fn = topics_fn or retrieval.visible_titles
        if app.state.settings.app_env == "hosted":
            setup_hosted(app, app.state.settings)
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
            app.state.tracing.shutdown()  # send buffered spans (bounded by the export timeout)
            engine.dispose()
            logger.info("Core AI Service stopped")

    app = FastAPI(
        title="Knowledge Assistant - Core AI Service",
        description=(
            "Cited, access-filtered answers from internal documents (Case C). "
            "Local stack: PostgreSQL + pgvector, LiteLLM proxy, Ollama. "
            "Each answer says where it comes from (`answer_source`): internal documents with citations, or a "
            "labelled general-knowledge answer when nothing you may read covers the question. "
            "In dev, set your groups with the `X-User-Groups` header."
        ),
        version="0.1.0",  # replaced at startup from settings.app_version
        lifespan=lifespan,
    )
    app.include_router(health_router, prefix=API_PREFIX)
    app.include_router(ask_router, prefix=API_PREFIX)
    app.include_router(web_router)
    app.middleware("http")(hosted_guard)
    return app


def _default_ask_fn(settings: Settings, tracing: Tracing) -> AskFn:
    """Compile the answer graph once; every request reuses it."""
    from rag.service.graph import Deps, ask, build_graph

    graph = build_graph(Deps(settings=settings, tracing=tracing))
    return lambda question, groups, caller_id: ask(
        question, groups, graph=graph, tracing=tracing, caller_id=caller_id
    )


app = create_app()
