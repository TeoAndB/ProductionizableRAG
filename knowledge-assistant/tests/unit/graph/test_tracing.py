"""Tracing (core stage 06, D31) with the real Langfuse SDK and an in-memory exporter.

No network, no containers.

What is checked is what would leave the laptop: the exported span attributes."""

from __future__ import annotations

import json
import uuid
from typing import Any

import pytest
from opentelemetry.sdk.trace.export import SpanExporter, SpanExportResult
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from sqlalchemy.exc import OperationalError
from test_graph import SAFE, FakeChat, FakeRetrieve, chunk

from rag.common.llm import LLMUnavailableError
from rag.common.settings import Settings
from rag.service.graph import Deps, ask, build_graph
from rag.service.tracing import Tracing, mask

SECRET = "EUR 2.4 million"
VAR = chunk(f"The daily VaR limit for the Nordic power desk is {SECRET}.", "data/raw/risk-limits.md", 2)
VAR.access_groups = ["trading-desk", "compliance"]
VAR.document_title = "Trading Risk Limits"
SKAT = chunk("SKAT phone: call us 72 22 28 94", "data/raw/skat.pdf", 17)
SKAT.access_groups = ["all-employees"]


def settings(**kw: Any) -> Settings:
    base: dict[str, Any] = {
        "postgres_password": "t",
        "litellm_master_key": "t",
        "langfuse_public_key": f"pk-lf-test-{uuid.uuid4().hex}",  # the SDK keeps one client per key
        "langfuse_secret_key": "sk-lf-test",
        "langfuse_host": "http://127.0.0.1:9",  # never used: the exporter is in memory
        "trace_salt": "test-salt",
        "app_env": "dev",
        "git_sha": "abc1234",
    }
    return Settings(**{**base, **kw})


def traced_run(chat: FakeChat, retrieve: FakeRetrieve, exporter: SpanExporter, groups: list[str], **kw: Any):  # noqa: ANN201
    tracing = Tracing.from_settings(settings(**kw), span_exporter=exporter)
    assert tracing.enabled
    graph = build_graph(Deps(chat=chat, retrieve=retrieve, settings=settings(), tracing=tracing))
    result = ask("What is the VaR limit?", groups, graph=graph, tracing=tracing, caller_id="trading")
    tracing.client.flush()
    return result, tracing


def exported(exporter: InMemorySpanExporter) -> dict[str, dict[str, Any]]:
    return {s.name: {"span": s, **dict(s.attributes or {})} for s in exporter.get_finished_spans()}


def all_text(exporter: InMemorySpanExporter) -> str:
    return json.dumps([dict(s.attributes or {}) for s in exporter.get_finished_spans()], default=str)


def var_chat() -> FakeChat:
    return FakeChat(
        guardrail=SAFE,
        grade={"relevant": [1, 2]},
        generate={"answerable": True, "answer": f"The limit is {SECRET} [1]; SKAT: 72 22 28 94 [2]."},
    )


def test_one_trace_with_a_span_per_step_and_model_details() -> None:
    exporter = InMemorySpanExporter()
    result, tracing = traced_run(var_chat(), FakeRetrieve([VAR, SKAT]), exporter, ["trading-desk"])
    spans = exported(exporter)
    assert {"ask", "guardrail", "retrieve", "grade", "generate", "validate_citations"} <= set(spans)
    root = spans["ask"]["span"]
    for name in ("guardrail", "retrieve", "grade", "generate", "validate_citations"):
        s = spans[name]["span"]
        assert s.context.trace_id == root.context.trace_id and s.parent.span_id == root.context.span_id
        assert s.end_time > s.start_time  # latency
    gen = spans["generate.model"]
    assert gen["span"].parent.span_id == spans["generate"]["span"].context.span_id
    assert gen["langfuse.observation.type"] == "generation"
    assert gen["langfuse.observation.model.name"] == "fake/model"
    assert json.loads(gen["langfuse.observation.usage_details"]) == {"input": 10, "output": 5}
    assert json.loads(gen["langfuse.observation.metadata.model_used"]) == "chat-primary"
    # environment and release on every span; trace id returned to the API
    assert all(
        v["langfuse.environment"] == "dev" and v["langfuse.release"] == "abc1234" for v in spans.values()
    )
    assert result.trace_id == format(root.context.trace_id, "032x")
    assert "user.id" in spans["ask"] and spans["ask"]["user.id"] == tracing.user_id("trading")


def test_restricted_text_never_leaves_and_shows_as_marker() -> None:
    exporter = InMemorySpanExporter()
    result, _ = traced_run(var_chat(), FakeRetrieve([VAR, SKAT]), exporter, ["trading-desk"])
    assert SECRET in result.answer  # the caller still gets the answer
    text = all_text(exporter)
    assert SECRET not in text and "2.4 million" not in text
    assert "[restricted: Trading Risk Limits, p.2]" in text  # the chunk, in the grade/generate prompts
    assert "[restricted answer" in text  # generate's reply and the final answer
    assert "72 22 28 94" in text  # public chunk text is kept (useful for debugging)
    root_out = json.loads(exported(exporter)["ask"]["langfuse.observation.output"])
    assert root_out["answer"].startswith("[restricted answer")
    assert root_out["answer_source"] == "documents"


def test_public_only_answer_is_kept() -> None:
    exporter = InMemorySpanExporter()
    chat = FakeChat(
        guardrail=SAFE, grade={"relevant": [1]}, generate={"answerable": True, "answer": "Call [1]."}
    )
    traced_run(chat, FakeRetrieve([SKAT]), exporter, [])
    root_out = json.loads(exported(exporter)["ask"]["langfuse.observation.output"])
    assert root_out["answer"] == "Call [1]."


def test_user_id_is_a_salted_hash_and_tags_hold_groups_and_source() -> None:
    exporter = InMemorySpanExporter()
    _, tracing = traced_run(var_chat(), FakeRetrieve([VAR, SKAT]), exporter, ["trading-desk"])
    root = exported(exporter)["ask"]
    assert root["user.id"] not in ("trading", "dev", "trading-desk", "all-employees")
    assert len(root["user.id"]) == 16
    other = Tracing.from_settings(settings(trace_salt="another-salt"), span_exporter=InMemorySpanExporter())
    assert other.user_id("trading") != tracing.user_id("trading")
    tags = set(root["langfuse.trace.tags"])
    assert {"all-employees", "trading-desk", "source:documents"} <= tags


def test_masking_can_be_switched_off_for_synthetic_debugging() -> None:
    exporter = InMemorySpanExporter()
    traced_run(
        var_chat(), FakeRetrieve([VAR, SKAT]), exporter, ["trading-desk"], trace_restricted_content=True
    )
    assert SECRET in all_text(exporter)


def test_backstop_withholds_excerpts_outside_a_request() -> None:
    assert mask(data={"p": '<excerpt n="1">secret</excerpt>', "q": "fine"}) == {
        "p": "[excerpts withheld]",
        "q": "fine",
    }


@pytest.mark.parametrize("missing", ["langfuse_public_key", "langfuse_secret_key", "trace_salt"])
def test_off_without_keys_or_salt(missing: str) -> None:
    assert not Tracing.from_settings(settings(**{missing: ""})).enabled


def test_disabled_tracing_changes_nothing() -> None:
    graph = build_graph(Deps(chat=var_chat(), retrieve=FakeRetrieve([VAR, SKAT]), settings=settings()))
    r = ask("What is the VaR limit?", ["trading-desk"], graph=graph, tracing=Tracing.disabled())
    assert r.answer_source == "documents" and r.trace_id is None


class Broken(SpanExporter):
    def export(self, spans: Any) -> SpanExportResult:
        raise ConnectionError("langfuse is down")

    def shutdown(self) -> None:
        pass


def test_a_failing_export_never_breaks_ask() -> None:
    result, tracing = traced_run(var_chat(), FakeRetrieve([VAR, SKAT]), Broken(), ["trading-desk"])
    assert result.answer_source == "documents"
    tracing.shutdown()


# ---- observability stage 03: what the dashboard groups by (answer events, levels); no content in either


def spans_named(exporter: InMemorySpanExporter, name: str) -> list[dict[str, Any]]:
    return [{"span": s, **dict(s.attributes or {})} for s in exporter.get_finished_spans() if s.name == name]


def test_each_trace_ends_with_one_answer_event() -> None:
    exporter = InMemorySpanExporter()
    traced_run(var_chat(), FakeRetrieve([VAR, SKAT]), exporter, ["trading-desk"])
    spans = exported(exporter)
    events = [n for n in spans if n.startswith("answer.")]
    assert events == ["answer.documents"]
    event = spans["answer.documents"]
    assert event["langfuse.observation.type"] == "event"
    assert event["span"].parent.span_id == spans["ask"]["span"].context.span_id
    assert event.get("langfuse.observation.level", "DEFAULT") == "DEFAULT"
    assert "langfuse.observation.level" not in spans["ask"]  # a normal answer is not an error


def test_general_answer_event() -> None:
    exporter = InMemorySpanExporter()
    chat = FakeChat(guardrail=SAFE, grade={"relevant": []}, rewrite={"query": "tax"}, general="it depends")
    result, _ = traced_run(chat, FakeRetrieve([SKAT]), exporter, ["all-employees"])
    assert result.answer_source == "general_knowledge"
    assert "answer.general_knowledge" in exported(exporter)


def test_a_failed_citation_check_marks_its_span_warning() -> None:
    exporter = InMemorySpanExporter()
    chat = FakeChat(
        guardrail=SAFE,
        grade={"relevant": [1]},
        generate=[
            {"answerable": True, "answer": "The phone number is 72 22 28 94."},  # no marker: check fails
            {"answerable": True, "answer": "The phone number is 72 22 28 94 [1]."},
        ],
    )
    result, _ = traced_run(chat, FakeRetrieve([SKAT]), exporter, ["all-employees"])
    assert result.answer_source == "documents"
    checks = spans_named(exporter, "validate_citations")
    assert [c.get("langfuse.observation.level") for c in checks] == ["WARNING", None]
    assert checks[0]["langfuse.observation.status_message"] == "citation check failed"


@pytest.mark.parametrize(
    ("error", "outcome"),
    [
        (LLMUnavailableError("all models failed"), "models_unavailable"),
        (OperationalError("SELECT 1", {}, Exception("db down")), "kb_unavailable"),
    ],
)
def test_a_failed_request_is_an_error_trace(error: Exception, outcome: str) -> None:
    exporter = InMemorySpanExporter()
    tracing = Tracing.from_settings(settings(), span_exporter=exporter)
    chat = FakeChat(guardrail=SAFE, grade={"relevant": [1]}, generate=error)
    graph = build_graph(Deps(chat=chat, retrieve=FakeRetrieve([SKAT]), settings=settings(), tracing=tracing))
    with pytest.raises(type(error)):
        ask("What is SKAT's number?", ["all-employees"], graph=graph, tracing=tracing, caller_id="employee")
    tracing.client.flush()
    spans = exported(exporter)
    root, event = spans["ask"], spans[f"answer.{outcome}"]
    assert root["langfuse.observation.level"] == "ERROR"
    assert root["langfuse.observation.status_message"] == outcome
    assert f"error:{outcome}" in set(root["langfuse.trace.tags"])
    assert event["langfuse.observation.level"] == "ERROR"
    assert not [n for n in spans if n.startswith("answer.") and n != f"answer.{outcome}"]


def test_a_busy_rejection_is_traced_without_running_the_graph() -> None:
    exporter = InMemorySpanExporter()
    tracing = Tracing.from_settings(settings(), span_exporter=exporter)
    tracing.rejected("second question", ["all-employees"], "employee")
    tracing.client.flush()
    spans = exported(exporter)
    assert set(spans) == {"ask", "answer.busy"}
    assert spans["ask"]["langfuse.observation.level"] == "ERROR"
    assert spans["answer.busy"]["langfuse.observation.level"] == "ERROR"
    assert spans["ask"]["user.id"] == tracing.user_id("employee")


def test_rejected_is_a_no_op_when_tracing_is_off() -> None:
    Tracing.disabled().rejected("q", ["all-employees"], "employee")
