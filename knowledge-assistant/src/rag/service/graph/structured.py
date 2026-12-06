"""Ask a model for JSON and validate it with Pydantic; retry once with the error (small models break JSON)."""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Callable, Sequence
from typing import Any

from pydantic import BaseModel, ValidationError

from rag.common.llm import ChatResult

logger = logging.getLogger(__name__)

ChatFn = Callable[..., ChatResult]

_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$")


class StructuredOutputError(ValueError):
    """The model returned invalid JSON twice."""


def parse[T: BaseModel](model: type[T], raw: str) -> T:
    text = _FENCE.sub("", raw.strip())
    return model.model_validate(json.loads(text))


def ask_json[T: BaseModel](
    chat: ChatFn,
    model: type[T],
    messages: Sequence[dict[str, str]],
    alias: str,
    max_tokens: int = 256,
) -> tuple[T, ChatResult]:
    """The validated object and the last ChatResult. Raises StructuredOutputError after 2 bad replies."""
    msgs: list[dict[str, Any]] = list(messages)
    for attempt in (1, 2):
        result = chat(msgs, alias=alias, max_tokens=max_tokens, temperature=0.0, json_mode=True)
        try:
            return parse(model, result.text), result
        except (ValueError, ValidationError) as e:  # json.JSONDecodeError is a ValueError
            logger.warning("invalid %s from %s (attempt %d): %s", model.__name__, alias, attempt, e)
            msgs = [
                *messages,
                {"role": "assistant", "content": result.text},
                {"role": "user", "content": f"Not valid: {str(e)[:300]}. Reply with the JSON only."},
            ]
    raise StructuredOutputError(f"{model.__name__}: invalid JSON twice from {alias}")
