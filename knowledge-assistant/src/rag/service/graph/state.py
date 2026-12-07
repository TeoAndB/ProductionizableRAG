"""Graph state and the structured outputs of each step (core-ai-service stage 04)."""

from __future__ import annotations

from typing import Annotated, Literal, TypedDict

from pydantic import BaseModel, Field

from rag.service.retrieval import RetrievedChunk

AnswerSource = Literal["documents", "general_knowledge", "refused"]

# D27: added by code in front of every general_knowledge answer, so a small model cannot drop or reword it.
# Same words whether nothing exists or the caller may not read it (no hint that restricted documents exist).
GENERAL_LABEL = (
    "Not from internal documents: I couldn't find internal documents on this that you have access to. "
    "This answer comes from the model's general knowledge and may be inaccurate or out of date."
)
REFUSAL = "I can't help with that request."


# ---- structured outputs the models must return (validated with Pydantic) ----
class GuardrailVerdict(BaseModel):
    safe: bool
    reason: str = ""


class GradeVerdict(BaseModel):
    relevant: list[int] = Field(default_factory=list)


class RewriteResult(BaseModel):
    query: str = Field(min_length=2)


class AnswerDraft(BaseModel):
    answerable: bool
    answer: str = ""


# ---- what the graph returns ----
class Citation(BaseModel):
    n: int  # the [n] marker in the answer
    document_title: str
    source_path: str
    page_start: int
    page_end: int
    snippet: str


class AskResult(BaseModel):
    answer: str
    answer_source: AnswerSource
    citations: list[Citation]
    model_used: str | None  # alias that wrote the answer; None for a refusal
    retrieval_attempts: int
    timings_ms: dict[str, float]
    models: dict[str, str]  # step -> alias that actually answered (shows fallbacks)
    trace_id: str | None = None  # the Langfuse trace id when tracing is on (stage 06)


def _add_times(a: dict[str, float], b: dict[str, float]) -> dict[str, float]:
    """Steps can run twice (retrieve, grade, generate): add their times instead of overwriting."""
    out = dict(a)
    for k, v in b.items():
        out[k] = round(out.get(k, 0.0) + v, 1)
    return out


def _merge(a: dict[str, str], b: dict[str, str]) -> dict[str, str]:
    return {**a, **b}


class GraphState(TypedDict, total=False):
    question: str
    user_groups: list[str]  # already normalized (always holds all-employees)
    query: str  # what retrieval searches for: the question, or its rewrite
    attempts: int  # retrieval attempts so far
    safe: bool
    guard_reason: str
    chunks: list[RetrievedChunk]  # last retrieval, only chunks the caller may read
    graded: list[RetrievedChunk]  # the ones the grade step kept: the only context generate sees
    draft: AnswerDraft | None  # generate's last reply, checked by validate_citations
    generate_attempts: int
    citation_error: str
    answer: str
    answer_source: AnswerSource
    citations: list[Citation]
    model_used: str | None
    models: Annotated[dict[str, str], _merge]
    timings_ms: Annotated[dict[str, float], _add_times]
