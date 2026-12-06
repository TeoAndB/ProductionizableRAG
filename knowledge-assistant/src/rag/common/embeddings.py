"""Embeddings through the LiteLLM proxy (alias `embed`). Shared by ingestion and the future query side.

Rules: `_shared/models.md` (alias, 768 dims, `search_document:` / `search_query:` prefixes, batch 32).
Retry only transient transport errors (connection, timeout, 5xx); LiteLLM owns model-level retries.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from functools import lru_cache

import yaml
from openai import APIConnectionError, APITimeoutError, InternalServerError, OpenAI
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from rag.common.settings import WORKSPACE_ROOT, get_settings

logger = logging.getLogger(__name__)

DOC_PREFIX = "search_document: "
QUERY_PREFIX = "search_query: "


@lru_cache
def _client() -> OpenAI:
    s = get_settings()
    return OpenAI(
        base_url=f"{s.litellm_base_url}/v1", api_key=s.litellm_master_key, timeout=180, max_retries=0
    )


@retry(
    retry=retry_if_exception_type((APIConnectionError, APITimeoutError, InternalServerError)),
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=10),
    reraise=True,
)
def _embed_batch(texts: list[str]) -> list[list[float]]:
    s = get_settings()
    resp = _client().embeddings.create(model=s.embed_alias, input=texts)
    vectors = [d.embedding for d in sorted(resp.data, key=lambda d: d.index)]
    if len(vectors) != len(texts):
        raise ValueError(f"asked for {len(texts)} embeddings, got {len(vectors)}")
    for v in vectors:
        if len(v) != s.embed_dim:
            raise ValueError(f"embedding dim {len(v)} != {s.embed_dim} (see _shared/models.md)")
    return vectors


def embed_texts(texts: Sequence[str], prefix: str) -> list[list[float]]:
    size = get_settings().embed_batch_size
    out: list[list[float]] = []
    for i in range(0, len(texts), size):
        batch = [prefix + t for t in texts[i : i + size]]
        out.extend(_embed_batch(batch))
        logger.info("embedded %d/%d", min(i + size, len(texts)), len(texts))
    return out


def embed_documents(texts: Sequence[str]) -> list[list[float]]:
    return embed_texts(texts, DOC_PREFIX)


def embed_query(question: str) -> list[float]:
    return embed_texts([question], QUERY_PREFIX)[0]


def embedding_model_label() -> str:
    """What `ingestion_runs.embedding_model` records: alias and the model behind it.

    Read from `infra/litellm/config.yaml` (the one home for alias -> model), never hard-coded.
    """
    alias = get_settings().embed_alias
    config = yaml.safe_load((WORKSPACE_ROOT / "infra/litellm/config.yaml").read_text())
    for m in config.get("model_list", []):
        if m.get("model_name") == alias:
            return f"{alias}={m['litellm_params']['model']}"
    raise ValueError(f"alias {alias!r} not found in infra/litellm/config.yaml")
