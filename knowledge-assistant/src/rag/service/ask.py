"""`POST /ask` and `GET /topics` (core-ai-service stage 05). Graph: stage 04; `answer_source`: D27."""

from __future__ import annotations

import logging
import uuid
from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Body, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.exc import OperationalError

from rag.common.llm import LLMUnavailableError
from rag.service.auth import get_caller_groups, get_caller_id
from rag.service.graph import AskResult, Citation
from rag.service.graph.state import AnswerSource

logger = logging.getLogger(__name__)

router = APIRouter(tags=["ask"])

AskFn = Callable[[str, list[str], str], AskResult]  # question, groups, caller id
TopicsFn = Callable[[list[str]], list[str]]


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=3, max_length=1000, description="The question, in plain language.")


class AskResponse(BaseModel):
    answer: str
    answer_source: AnswerSource = Field(
        description="`documents`: from internal documents you may read, with citations. "
        "`general_knowledge`: nothing relevant was found among them; the answer starts with a label "
        "saying so and has no citations. `refused`: an unsafe request."
    )
    citations: list[Citation] = Field(description="Empty unless `answer_source` is `documents`.")
    model_used: str | None = Field(description="Model alias that wrote the answer (shows a fallback).")
    timings_ms: dict[str, float] = Field(description="Milliseconds per step, and `total`.")
    trace_id: str = Field(description="The Langfuse trace of this answer (a random id when tracing is off).")


class TopicsResponse(BaseModel):
    documents: list[str] = Field(description="Titles of the documents you may read.")


EXAMPLES = {
    "skat": {
        "summary": "SKAT tax question (any caller)",
        "value": {"question": "What tax rate applies to share income in 2027, and up to what amount?"},
    },
    "trading-desk": {
        "summary": "Trading desk limit: try with X-User-Groups = trading-desk, then without it",
        "value": {"question": "What is the daily VaR limit for the Nordic power desk?"},
    },
    "out-of-scope": {
        "summary": "Out of scope: a labelled general-knowledge answer",
        "value": {"question": "What's the weather in Copenhagen tomorrow?"},
    },
}


@router.post(
    "/ask",
    response_model=AskResponse,
    responses={
        401: {"description": "Not logged in (outside dev)"},
        503: {"description": "Models or knowledge base unavailable, or too many questions at once"},
    },
)
def ask_question(
    request: Request,
    body: Annotated[AskRequest, Body(openapi_examples=EXAMPLES)],
    groups: Annotated[list[str], Depends(get_caller_groups)],
    caller_id: Annotated[str, Depends(get_caller_id)],
) -> AskResponse:
    """Answer from the internal documents your groups may read, with citations; otherwise a labelled
    general-knowledge answer (D27). Runs in a worker thread; the graph makes 3-5 model calls."""
    state = request.app.state
    if not state.ask_slots.acquire(timeout=state.settings.ask_queue_timeout_s):
        state.tracing.rejected(body.question, groups, caller_id, "busy")  # counted on the dashboard
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "busy: too many questions, try again")
    try:
        result: AskResult = state.ask_fn(body.question, groups, caller_id)
    except LLMUnavailableError as e:
        logger.warning("ask failed, models unavailable: %s", e)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "the language models are unavailable") from e
    except OperationalError as e:
        logger.warning("ask failed, database unavailable: %s", e)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "the knowledge base is unavailable") from e
    finally:
        state.ask_slots.release()
    return AskResponse(
        answer=result.answer,
        answer_source=result.answer_source,
        citations=result.citations,
        model_used=result.model_used,
        timings_ms=result.timings_ms,
        trace_id=result.trace_id or uuid.uuid4().hex,
    )


@router.get("/topics", response_model=TopicsResponse)
def topics(request: Request, groups: Annotated[list[str], Depends(get_caller_groups)]) -> TopicsResponse:
    """The document titles your groups may read, so you know what to ask about."""
    try:
        return TopicsResponse(documents=request.app.state.topics_fn(groups))
    except OperationalError as e:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "the knowledge base is unavailable") from e
