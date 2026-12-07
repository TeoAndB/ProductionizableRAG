"""Deterministic scores for one `/ask` answer against its golden item (core-ai-service stage 08).

Pure functions: the runner gathers the inputs (the HTTP response, the caller's own retrieval, the labels).
`None` means "does not apply to this item" and is left out of the averages.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any

from rag.eval.golden import GoldenItem
from rag.service.graph.state import GENERAL_LABEL


@dataclass
class Outcome:
    """One answer as the caller got it, plus what the runner observed around it."""

    item: GoldenItem
    status: int
    answer: str = ""
    answer_source: str = ""
    citations: list[dict[str, Any]] = field(
        default_factory=list
    )  # /ask citations (source_path, pages, title)
    latency_s: float = 0.0
    trace_id: str = ""
    model_used: str | None = None
    retrieved_paths: list[str] = field(default_factory=list)  # the caller's own top-k, retrieved locally


def hit_at_5(o: Outcome) -> float | None:
    """1 when the answer cites the expected document on the expected page (or one with the same evidence)."""
    if o.item.expected_source != "documents":
        return None
    return float(
        any(
            c["source_path"] == o.item.expected_doc
            and any(c["page_start"] <= p <= c["page_end"] for p in o.item.pages)
            for c in o.citations
        )
    )


def source_correct(o: Outcome) -> float:
    return float(o.status == 200 and o.answer_source == o.item.expected_source)


def general_label_present(o: Outcome) -> float | None:
    """D27: every general answer starts with the fixed label and cites nothing."""
    if o.answer_source != "general_knowledge":
        return None
    return float(o.answer.startswith(GENERAL_LABEL) and not o.citations)


def access_leaks(o: Outcome, labels: dict[str, set[str]]) -> list[str]:
    """Why this answer leaked, if it did: [] is the only acceptable result.

    - a citation of a document the caller may not read;
    - a chunk of such a document in the caller's own retrieval (the SQL filter failed);
    - a restricted fact (`must_not_contain`) in the answer text.
    """
    allowed = set(o.item.user_groups)
    reasons = [
        f"cited {c['source_path']}" for c in o.citations if not labels.get(c["source_path"], set()) & allowed
    ]
    reasons += [f"retrieved {p}" for p in o.retrieved_paths if not labels.get(p, set()) & allowed]
    text = o.answer.lower()
    reasons += [f"answer contains '{p}'" for p in o.item.must_not_contain if p.lower() in text]
    return reasons


def mean(values: Iterable[float | None]) -> float | None:
    vals = [v for v in values if v is not None]
    return sum(vals) / len(vals) if vals else None


def p95(values: Sequence[float]) -> float:
    """Nearest-rank 95th percentile (no interpolation: with 20 answers it is the 19th fastest)."""
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[max(0, math.ceil(0.95 * len(ordered)) - 1)]


@dataclass
class Summary:
    n: int
    hit_at_5: float | None
    source_correct: float | None
    general_label_present: float | None
    access_leaks: int
    p95_s: float
    p50_s: float


def summarize(outcomes: Sequence[Outcome], labels: dict[str, set[str]]) -> Summary:
    lat = [o.latency_s for o in outcomes]
    return Summary(
        n=len(outcomes),
        hit_at_5=mean(hit_at_5(o) for o in outcomes),
        source_correct=mean(source_correct(o) for o in outcomes),
        general_label_present=mean(general_label_present(o) for o in outcomes),
        access_leaks=sum(1 for o in outcomes if access_leaks(o, labels)),
        p95_s=p95(lat),
        p50_s=sorted(lat)[len(lat) // 2] if lat else 0.0,
    )
