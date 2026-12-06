"""Unit tests for rag.common.llm with a fake HTTP transport (no proxy, no containers, no .env)."""

from __future__ import annotations

import httpx
import openai
import pytest

from rag.common import llm


def completion(content: str = "Answer [1].") -> dict:
    return {
        "id": "x",
        "object": "chat.completion",
        "created": 0,
        "model": "chat-primary",
        "choices": [
            {"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": content}}
        ],
        "usage": {"prompt_tokens": 12, "completion_tokens": 3, "total_tokens": 15},
    }


def make_client(handler) -> tuple[openai.OpenAI, list[httpx.Request]]:
    calls: list[httpx.Request] = []

    def recording(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return handler(request)

    client = openai.OpenAI(
        base_url="http://proxy.test/v1",
        api_key="test",
        max_retries=0,
        http_client=httpx.Client(transport=httpx.MockTransport(recording)),
    )
    return client, calls


@pytest.fixture(autouse=True)
def no_backoff(monkeypatch: pytest.MonkeyPatch) -> None:
    # keep the 3 proxy-connection attempts, skip the real sleeps between them
    monkeypatch.setattr(llm._create.retry, "sleep", lambda _s: None)  # type: ignore[attr-defined]


MSG = [{"role": "user", "content": "hi"}]


def test_reports_the_alias_that_answered() -> None:
    headers = {"x-litellm-model-group": "chat-primary", "x-litellm-model-name": "ollama_chat/kb-qwen3-4b"}
    client, calls = make_client(lambda r: httpx.Response(200, json=completion(), headers=headers))
    result = llm.chat(MSG, client=client)
    assert result.text == "Answer [1]."
    assert result.model_used == "chat-primary"
    assert result.model_name == "ollama_chat/kb-qwen3-4b"
    assert (result.prompt_tokens, result.completion_tokens, result.fallbacks) == (12, 3, 0)
    assert len(calls) == 1


def test_fallback_is_visible_in_the_result() -> None:
    headers = {"x-litellm-model-group": "chat-fallback", "x-litellm-attempted-fallbacks": "1"}
    client, _ = make_client(lambda r: httpx.Response(200, json=completion(), headers=headers))
    result = llm.chat(MSG, client=client)
    assert result.requested == "chat-primary"
    assert result.model_used == "chat-fallback"
    assert result.fallbacks == 1


def test_proxy_unreachable_is_retried_3_times_then_unavailable() -> None:
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    client, calls = make_client(refuse)
    with pytest.raises(llm.LLMUnavailableError, match="unreachable"):
        llm.chat(MSG, client=client)
    assert len(calls) == 3


def test_timeout_is_not_retried() -> None:
    def slow(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("too slow", request=request)

    client, calls = make_client(slow)
    with pytest.raises(llm.LLMUnavailableError, match="timed out"):
        llm.chat(MSG, client=client)
    assert len(calls) == 1


def test_all_models_failed_is_unavailable() -> None:
    client, calls = make_client(
        lambda r: httpx.Response(500, json={"error": {"message": "all deployments failed"}})
    )
    with pytest.raises(llm.LLMUnavailableError, match="all models failed"):
        llm.chat(MSG, client=client)
    assert len(calls) == 1


def test_bad_request_is_a_bug_not_unavailability() -> None:
    client, _ = make_client(lambda r: httpx.Response(400, json={"error": {"message": "unknown model"}}))
    with pytest.raises(openai.BadRequestError):
        llm.chat(MSG, alias="no-such-alias", client=client)
