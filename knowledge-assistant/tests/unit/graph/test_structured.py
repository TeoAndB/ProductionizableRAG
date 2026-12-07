"""JSON from small models: fences stripped, one retry with the error, then a clear failure (stage 04)."""

from __future__ import annotations

from typing import Any

import pytest

from rag.common.llm import ChatResult
from rag.service.graph.state import GradeVerdict, GuardrailVerdict
from rag.service.graph.structured import StructuredOutputError, ask_json, parse


class Replies:
    def __init__(self, *texts: str) -> None:
        self.texts = list(texts)
        self.calls: list[list[dict[str, Any]]] = []

    def __call__(self, messages: list[dict[str, Any]], alias: str, **kw: Any) -> ChatResult:
        assert kw["json_mode"] is True and kw["temperature"] == 0.0
        self.calls.append(list(messages))
        return ChatResult(self.texts.pop(0), alias, "fake/model", alias, 0, 1.0, 5, 5)


MSGS = [{"role": "system", "content": "s"}, {"role": "user", "content": "u"}]


@pytest.mark.parametrize(
    "raw", ['{"safe": true}', '```json\n{"safe": true}\n```', '  ```\n{"safe": true}```  ']
)
def test_parse_accepts_plain_and_fenced_json(raw: str) -> None:
    assert parse(GuardrailVerdict, raw).safe is True


def test_first_valid_reply_is_used() -> None:
    chat = Replies('{"relevant": [1, 3]}')
    verdict, res = ask_json(chat, GradeVerdict, MSGS, "chat-primary")
    assert verdict.relevant == [1, 3] and res.model_used == "chat-primary" and len(chat.calls) == 1


def test_invalid_reply_is_retried_once_with_the_error() -> None:
    chat = Replies("not json", '{"relevant": []}')
    verdict, _ = ask_json(chat, GradeVerdict, MSGS, "chat-primary")
    assert verdict.relevant == []
    retry = chat.calls[1]
    assert retry[-2] == {"role": "assistant", "content": "not json"}
    assert retry[-1]["role"] == "user" and "Not valid" in retry[-1]["content"]


def test_two_invalid_replies_raise() -> None:
    chat = Replies('{"safe": "maybe"}', "{}")
    with pytest.raises(StructuredOutputError, match="GuardrailVerdict"):
        ask_json(chat, GuardrailVerdict, MSGS, "chat-primary")
    assert len(chat.calls) == 2
