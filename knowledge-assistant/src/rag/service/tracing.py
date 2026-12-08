"""Langfuse tracing for `/ask` (core-ai-service stage 06, D31). The one home for what leaves the laptop.

One trace per question: a root span `ask`, a child span per graph step, and a generation per model call (alias
asked for, model that answered, tokens, latency). Traces go to Langfuse Cloud EU, so masking happens here,
before anything is handed to the SDK:

- the text of a restricted chunk (any chunk not readable by every employee) becomes
  `[restricted: <title>, p.<n>]` wherever it appears (prompts included), through the client's `mask` hook;
- a model reply whose prompt held restricted text, and a `documents` answer written from restricted chunks,
  are replaced by `[restricted answer: <titles>]` (derived text cannot be found by search-and-replace);
- outside a request (no scope), any payload that still carries `<excerpt` is withheld: fail closed.

`TRACE_RESTRICTED_CONTENT=true` turns masking off, for debugging with synthetic data only. LiteLLM's own
Langfuse callback stays off: it would send prompts without this masking.

Tracing never breaks or slows `/ask`: without keys and salt it is a no-op; spans are exported by a background
thread with a short timeout; every SDK call here is guarded, and a failure is logged, never raised.

For the dashboard (observability stage 03, `_shared/dashboard.md`), each trace also ends with one event
`answer.<outcome>`: the answer source (`documents`, `general_knowledge`, `refused`) or, at level ERROR, why
the request failed with a 503 (`busy`, `models_unavailable`, `kb_unavailable`, `error`). A failed citation
check marks its `validate_citations` span WARNING. Events and levels carry no content.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
from collections.abc import Callable, Iterator, Sequence
from contextlib import AbstractContextManager, contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.exc import OperationalError

from rag.common.llm import ChatResult, LLMUnavailableError
from rag.common.settings import Settings
from rag.service.retrieval import RetrievedChunk, is_restricted

logger = logging.getLogger(__name__)

WITHHELD = "[excerpts withheld]"
ANSWER_EVENT = "answer."  # + outcome; the dashboard groups these events by name


def error_outcome(e: BaseException) -> str:
    """The `answer.<outcome>` of a request that raised (each becomes a 503 in the API, see `ask.py`)."""
    if isinstance(e, LLMUnavailableError):
        return "models_unavailable"
    if isinstance(e, OperationalError):
        return "kb_unavailable"
    return "error"


def chunk_marker(c: RetrievedChunk) -> str:
    pages = f"p.{c.page_start}" if c.page_start == c.page_end else f"pp.{c.page_start}-{c.page_end}"
    return f"[restricted: {c.document_title}, {pages}]"


@dataclass
class _Scope:
    """What one request has seen. Shared by reference with LangGraph's copied contexts."""

    mask_on: bool
    restricted: dict[str, str] = field(default_factory=dict)  # chunk text -> marker
    titles: dict[str, str] = field(default_factory=dict)  # chunk text -> document title
    tainted_steps: set[str] = field(default_factory=set)  # steps whose model saw restricted text

    def add(self, chunks: Sequence[RetrievedChunk]) -> None:
        for c in chunks:
            if is_restricted(c) and c.content.strip():
                self.restricted[c.content] = chunk_marker(c)
                self.titles[c.content] = c.document_title

    def touches(self, text: str) -> list[str]:
        """Titles of the restricted chunks whose text appears in `text`."""
        return sorted({self.titles[t] for t in self.restricted if t in text})

    def scrub(self, text: str) -> str:
        for content, marker in self.restricted.items():
            if content in text:
                text = text.replace(content, marker)
        return text


_scope: ContextVar[_Scope | None] = ContextVar("trace_scope", default=None)
_step: ContextVar[str] = ContextVar("trace_step", default="")


def _walk(data: Any, fn: Callable[[str], str]) -> Any:
    if isinstance(data, str):
        return fn(data)
    if isinstance(data, dict):
        return {k: _walk(v, fn) for k, v in data.items()}
    if isinstance(data, list | tuple):
        return [_walk(v, fn) for v in data]
    return data


def mask(*, data: Any, **_: Any) -> Any:
    """The client's `mask` hook: runs on the caller's thread for every input, output and metadata value."""
    scope = _scope.get()

    def one(text: str) -> str:
        if scope is not None:
            return scope.scrub(text)
        return WITHHELD if "<excerpt" in text else text

    return _walk(data, one)


@contextmanager
def _guarded(factory: Callable[[], AbstractContextManager[Any]], what: str) -> Iterator[Any]:
    """Enter an SDK context manager; on any SDK error, log it and carry on without it (yield None)."""
    try:
        cm = factory()
        value = cm.__enter__()
    except Exception as e:  # noqa: BLE001 - tracing must never break a request
        logger.warning("tracing: %s failed to start: %s", what, e)
        yield None
        return
    try:
        yield value
    except BaseException as e:
        try:
            cm.__exit__(type(e), e, e.__traceback__)
        except Exception as e2:  # noqa: BLE001
            logger.warning("tracing: %s failed to end: %s", what, e2)
        raise
    else:
        try:
            cm.__exit__(None, None, None)
        except Exception as e:  # noqa: BLE001
            logger.warning("tracing: %s failed to end: %s", what, e)


def _update(obs: Any, **kw: Any) -> None:
    if obs is None:
        return
    try:
        obs.update(**kw)
    except Exception as e:  # noqa: BLE001
        logger.warning("tracing: update failed: %s", e)


def _event(parent: Any, outcome: str, level: str = "DEFAULT") -> None:
    if parent is None:
        return
    try:
        parent.create_event(name=ANSWER_EVENT + outcome, level=level)
    except Exception as e:  # noqa: BLE001
        logger.warning("tracing: event failed: %s", e)


def _tag(tags: list[str]) -> None:
    from langfuse import propagate_attributes

    with _guarded(lambda: propagate_attributes(tags=tags), "tags"):
        pass


def _hits(chunks: Sequence[RetrievedChunk]) -> list[dict[str, Any]]:
    return [
        {
            "n": i,
            "chunk_id": str(c.chunk_id),
            "document": c.document_title,
            "pages": f"{c.page_start}-{c.page_end}",
            "restricted": is_restricted(c),
            "score": round(c.score, 5),
        }
        for i, c in enumerate(chunks, 1)
    ]


class RequestTrace:
    """Handle for one `/ask`: its trace id, and `finish()` to record the result on the root span."""

    def __init__(self, root: Any, scope: _Scope | None, groups: list[str]) -> None:
        self._root, self._scope, self._groups = root, scope, groups

    @property
    def trace_id(self) -> str | None:
        return getattr(self._root, "trace_id", None)

    def finish(self, result: Any) -> None:
        if self._root is None:
            return
        answer = result.answer
        scope = self._scope
        if scope is not None and scope.mask_on and result.answer_source == "documents":
            titles = sorted({c.document_title for c in result.citations})
            if "generate" in scope.tainted_steps:
                answer = f"[restricted answer: {', '.join(titles) or 'restricted documents'}]"
        output = {
            "answer": answer,
            "answer_source": result.answer_source,
            "citations": [
                {"n": c.n, "document": c.document_title, "pages": f"{c.page_start}-{c.page_end}"}
                for c in result.citations
            ],
            "model_used": result.model_used,
            "timings_ms": result.timings_ms,
        }
        _update(
            self._root,
            output=output,
            metadata={
                "answer_source": result.answer_source,
                "models": result.models,
                "retrieval_attempts": result.retrieval_attempts,
            },
        )
        _tag([*self._groups, f"source:{result.answer_source}"])
        _event(self._root, result.answer_source)

    def fail(self, outcome: str) -> None:
        """The request ended in a 503: mark the trace ERROR and say why (no content)."""
        if self._root is None:
            return
        _update(self._root, output={"error": outcome}, level="ERROR", status_message=outcome)
        _tag([*self._groups, f"error:{outcome}"])
        _event(self._root, outcome, "ERROR")


class StepTrace:
    """Handle for one graph step: `record()` writes a short, masked summary of what the step did."""

    def __init__(self, span: Any, scope: _Scope | None, name: str) -> None:
        self._span, self._scope, self._name = span, scope, name

    def record(self, state: dict[str, Any], update: dict[str, Any]) -> None:
        scope = self._scope
        if scope is None:
            return
        if self._name == "retrieve":
            scope.add(update.get("chunks", []))  # before anything else can show their text
        if self._span is None:
            return
        inp, out = _summary(self._name, state, update, scope)
        if self._name == "validate_citations" and update.get("citation_error"):
            # The error text is written by the code (marker numbers only), never document content.
            _update(
                self._span, input=inp, output=out, level="WARNING", status_message="citation check failed"
            )
        else:
            _update(self._span, input=inp, output=out)


def _summary(name: str, state: dict[str, Any], update: dict[str, Any], scope: _Scope) -> tuple[Any, Any]:
    if name == "guardrail":
        return {"question": state.get("question")}, {
            "safe": update.get("safe"),
            "reason": update.get("guard_reason"),
        }
    if name == "retrieve":
        return {"query": state.get("query"), "attempt": update.get("attempts")}, {
            "hits": _hits(update.get("chunks", []))
        }
    if name == "grade":
        return {"candidates": len(state.get("chunks", []))}, {"kept": _hits(update.get("graded", []))}
    if name == "rewrite":
        return {"question": state.get("question")}, {"query": update.get("query")}
    if name == "generate":
        draft = update.get("draft")
        answer = getattr(draft, "answer", None)
        if answer and scope.mask_on and "generate" in scope.tainted_steps:
            answer = "[restricted answer]"
        inp = {"excerpts": len(state.get("graded", [])), "retry_reason": state.get("citation_error") or None}
        return inp, {
            "answerable": getattr(draft, "answerable", None),
            "answer": answer,
            "error": update.get("citation_error"),
        }
    if name == "validate_citations":
        cites = update.get("citations") or []
        return None, {
            "ok": update.get("answer_source") == "documents",
            "error": update.get("citation_error") or None,
            "cited": [
                {"n": c.n, "document": c.document_title, "pages": f"{c.page_start}-{c.page_end}"}
                for c in cites
            ],
        }
    if name == "answer_general":
        return {"question": state.get("question")}, {"answer": update.get("answer")}
    if name == "refuse":
        return {"reason": state.get("guard_reason")}, {"answer_source": "refused"}
    return None, None


class Tracing:
    """The service's tracer. `Tracing.disabled()` does nothing; `from_settings()` decides from `.env`."""

    def __init__(self, client: Any = None, salt: bytes = b"", mask_on: bool = True) -> None:
        self._client, self._salt, self._mask_on = client, salt, mask_on

    @classmethod
    def disabled(cls) -> Tracing:
        return cls()

    @classmethod
    def from_settings(cls, s: Settings, span_exporter: Any = None) -> Tracing:
        missing = [
            name
            for name, value in [
                ("LANGFUSE_PUBLIC_KEY", s.langfuse_public_key),
                ("LANGFUSE_SECRET_KEY", s.langfuse_secret_key.get_secret_value()),
                ("TRACE_SALT", s.trace_salt.get_secret_value()),
            ]
            if not value.strip()
        ]
        if missing:
            logger.info("tracing off: %s not set", ", ".join(missing))
            return cls.disabled()
        mask_on = not s.trace_restricted_content
        if not mask_on:
            logger.warning("tracing: TRACE_RESTRICTED_CONTENT=true, restricted text is NOT masked")
        try:
            from langfuse import Langfuse
            from opentelemetry.sdk.trace import TracerProvider

            client = Langfuse(
                public_key=s.langfuse_public_key,
                secret_key=s.langfuse_secret_key.get_secret_value(),
                host=s.langfuse_host,
                timeout=s.langfuse_timeout_s,
                environment=s.app_env,
                release=s.git_sha,
                mask=mask if mask_on else None,
                tracer_provider=TracerProvider(),  # our own: no global OpenTelemetry state
                span_exporter=span_exporter,  # tests pass an in-memory exporter
            )
        except Exception as e:  # noqa: BLE001
            logger.warning("tracing off: the Langfuse client failed to start: %s", e)
            return cls.disabled()
        logger.info("tracing on: %s (environment=%s, release=%s)", s.langfuse_host, s.app_env, s.git_sha)
        return cls(client, s.trace_salt.get_secret_value().encode(), mask_on)

    @property
    def enabled(self) -> bool:
        return self._client is not None

    @property
    def client(self) -> Any:
        return self._client

    def user_id(self, caller_id: str) -> str:
        """A stable pseudonym: counts users without naming them (HMAC-SHA256 with TRACE_SALT)."""
        return hmac.new(self._salt, caller_id.encode(), hashlib.sha256).hexdigest()[:16]

    @contextmanager
    def request(self, question: str, groups: list[str], caller_id: str) -> Iterator[RequestTrace]:
        if self._client is None:
            yield RequestTrace(None, None, groups)
            return
        from langfuse import propagate_attributes

        scope = _Scope(mask_on=self._mask_on)
        token = _scope.set(scope)
        client = self._client
        try:
            with (
                _guarded(
                    lambda: client.start_as_current_observation(
                        name="ask", as_type="span", input={"question": question, "groups": groups}
                    ),
                    "trace",
                ) as root,
                _guarded(
                    lambda: propagate_attributes(
                        user_id=self.user_id(caller_id), tags=groups, trace_name="ask"
                    ),
                    "trace attributes",
                ),
            ):
                trace = RequestTrace(root, scope, groups)
                try:
                    yield trace
                except Exception as e:
                    trace.fail(error_outcome(e))
                    raise
        finally:
            _scope.reset(token)

    def rejected(self, question: str, groups: list[str], caller_id: str, outcome: str = "busy") -> None:
        """A question turned away before the graph ran (no free answer slot): a trace with just the error."""
        if self._client is None:
            return
        with self.request(question, groups, caller_id) as trace:
            trace.fail(outcome)

    @contextmanager
    def step(self, name: str) -> Iterator[StepTrace]:
        scope = _scope.get()
        if self._client is None or scope is None:
            yield StepTrace(None, None, name)
            return
        token = _step.set(name)
        client = self._client
        try:
            with _guarded(
                lambda: client.start_as_current_observation(name=name, as_type="span"), f"step {name}"
            ) as span:
                yield StepTrace(span, scope, name)
        finally:
            _step.reset(token)

    def wrap_chat(self, chat: Callable[..., ChatResult]) -> Callable[..., ChatResult]:
        """The chat function, recording one generation per call when a request is being traced."""
        if self._client is None:
            return chat
        client = self._client

        def traced(messages: Sequence[dict[str, str]], alias: str = "chat-primary", **kw: Any) -> ChatResult:
            scope = _scope.get()
            if scope is None:
                return chat(messages, alias=alias, **kw)
            step = _step.get() or "model"
            seen = scope.touches("\n".join(m.get("content", "") for m in messages))
            if seen:
                scope.tainted_steps.add(step)
            params = {k: v for k, v in kw.items() if k in ("max_tokens", "temperature", "json_mode")}
            with _guarded(
                lambda: client.start_as_current_observation(
                    name=f"{step}.model",
                    as_type="generation",
                    model=alias,
                    input=list(messages),
                    model_parameters=params,
                ),
                f"generation {step}",
            ) as gen:
                res = chat(messages, alias=alias, **kw)
                text = res.text
                if seen and scope.mask_on:
                    text = f"[restricted answer: {', '.join(seen)}]"
                _update(
                    gen,
                    output=text,
                    model=res.model_name or res.model_used,
                    usage_details={"input": res.prompt_tokens, "output": res.completion_tokens},
                    metadata={
                        "alias_requested": res.requested,
                        "model_used": res.model_used,
                        "fallbacks": res.fallbacks,
                        "latency_ms": res.latency_ms,
                    },
                )
                return res

        return traced

    def shutdown(self) -> None:
        """Send what is buffered (bounded by the export timeout). Called when the app stops."""
        if self._client is None:
            return
        try:
            self._client.shutdown()
        except Exception as e:  # noqa: BLE001
            logger.warning("tracing: shutdown failed: %s", e)
