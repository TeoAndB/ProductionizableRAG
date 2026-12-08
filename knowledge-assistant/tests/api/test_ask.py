"""API tests for /ask and /topics with a fake answer graph (no containers, no .env needed)."""

from __future__ import annotations

import threading
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from rag.common.llm import LLMUnavailableError
from rag.common.settings import Settings
from rag.service.graph import GENERAL_LABEL, AskResult, Citation
from rag.service.main import create_app

CITE = Citation(
    n=1, document_title="Doc", source_path="data/raw/doc.md", page_start=1, page_end=1, snippet="text"
)


def result(source: str = "documents") -> AskResult:
    return AskResult(
        answer="EUR 2.4 million [1]" if source == "documents" else f"{GENERAL_LABEL}\n\ngeneral",
        answer_source=source,  # type: ignore[arg-type]
        citations=[CITE] if source == "documents" else [],
        model_used="chat-primary",
        retrieval_attempts=1,
        timings_ms={"total": 1234.0},
        models={},
    )


class FakeAsk:
    def __init__(self, outcome: Any = None) -> None:
        self.outcome = outcome if outcome is not None else result()
        self.calls: list[tuple[str, list[str]]] = []

    def __call__(self, question: str, groups: list[str], caller_id: str = "dev") -> AskResult:
        self.calls.append((question, groups))
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome


def client(ask: Any = None, env: str = "dev", topics: Any = None, **settings: Any) -> TestClient:
    s = Settings(postgres_password="t", litellm_master_key="t", app_env=env, **settings)
    app = create_app(
        settings=s,
        health_checks={},
        ask_fn=ask or FakeAsk(),
        topics_fn=topics or (lambda groups: [f"titles for {','.join(groups)}"]),
    )
    return TestClient(app)


def test_answer_with_citations() -> None:
    ask = FakeAsk()
    with client(ask) as c:
        r = c.post("/api/v1/ask", json={"question": "  What is the VaR limit?  "})
    assert r.status_code == 200
    body = r.json()
    assert body["answer_source"] == "documents" and body["citations"][0]["n"] == 1
    assert len(body["trace_id"]) == 32 and body["timings_ms"]["total"] == 1234.0
    assert ask.calls == [("What is the VaR limit?", ["all-employees"])]  # trimmed; default group


def test_dev_header_sets_groups() -> None:
    ask = FakeAsk()
    with client(ask) as c:
        c.post("/api/v1/ask", json={"question": "abc"}, headers={"X-User-Groups": "Trading-Desk, compliance"})
    assert ask.calls[0][1] == ["all-employees", "compliance", "trading-desk"]


def test_outside_dev_the_header_is_ignored_and_login_required() -> None:
    ask = FakeAsk()
    with client(ask, env="prod") as c:
        r = c.post("/api/v1/ask", json={"question": "abc"}, headers={"X-User-Groups": "compliance"})
        t = c.get("/api/v1/topics", headers={"X-User-Groups": "compliance"})
    assert r.status_code == 401 and t.status_code == 401
    assert ask.calls == []


def test_general_answer_passes_through() -> None:
    with client(FakeAsk(result("general_knowledge"))) as c:
        body = c.post("/api/v1/ask", json={"question": "weather?"}).json()
    assert body["answer_source"] == "general_knowledge"
    assert body["answer"].startswith(GENERAL_LABEL) and body["citations"] == []


def test_invalid_input_is_422() -> None:
    with client() as c:
        assert c.post("/api/v1/ask", json={"question": "hi"}).status_code == 422
        assert c.post("/api/v1/ask", json={"question": "x" * 1001}).status_code == 422
        assert c.post("/api/v1/ask", json={"question": "valid?", "top_k": 50}).status_code == 422
        assert c.post("/api/v1/ask", json={}).status_code == 422


def test_model_outage_is_503() -> None:
    with client(FakeAsk(LLMUnavailableError("proxy down"))) as c:
        r = c.post("/api/v1/ask", json={"question": "abc"})
    assert r.status_code == 503 and "language models" in r.json()["detail"]


def test_database_outage_is_503() -> None:
    with client(FakeAsk(OperationalError("SELECT", {}, Exception("down")))) as c:
        r = c.post("/api/v1/ask", json={"question": "abc"})
    assert r.status_code == 503 and "knowledge base" in r.json()["detail"]


def test_busy_is_503_and_slots_are_released() -> None:
    gate = threading.Event()

    class Slow(FakeAsk):
        def __call__(self, question: str, groups: list[str], caller_id: str = "dev") -> AskResult:
            gate.wait(5)
            return result()

    rejected: list[tuple[str, list[str], str, str]] = []
    with client(Slow(), ask_max_concurrent=1, ask_queue_timeout_s=0.2) as c:
        c.app.state.tracing.rejected = lambda *a: rejected.append(a)  # observability stage 03
        worker = threading.Thread(target=lambda: c.post("/api/v1/ask", json={"question": "first"}))
        worker.start()
        while c.app.state.ask_slots._value != 0:  # wait until the first request holds the only slot
            pass
        busy = c.post("/api/v1/ask", json={"question": "second"})
        gate.set()
        worker.join()
        after = c.post("/api/v1/ask", json={"question": "third"})
    assert busy.status_code == 503 and "busy" in busy.json()["detail"]
    assert after.status_code == 200  # the slot was released
    assert rejected == [("second", ["all-employees"], "dev", "busy")]  # the 503 shows on the dashboard


def test_slot_released_after_an_error() -> None:
    with client(FakeAsk(LLMUnavailableError("x")), ask_max_concurrent=1) as c:
        for _ in range(3):
            assert c.post("/api/v1/ask", json={"question": "abc"}).status_code == 503


def test_topics_use_the_callers_groups() -> None:
    with client() as c:
        r = c.get("/api/v1/topics", headers={"X-User-Groups": "compliance"})
    assert r.json() == {"documents": ["titles for all-employees,compliance"]}


def test_openapi_documents_examples_and_header() -> None:
    with client() as c:
        spec = c.get("/openapi.json").json()
    op = spec["paths"]["/api/v1/ask"]["post"]
    examples = op["requestBody"]["content"]["application/json"]["examples"]
    assert set(examples) == {"skat", "trading-desk", "out-of-scope"}
    assert any(p["name"] == "x-user-groups" for p in op["parameters"])
