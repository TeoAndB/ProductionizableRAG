"""Retrieval rules that need no database: group normalization, input checks, and the Python access guard."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import pytest

from rag.common.settings import Settings
from rag.service import retrieval
from rag.service.retrieval import AccessViolationError, normalize_groups, retrieve


@pytest.fixture(autouse=True)
def _settings(monkeypatch: pytest.MonkeyPatch) -> None:
    s = Settings(postgres_password="test", litellm_master_key="test")
    monkeypatch.setattr(retrieval, "get_settings", lambda: s)


def test_every_caller_holds_all_employees() -> None:
    assert normalize_groups(None) == ["all-employees"]
    assert normalize_groups([]) == ["all-employees"]
    assert normalize_groups(["trading-desk"]) == ["all-employees", "trading-desk"]


def test_groups_are_trimmed_lowercased_and_deduped() -> None:
    assert normalize_groups([" Trading-Desk", "trading-desk", "", "  ", "COMPLIANCE"]) == [
        "all-employees",
        "compliance",
        "trading-desk",
    ]


def test_empty_question_is_rejected() -> None:
    with pytest.raises(ValueError):
        retrieve("   ", ["all-employees"], engine=object(), embed=lambda q: [0.0])  # type: ignore[arg-type]


class _Result:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self._rows = rows

    def mappings(self) -> _Result:
        return self

    def all(self) -> list[dict[str, Any]]:
        return self._rows


class _FakeEngine:
    """Returns the given rows for the retrieval query, as if the database had returned them."""

    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self.rows = rows
        self.params: dict[str, Any] = {}

    @contextmanager
    def begin(self) -> Iterator[Any]:
        engine = self

        class Conn:
            def execute(self, stmt: Any, params: dict[str, Any] | None = None) -> _Result:
                if params:
                    engine.params = params
                return _Result(engine.rows)

        yield Conn()


def _row(groups: list[str]) -> dict[str, Any]:
    return {
        "chunk_id": uuid.uuid4(),
        "document_title": "Doc",
        "source_path": "data/raw/doc.md",
        "page_start": 1,
        "page_end": 1,
        "content": "text",
        "access_groups": groups,
        "score": 0.03,
        "vector_rank": 1,
        "text_rank": None,
    }


def test_rows_inside_the_callers_groups_are_returned() -> None:
    engine = _FakeEngine([_row(["all-employees"]), _row(["trading-desk", "compliance"])])
    out = retrieve("q", ["trading-desk"], engine=engine, embed=lambda q: [0.5, 0.25])  # type: ignore[arg-type]
    assert len(out) == 2
    assert engine.params["groups"] == ["all-employees", "trading-desk"]
    assert engine.params["qvec"] == "[0.5,0.25]"
    assert engine.params["k"] == 5


def test_a_row_outside_the_callers_groups_raises() -> None:
    """Second line of defence: if the SQL filter ever broke, nothing restricted would reach the model."""
    engine = _FakeEngine([_row(["all-employees"]), _row(["compliance"])])
    with pytest.raises(AccessViolationError):
        retrieve("q", None, engine=engine, embed=lambda q: [0.1])  # type: ignore[arg-type]
