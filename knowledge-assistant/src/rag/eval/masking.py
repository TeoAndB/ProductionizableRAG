"""What the eval runner may send to Langfuse (D31): its own `mask` hook (core-ai-service stage 08).

`run_experiment` uploads each item's input, output and expected output. The golden set quotes restricted
documents, so the runner scrubs, before upload, every string that contains:
- the text of a restricted chunk;
- a `must_not_contain` phrase (the restricted facts of the deny items);
- the expected answer or evidence of an item whose document is restricted.
Dataset items are masked here too (`dataset_item`): `create_dataset_item` is a plain API call and the
client's `mask` hook never runs on it. Answers are masked by the runner itself (`answer_for_upload`):
text written from a restricted document cannot be found by search-and-replace. Outside these lists, the
`<excerpt` fallback of `rag.service.tracing` applies.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from rag.eval.golden import GoldenItem, norm

RESTRICTED = "[restricted]"
BASE_GROUP = "all-employees"


def is_restricted_doc(path: str | None, labels: dict[str, set[str]]) -> bool:
    return path is not None and labels.get(path, set()) != {BASE_GROUP}


class Scrubber:
    def __init__(self, phrases: Iterable[str]) -> None:
        # Compared on normalised text, longest first; very short phrases would mask ordinary words.
        self.phrases = sorted({norm(p) for p in phrases if len(norm(p)) >= 3}, key=len, reverse=True)

    @classmethod
    def for_sets(
        cls,
        items: Iterable[GoldenItem],
        labels: dict[str, set[str]],
        restricted_chunks: Iterable[str],
    ) -> Scrubber:
        phrases = list(restricted_chunks)
        for it in items:
            phrases += it.must_not_contain
            if is_restricted_doc(it.expected_doc, labels):
                phrases += [it.expected_answer, *([it.evidence] if it.evidence else [])]
        return cls(phrases)

    def leaked(self, text: str) -> list[str]:
        """The scrub phrases found in `text` (for the post-run scan of what Langfuse holds)."""
        t = norm(text)
        return [p for p in self.phrases if p in t]

    def scrub(self, text: str) -> str:
        if self.leaked(text):
            return RESTRICTED
        return "[excerpts withheld]" if "<excerpt" in text else text

    def mask(self, *, data: Any, **_: Any) -> Any:
        """The Langfuse client's `mask` hook."""
        if isinstance(data, str):
            return self.scrub(data)
        if isinstance(data, dict):
            return {k: self.mask(data=v) for k, v in data.items()}
        if isinstance(data, list | tuple):
            return [self.mask(data=v) for v in data]
        return data


def answer_for_upload(answer: str, citations: list[dict[str, Any]], labels: dict[str, set[str]]) -> str:
    """The answer as Langfuse may see it: whole, unless it was written from a restricted document."""
    titles = sorted({c["document_title"] for c in citations if is_restricted_doc(c["source_path"], labels)})
    return f"[restricted answer: {', '.join(titles)}]" if titles else answer


def dataset_item(it: GoldenItem, dataset: str, scrubber: Scrubber) -> dict[str, Any]:
    """One Langfuse dataset item, masked (the SDK does not mask dataset items).

    Fixed id: a re-run overwrites it."""
    return {
        "id": f"{dataset}-{it.id}",
        "input": scrubber.mask(data={"question": it.question, "user_groups": it.user_groups}),
        "expected_output": scrubber.mask(
            data={"answer": it.expected_answer, "answer_source": it.expected_source, "evidence": it.evidence}
        ),
        "metadata": {
            "item_id": it.id,
            "expected_doc": it.expected_doc,
            "expected_page": it.expected_page,
            "expected_source": it.expected_source,
            "user_groups": it.user_groups,
        },
    }
