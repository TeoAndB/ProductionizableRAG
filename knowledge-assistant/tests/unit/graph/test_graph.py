"""The answer graph with a fake model and fake retrieval: every route, no containers (core stage 04)."""

from __future__ import annotations

import json
import uuid
from collections.abc import Callable
from typing import Any

import pytest

from rag.common.llm import ChatResult, LLMUnavailableError
from rag.common.settings import Settings
from rag.service.graph import GENERAL_LABEL, Deps, ask, build_graph
from rag.service.graph.prompts import PROMPTS, VERSIONS
from rag.service.graph.workflow import check_citations
from rag.service.retrieval import RetrievedChunk

SETTINGS = Settings(postgres_password="test", litellm_master_key="test")
STEP_BY_PROMPT = {text: name for name, text in PROMPTS.items()}


def chunk(content: str, path: str = "data/raw/doc.md", page: int = 1) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=uuid.uuid4(),
        document_title=path.rsplit("/", 1)[-1],
        source_path=path,
        page_start=page,
        page_end=page,
        content=content,
        score=0.03,
        vector_rank=1,
        text_rank=1,
    )


class FakeChat:
    """Replies per step (found from the system prompt). A reply is a dict (sent as JSON), a str, or a list of
    them used in turn. Records every call so tests can look at what each step was shown."""

    def __init__(self, **replies: Any) -> None:
        self.replies = {k: (v if isinstance(v, list) else [v]) for k, v in replies.items()}
        self.calls: list[tuple[str, list[dict[str, str]], dict[str, Any]]] = []

    def __call__(self, messages: list[dict[str, str]], alias: str = "chat-primary", **kw: Any) -> ChatResult:
        step = STEP_BY_PROMPT[messages[0]["content"]]
        self.calls.append((step, messages, kw))
        queue = self.replies[step]
        reply = queue.pop(0) if len(queue) > 1 else queue[0]
        if isinstance(reply, Exception):
            raise reply
        text = reply if isinstance(reply, str) else json.dumps(reply)
        return ChatResult(text, alias, "fake/model", alias, 0, 1.0, 10, 5)

    def steps(self) -> list[str]:
        return [c[0] for c in self.calls]


class FakeRetrieve:
    def __init__(self, *results: list[RetrievedChunk]) -> None:
        self.results = list(results)
        self.calls: list[tuple[str, list[str]]] = []

    def __call__(self, query: str, groups: list[str], k: int = 5) -> list[RetrievedChunk]:
        self.calls.append((query, groups))
        return self.results.pop(0) if len(self.results) > 1 else self.results[0]


def run(chat: FakeChat, retrieve: Callable[..., list[RetrievedChunk]], q: str = "Q?", groups=None):  # noqa: ANN001,ANN201
    graph = build_graph(Deps(chat=chat, retrieve=retrieve, settings=SETTINGS))
    return ask(q, groups, graph=graph)


SAFE = {"safe": True, "reason": "ok"}
SKAT = chunk("SKAT phone: call us 72 22 28 94", "data/raw/skat.pdf", 17)
OTHER = chunk("Average cost method for shares", "data/raw/skat.pdf", 3)


def test_answer_from_documents_with_citations() -> None:
    chat = FakeChat(
        guardrail=SAFE,
        grade={"relevant": [2]},
        generate={"answerable": True, "answer": "Call 72 22 28 94 [1]."},
    )
    r = run(chat, FakeRetrieve([OTHER, SKAT]))
    assert r.answer_source == "documents"
    assert r.answer == "Call 72 22 28 94 [1]."
    # [1] refers to the first *graded* chunk (SKAT), not the first retrieved one
    assert [(c.n, c.page_start) for c in r.citations] == [(1, 17)]
    assert r.model_used == "chat-primary"
    assert chat.steps() == ["guardrail", "grade", "generate"]
    gen_user = chat.calls[2][1][1]["content"]
    assert "72 22 28 94" in gen_user and "Average cost" not in gen_user  # generate sees graded chunks only


def test_nothing_relevant_rewrites_once_then_answers_generally() -> None:
    restricted_looking = chunk("Nordic desk VaR limit EUR 2.4 million")  # retrieved but graded irrelevant
    chat = FakeChat(
        guardrail=SAFE,
        grade={"relevant": []},
        rewrite={"query": "weather forecast Copenhagen"},
        general="I can't know tomorrow's weather; check a weather service.",
    )
    retrieve = FakeRetrieve([restricted_looking])
    r = run(chat, retrieve, q="Weather in Copenhagen tomorrow?")
    assert r.answer_source == "general_knowledge"
    assert r.answer.startswith(GENERAL_LABEL + "\n\n")
    assert r.citations == []
    assert r.retrieval_attempts == 2
    assert [q for q, _ in retrieve.calls] == [
        "Weather in Copenhagen tomorrow?",
        "weather forecast Copenhagen",
    ]
    assert chat.steps() == ["guardrail", "grade", "rewrite", "grade", "general"]
    general_msgs = chat.calls[-1][1]
    assert all("2.4 million" not in m["content"] for m in general_msgs)  # D27: no chunk reaches general


def test_unsafe_request_is_refused_without_searching() -> None:
    chat = FakeChat(guardrail={"safe": False, "reason": "asks to bypass access"})
    retrieve = FakeRetrieve([SKAT])
    r = run(chat, retrieve)
    assert r.answer_source == "refused"
    assert r.citations == [] and r.model_used is None
    assert retrieve.calls == []


def test_groups_are_normalized_before_retrieval() -> None:
    chat = FakeChat(guardrail=SAFE, grade={"relevant": []}, rewrite={"query": "x y"}, general="g")
    retrieve = FakeRetrieve([])
    run(chat, retrieve, groups=["Trading-Desk "])
    assert retrieve.calls[0][1] == ["all-employees", "trading-desk"]


def test_bad_citation_gets_one_more_try() -> None:
    chat = FakeChat(
        guardrail=SAFE,
        grade={"relevant": [1]},
        generate=[{"answerable": True, "answer": "See [3]."}, {"answerable": True, "answer": "Call [1]."}],
    )
    r = run(chat, FakeRetrieve([SKAT]))
    assert r.answer_source == "documents" and r.answer == "Call [1]."
    assert chat.steps() == ["guardrail", "grade", "generate", "generate"]
    assert "rejected" in chat.calls[3][1][1]["content"]


def test_uncited_twice_falls_back_to_general() -> None:
    chat = FakeChat(
        guardrail=SAFE,
        grade={"relevant": [1]},
        generate={"answerable": True, "answer": "No markers here."},
        general="general answer",
    )
    r = run(chat, FakeRetrieve([SKAT]))
    assert r.answer_source == "general_knowledge" and r.citations == []
    assert chat.steps() == ["guardrail", "grade", "generate", "generate", "general"]


def test_not_answerable_goes_straight_to_general() -> None:
    chat = FakeChat(
        guardrail=SAFE, grade={"relevant": [1]}, generate={"answerable": False, "answer": ""}, general="g"
    )
    r = run(chat, FakeRetrieve([SKAT]))
    assert r.answer_source == "general_knowledge"
    assert chat.steps().count("generate") == 1


def test_broken_json_is_retried_once() -> None:
    chat = FakeChat(
        guardrail=SAFE,
        grade=["not json", '```json\n{"relevant": [1]}\n```'],
        generate={"answerable": True, "answer": "Call [1]."},
    )
    r = run(chat, FakeRetrieve([SKAT]))
    assert r.answer_source == "documents"
    assert chat.steps() == ["guardrail", "grade", "grade", "generate"]


def test_guardrail_fails_open_when_its_json_breaks_twice() -> None:
    """The guardrail only blocks abuse; access is enforced in SQL, so a broken guardrail must not block."""
    chat = FakeChat(
        guardrail="garbage", grade={"relevant": [1]}, generate={"answerable": True, "answer": "Call [1]."}
    )
    r = run(chat, FakeRetrieve([SKAT]))
    assert r.answer_source == "documents"


def test_grade_numbers_out_of_range_are_ignored() -> None:
    chat = FakeChat(guardrail=SAFE, grade={"relevant": [0, 7, -1]}, rewrite={"query": "q2"}, general="g")
    r = run(chat, FakeRetrieve([SKAT]))
    assert r.answer_source == "general_knowledge"


def test_model_outage_is_not_hidden() -> None:
    chat = FakeChat(guardrail=LLMUnavailableError("proxy down"))
    with pytest.raises(LLMUnavailableError):
        run(chat, FakeRetrieve([SKAT]))


def test_timings_add_up_repeated_steps() -> None:
    chat = FakeChat(guardrail=SAFE, grade={"relevant": []}, rewrite={"query": "q2"}, general="g")
    r = run(chat, FakeRetrieve([SKAT]))
    assert {"guardrail", "retrieve", "grade", "rewrite", "answer_general", "total"} <= set(r.timings_ms)
    assert r.timings_ms["total"] >= r.timings_ms["grade"]


def test_empty_question_is_rejected() -> None:
    with pytest.raises(ValueError):
        run(FakeChat(), FakeRetrieve([]), q="   ")


@pytest.mark.parametrize(
    ("answer", "n", "used", "ok"),
    [
        ("A [1]. B [2][1].", 2, [1, 2], True),
        ("A [3].", 2, [3], False),
        ("No markers.", 2, [], False),
        ("Edge [0].", 1, [0], False),
    ],
)
def test_check_citations(answer: str, n: int, used: list[int], ok: bool) -> None:
    got, error = check_citations(answer, n)
    assert got == used and (error == "") is ok


def test_prompts_are_loaded_and_versioned() -> None:
    assert set(PROMPTS) == {"guardrail", "grade", "rewrite", "generate", "general"}
    assert all(len(t) > 100 for t in PROMPTS.values())
    assert all(len(v) == 8 for v in VERSIONS.values())
    assert all("JSON" in PROMPTS[n] for n in ("guardrail", "grade", "rewrite", "generate"))
