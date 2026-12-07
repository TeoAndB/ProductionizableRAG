"""The answer graph (core-ai-service stage 04): LangGraph steps from a question to a labelled answer.

    guardrail -> retrieve -> grade -> generate -> validate_citations -> END      (documents)
        |                      |          ^             | bad citations: generate once more, then:
        |                      |          +-------------+
        |                      | no relevant chunk: rewrite -> retrieve (max_retrieval_attempts)
        |                      +-> answer_general -> END                          (general_knowledge)
        +-> refuse -> END  (unsafe only)                                          (refused)

Access: chunks come only from `retrieval.retrieve` (SQL filter + guard); `generate` sees only the graded ones.
`answer_general` sees no chunks at all, so it cannot repeat a restricted fact. Rules: D27 in governance.
`LLMUnavailableError` is not caught here: the API turns it into a 503.
"""

from __future__ import annotations

import logging
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Protocol

from langgraph.graph import END, START, StateGraph

from rag.common import llm
from rag.common.settings import Settings, get_settings
from rag.service import retrieval
from rag.service.graph.prompts import PROMPTS
from rag.service.graph.state import (
    GENERAL_LABEL,
    REFUSAL,
    AnswerDraft,
    AskResult,
    Citation,
    GradeVerdict,
    GraphState,
    GuardrailVerdict,
    RewriteResult,
)
from rag.service.graph.structured import ChatFn, StructuredOutputError, ask_json
from rag.service.retrieval import RetrievedChunk
from rag.service.tracing import Tracing

logger = logging.getLogger(__name__)

MARKER = re.compile(r"\[(\d+)\]")
SNIPPET_CHARS = 240


@dataclass
class Deps:
    """What the steps call. Tests swap in fakes; the service uses the defaults."""

    chat: ChatFn = llm.chat
    retrieve: Callable[..., list[RetrievedChunk]] = retrieval.retrieve
    settings: Settings = field(default_factory=get_settings)
    tracing: Tracing = field(default_factory=Tracing.disabled)  # stage 06: a span per step (D31)


class Node(Protocol):
    """A LangGraph node as its type stubs expect it: called with the state by keyword name `state`."""

    def __call__(self, state: GraphState) -> dict[str, Any]: ...


def _timed(name: str, fn: Callable[[GraphState], dict[str, Any]], tracing: Tracing) -> Node:
    """The step as a graph node: its time in `timings_ms`, and its trace span (stage 06)."""

    def run(state: GraphState) -> dict[str, Any]:
        with tracing.step(name) as span:
            start = time.perf_counter()
            update = fn(state)
            update["timings_ms"] = {name: round((time.perf_counter() - start) * 1000, 1)}
            span.record(dict(state), update)
        return update

    return run


def format_excerpts(chunks: list[RetrievedChunk]) -> str:
    return "\n\n".join(
        f'<excerpt n="{i}" title="{c.document_title}" pages="{c.page_start}-{c.page_end}">\n'
        f"{c.content}\n</excerpt>"
        for i, c in enumerate(chunks, 1)
    )


def check_citations(answer: str, n_chunks: int) -> tuple[list[int], str]:
    """Markers in order of first use, and an error text ('' when every marker maps to an excerpt)."""
    used = list(dict.fromkeys(int(m) for m in MARKER.findall(answer)))
    if not used:
        return [], "the answer cites no excerpt"
    bad = [n for n in used if not 1 <= n <= n_chunks]
    if bad:
        return used, f"cited {bad}, but only excerpts 1-{n_chunks} exist"
    return used, ""


def _snippet(c: RetrievedChunk) -> str:
    text = " ".join(c.content.split())
    return text if len(text) <= SNIPPET_CHARS else text[: SNIPPET_CHARS - 1].rsplit(" ", 1)[0] + "…"


def build_graph(deps: Deps | None = None) -> Any:
    d = deps or Deps()
    s = d.settings
    chat = d.tracing.wrap_chat(d.chat)  # one generation per model call when traced

    def guardrail(state: GraphState) -> dict[str, Any]:
        msgs = [
            {"role": "system", "content": PROMPTS["guardrail"]},
            {"role": "user", "content": f"Question:\n{state['question']}"},
        ]
        try:
            verdict, res = ask_json(chat, GuardrailVerdict, msgs, s.guardrail_alias, max_tokens=80)
        except StructuredOutputError:
            # Fail open: the guardrail only blocks abuse; access control does not depend on it (SQL does).
            logger.warning("guardrail output invalid twice; request allowed")
            return {"safe": True, "guard_reason": "guardrail output invalid; allowed"}
        return {"safe": verdict.safe, "guard_reason": verdict.reason, "models": {"guardrail": res.model_used}}

    def refuse(state: GraphState) -> dict[str, Any]:
        return {"answer": REFUSAL, "answer_source": "refused", "citations": [], "model_used": None}

    def retrieve(state: GraphState) -> dict[str, Any]:
        chunks = d.retrieve(state["query"], state["user_groups"], k=s.retrieval_top_k)
        return {"chunks": chunks, "attempts": state.get("attempts", 0) + 1}

    def grade(state: GraphState) -> dict[str, Any]:
        chunks = state["chunks"]
        if not chunks:
            return {"graded": []}
        msgs = [
            {"role": "system", "content": PROMPTS["grade"]},
            {"role": "user", "content": f"Question:\n{state['question']}\n\n{format_excerpts(chunks)}"},
        ]
        try:
            verdict, res = ask_json(chat, GradeVerdict, msgs, s.grade_alias, max_tokens=64)
        except StructuredOutputError:
            # Keep them all: generate is told to say "not answerable" when they don't hold the answer.
            logger.warning("grade output invalid twice; passing all %d chunks to generate", len(chunks))
            return {"graded": chunks}
        keep = sorted({n for n in verdict.relevant if 1 <= n <= len(chunks)})
        return {"graded": [chunks[n - 1] for n in keep], "models": {"grade": res.model_used}}

    def rewrite(state: GraphState) -> dict[str, Any]:
        msgs = [
            {"role": "system", "content": PROMPTS["rewrite"]},
            {"role": "user", "content": f"Question:\n{state['question']}"},
        ]
        try:
            out, res = ask_json(chat, RewriteResult, msgs, s.rewrite_alias, max_tokens=64)
        except StructuredOutputError:
            return {"query": state["question"], "attempts": s.max_retrieval_attempts}  # give up searching
        return {"query": out.query, "models": {"rewrite": res.model_used}}

    def generate(state: GraphState) -> dict[str, Any]:
        graded = state["graded"]
        user = f"Question:\n{state['question']}\n\n{format_excerpts(graded)}"
        if state.get("citation_error"):
            user += f"\n\nYour previous answer was rejected: {state['citation_error']}. Cite 1-{len(graded)}."
        msgs = [{"role": "system", "content": PROMPTS["generate"]}, {"role": "user", "content": user}]
        attempts = state.get("generate_attempts", 0) + 1
        try:
            draft, res = ask_json(chat, AnswerDraft, msgs, s.generate_alias, max_tokens=512)
        except StructuredOutputError:
            return {"draft": None, "generate_attempts": attempts, "citation_error": "invalid JSON"}
        return {"draft": draft, "generate_attempts": attempts, "models": {"generate": res.model_used}}

    def validate_citations(state: GraphState) -> dict[str, Any]:
        draft, graded = state.get("draft"), state["graded"]
        if draft is None:
            return {"citation_error": state.get("citation_error") or "no draft"}
        if not draft.answerable or not draft.answer.strip():
            return {"citation_error": "not answerable from the excerpts", "generate_attempts": 99}
        used, error = check_citations(draft.answer, len(graded))
        if error:
            return {"citation_error": error}
        cites = [
            Citation(
                n=n,
                document_title=graded[n - 1].document_title,
                source_path=graded[n - 1].source_path,
                page_start=graded[n - 1].page_start,
                page_end=graded[n - 1].page_end,
                snippet=_snippet(graded[n - 1]),
            )
            for n in used
        ]
        return {
            "answer": draft.answer.strip(),
            "answer_source": "documents",
            "citations": cites,
            "citation_error": "",
            "model_used": state["models"].get("generate"),
        }

    def answer_general(state: GraphState) -> dict[str, Any]:
        msgs = [
            {"role": "system", "content": PROMPTS["general"]},
            {"role": "user", "content": state["question"]},
        ]
        res = chat(msgs, alias=s.general_alias, max_tokens=400, temperature=0.2)
        return {
            "answer": f"{GENERAL_LABEL}\n\n{res.text}",
            "answer_source": "general_knowledge",
            "citations": [],
            "model_used": res.model_used,
            "models": {"answer_general": res.model_used},
        }

    # ---- routing ----
    def after_guardrail(state: GraphState) -> str:
        return "retrieve" if state["safe"] else "refuse"

    def after_grade(state: GraphState) -> str:
        if state["graded"]:
            return "generate"
        return "rewrite" if state["attempts"] < s.max_retrieval_attempts else "answer_general"

    def after_validate(state: GraphState) -> str:
        if state.get("answer_source") == "documents":
            return END
        return "generate" if state["generate_attempts"] < s.max_generate_attempts else "answer_general"

    g = StateGraph(GraphState)
    for name, fn in [
        ("guardrail", guardrail),
        ("refuse", refuse),
        ("retrieve", retrieve),
        ("grade", grade),
        ("rewrite", rewrite),
        ("generate", generate),
        ("validate_citations", validate_citations),
        ("answer_general", answer_general),
    ]:
        g.add_node(name, _timed(name, fn, d.tracing))
    g.add_edge(START, "guardrail")
    g.add_conditional_edges("guardrail", after_guardrail, ["retrieve", "refuse"])
    g.add_edge("refuse", END)
    g.add_edge("retrieve", "grade")
    g.add_conditional_edges("grade", after_grade, ["generate", "rewrite", "answer_general"])
    g.add_edge("rewrite", "retrieve")
    g.add_edge("generate", "validate_citations")
    g.add_conditional_edges("validate_citations", after_validate, [END, "generate", "answer_general"])
    g.add_edge("answer_general", END)
    return g.compile()


def ask(
    question: str,
    user_groups: list[str] | None,
    graph: Any | None = None,
    *,
    tracing: Tracing | None = None,
    caller_id: str = "dev",
) -> AskResult:
    """Run the graph for one question. `user_groups` come from the caller's identity, never the question.

    With `tracing` (stage 06) the run is one Langfuse trace; `caller_id` is stored only as a salted hash."""
    question = question.strip()
    if not question:
        raise ValueError("question is empty")
    start = time.perf_counter()
    groups = retrieval.normalize_groups(user_groups)
    state: GraphState = {
        "question": question,
        "user_groups": groups,
        "query": question,
        "attempts": 0,
        "generate_attempts": 0,
        "models": {},
        "timings_ms": {},
    }
    with (tracing or Tracing.disabled()).request(question, groups, caller_id) as trace:
        final = (graph or build_graph()).invoke(state)
        timings = dict(final.get("timings_ms", {}))
        timings["total"] = round((time.perf_counter() - start) * 1000, 1)
        result = AskResult(
            answer=final["answer"],
            answer_source=final["answer_source"],
            citations=final.get("citations", []),
            model_used=final.get("model_used"),
            retrieval_attempts=final.get("attempts", 0),
            timings_ms=timings,
            models=final.get("models", {}),
            trace_id=trace.trace_id,
        )
        trace.finish(result)
    return result
