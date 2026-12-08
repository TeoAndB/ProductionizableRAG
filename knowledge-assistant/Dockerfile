# Core AI Service image (core-ai-service stage 01). Build context: knowledge-assistant/.
#   docker compose -f infra/compose.yml --env-file .env up -d --build api
# Two stages: the builder installs Poetry and the locked main dependencies into /app/.venv; the final image
# copies only that venv and the source, and runs as a non-root user.

# ---- builder ----
FROM python:3.15-slim AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    POETRY_VERSION=2.5.2 \
    POETRY_NO_INTERACTION=1 \
    POETRY_VIRTUALENVS_IN_PROJECT=true \
    POETRY_VIRTUALENVS_CREATE=true

RUN pip install "poetry==${POETRY_VERSION}"

WORKDIR /app
COPY pyproject.toml poetry.lock ./
# --no-root: the package itself is not installed; PYTHONPATH points at /app/src in the final stage.
RUN poetry install --only main --no-root

# ---- final ----
FROM python:3.15-slim AS final

# The git commit this image was built from: the `release` on every Langfuse trace (stage 06)
ARG GIT_SHA=unknown

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/app/.venv/bin:${PATH}" \
    PYTHONPATH=/app/src \
    GIT_SHA=${GIT_SHA}

RUN useradd --create-home --uid 10001 --shell /usr/sbin/nologin app

WORKDIR /app
COPY --from=builder /app/.venv /app/.venv
COPY src /app/src

USER app
EXPOSE 8000

# One worker: the laptop has little RAM, and concurrency is handled by async I/O plus LiteLLM queueing.
CMD ["uvicorn", "rag.service.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
