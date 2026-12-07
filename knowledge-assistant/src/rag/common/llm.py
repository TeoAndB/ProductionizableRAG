"""Chat models through the LiteLLM proxy.

Aliases live in `infra/litellm/config.yaml`, their reasons in `_shared/models.md`.

Resilience is split on purpose (coding standards: never stack retries):
- LiteLLM owns model-level behaviour: retries of the same model, the fallback chain, cooldowns.
- This module retries only reaching the proxy (connection errors, 3 attempts, short backoff) and turns
  "proxy unreachable" or "every model failed" into one clear `LLMUnavailableError` (the API maps it to 503).
Which model answered is read from the proxy's response headers, so the service needs no copy of the config.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import httpx
from openai import APIConnectionError, APIStatusError, APITimeoutError, OpenAI
from tenacity import RetryError, retry, retry_if_exception, stop_after_attempt, wait_exponential

from rag.common.settings import get_settings

logger = logging.getLogger(__name__)

PRIMARY = "chat-primary"


class LLMUnavailableError(RuntimeError):
    """No model could answer: the proxy is unreachable, timed out, or every model in the chain failed."""


@dataclass(frozen=True)
class ChatResult:
    text: str
    model_used: str  # alias that answered, e.g. "chat-fallback" after a fallback
    model_name: str  # deployment behind it, e.g. "ollama_chat/qwen2.5:1.5b-instruct"
    requested: str  # alias that was asked for
    fallbacks: int  # fallbacks LiteLLM attempted before this answer
    latency_ms: float
    prompt_tokens: int
    completion_tokens: int


@lru_cache
def _client() -> OpenAI:
    s = get_settings()
    return OpenAI(
        base_url=f"{s.litellm_base_url}/v1",
        api_key=s.litellm_master_key,
        timeout=httpx.Timeout(s.llm_timeout_s, connect=s.llm_connect_timeout_s),
        max_retries=0,  # retries live in LiteLLM (models) and in _create (proxy connection)
    )


def _is_connection_failure(exc: BaseException) -> bool:
    # APITimeoutError subclasses APIConnectionError in the OpenAI SDK; a timeout must not be retried (it would
    # multiply the wait), only a failure to reach the proxy at all.
    return isinstance(exc, APIConnectionError) and not isinstance(exc, APITimeoutError)


@retry(
    retry=retry_if_exception(_is_connection_failure),
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=0.5, min=0.5, max=2),
    reraise=False,
)
def _create(client: OpenAI, **kwargs: Any) -> Any:
    return client.chat.completions.with_raw_response.create(**kwargs)


def chat(
    messages: Sequence[dict[str, str]],
    alias: str = PRIMARY,
    max_tokens: int = 512,
    temperature: float = 0.1,
    client: OpenAI | None = None,
    json_mode: bool = False,
) -> ChatResult:
    """One chat completion by alias. Raises `LLMUnavailableError`, never hangs past the configured timeout.

    `json_mode` asks for a JSON object (Ollama's JSON format through LiteLLM); the caller still validates it.
    """
    start = time.perf_counter()
    extra = {"response_format": {"type": "json_object"}} if json_mode else {}
    try:
        raw = _create(
            client or _client(),
            model=alias,
            messages=list(messages),
            max_tokens=max_tokens,
            temperature=temperature,
            **extra,
        )
    except RetryError as e:  # 3 connection attempts failed: the proxy is down
        raise LLMUnavailableError(f"LiteLLM proxy unreachable: {e.last_attempt.exception()}") from e
    except APITimeoutError as e:
        raise LLMUnavailableError("LiteLLM call timed out") from e
    except APIStatusError as e:
        if e.status_code >= 500:  # LiteLLM answers 5xx when every model in the chain failed
            raise LLMUnavailableError(f"all models failed ({e.status_code}): {str(e)[:200]}") from e
        # 4xx is a bug in our request (bad alias, bad params): surface it, don't hide it as "unavailable"
        raise

    completion = raw.parse()
    headers = raw.headers
    usage = completion.usage
    result = ChatResult(
        text=(completion.choices[0].message.content or "").strip(),
        model_used=headers.get("x-litellm-model-group") or completion.model,
        model_name=headers.get("x-litellm-model-name", ""),
        requested=alias,
        fallbacks=int(headers.get("x-litellm-attempted-fallbacks") or 0),
        latency_ms=round((time.perf_counter() - start) * 1000, 1),
        prompt_tokens=usage.prompt_tokens if usage else 0,
        completion_tokens=usage.completion_tokens if usage else 0,
    )
    if result.model_used != alias:
        logger.warning("asked for %s, answered by %s (%s)", alias, result.model_used, result.model_name)
    return result
