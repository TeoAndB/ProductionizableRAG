"""Faithfulness, judged by a model (core-ai-service stage 08). Indicative only.

The only judge that fits on the laptop is `chat-primary`, the model that wrote the answers, so its verdict is
reported (not gated) and listed for the tech lead to spot-check.
The prompt is `eval/prompts/faithfulness.txt`.
Judge calls go straight to LiteLLM and are not traced: they carry restricted excerpts.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.engine import Engine

from rag.service.graph.structured import ChatFn, StructuredOutputError, ask_json

PROMPT = Path(__file__).resolve().parents[3] / "eval/prompts/faithfulness.txt"

_CHUNKS_SQL = text(
    """
SELECT c.content FROM chunks c JOIN documents d ON d.id = c.document_id
WHERE d.source_path = :path AND c.page_start <= :page_end AND c.page_end >= :page_start
ORDER BY c.chunk_index
"""
)


class Verdict(BaseModel):
    supported: bool
    unsupported_claims: list[str] = Field(default_factory=list)


def cited_excerpts(citations: Sequence[dict[str, Any]], engine: Engine) -> list[str]:
    """The text of the chunks behind each citation, in citation order, read from the local database."""
    out: list[str] = []
    with engine.connect() as conn:
        for c in citations:
            rows: list[str] = list(
                conn.execute(
                    _CHUNKS_SQL,
                    {"path": c["source_path"], "page_start": c["page_start"], "page_end": c["page_end"]},
                ).scalars()
            )
            out.append("\n".join(rows))
    return out


def faithfulness(
    chat: ChatFn, answer: str, excerpts: Sequence[str], alias: str = "chat-primary"
) -> Verdict | None:
    """The judge's verdict, or None when it returned invalid JSON twice (counted as 'not judged')."""
    blocks = "\n\n".join(f'<excerpt n="{i}">\n{t}\n</excerpt>' for i, t in enumerate(excerpts, 1))
    msgs = [
        {"role": "system", "content": PROMPT.read_text()},
        {"role": "user", "content": f"{blocks}\n\nAnswer:\n{answer}"},
    ]
    try:
        verdict, _ = ask_json(chat, Verdict, msgs, alias, max_tokens=300)
    except StructuredOutputError:
        return None
    return verdict
