"""Retrieval against the live stack (Postgres + LiteLLM embeddings). Skipped when the stack is not running.

Run from knowledge-assistant/ with the containers up: `.venv/bin/python -m pytest -m integration -q`.
Marked `integration` (stage 07): the default `pytest` run leaves them out and touches no container; with
`-m integration` they fail, not skip, when the stack is down, so a green run always means they ran.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from sqlalchemy import text

from rag.common.db import get_engine
from rag.service.retrieval import retrieve

ROOT = Path(__file__).resolve().parents[2]


pytestmark = pytest.mark.integration


@pytest.fixture(scope="module", autouse=True)
def stack_up() -> None:
    """Fail every test here, with one clear reason, when Postgres with loaded chunks is not reachable."""
    try:
        with get_engine().connect() as c:
            n = c.execute(text("SELECT count(*) FROM chunks")).scalar_one()
    except Exception as e:  # noqa: BLE001
        pytest.fail(f"the stack is not reachable (start it with docker compose): {type(e).__name__}", False)
    if n == 0:
        pytest.fail("Postgres is up but holds no chunks: run the ingestion pipeline", False)


@pytest.fixture(scope="module")
def doc_groups() -> dict[str, set[str]]:
    with get_engine().connect() as c:
        return {r.source_path: set(r.access_groups) for r in c.execute(text("SELECT * FROM documents"))}


@pytest.fixture(scope="module")
def restricted_paths(doc_groups: dict[str, set[str]]) -> set[str]:
    return {p for p, g in doc_groups.items() if "all-employees" not in g}


def _questions() -> list[str]:
    items = yaml.safe_load((ROOT / "eval/golden_set.yaml").read_text())["items"]
    return [i["question"] for i in items]


def test_all_employees_never_sees_a_restricted_chunk(restricted_paths: set[str]) -> None:
    assert restricted_paths, "expected restricted documents in the demo data"
    for q in _questions():
        got = {c.source_path for c in retrieve(q, [], k=20)}
        assert not got & restricted_paths, q


def test_group_unlocks_its_document() -> None:
    q = "What is the daily VaR limit for the Nordic power desk?"
    with_group = [c.source_path for c in retrieve(q, ["trading-desk"])]
    without = [c.source_path for c in retrieve(q, [])]
    assert with_group[0].endswith("trading-desk-limits.md")
    assert not any(p.endswith("trading-desk-limits.md") for p in without)


def test_information_barrier_between_desk_and_committee() -> None:
    """D18: trading-desk and investment-committee cannot read each other's documents."""
    memo = retrieve("Skarvik Offshore Wind expected IRR", ["trading-desk"], k=20)
    limits = retrieve("Nordic power desk daily VaR limit", ["investment-committee"], k=20)
    assert not any("investment-committee-memo" in c.source_path for c in memo)
    assert not any("trading-desk-limits" in c.source_path for c in limits)


def test_unknown_group_grants_nothing_extra(restricted_paths: set[str]) -> None:
    got = {c.source_path for c in retrieve("VaR limit IRR compliance breaches", ["admin", "*"], k=20)}
    assert not got & restricted_paths


def test_results_are_ranked_and_bounded() -> None:
    out = retrieve("By what date do Danish banks have to report my share purchases to SKAT?", [], k=3)
    assert len(out) == 3
    assert [c.score for c in out] == sorted((c.score for c in out), reverse=True)
    assert all(c.vector_rank or c.text_rank for c in out)


def test_hostile_and_empty_word_questions_are_safe() -> None:
    for q in ["'; DROP TABLE chunks; --", "the and of", "!!! ??? |&", "box 67 & field 312 | 'x'"]:
        assert len(retrieve(q, [])) > 0
    with get_engine().connect() as c:
        assert c.execute(text("SELECT count(*) FROM chunks")).scalar_one() > 0


def test_exact_words_are_found_by_the_keyword_side() -> None:
    """The phone-number chunk (page 17) ranks low by vectors; the keyword side lifts it into the top 5."""
    out = retrieve("What phone number can I call SKAT on with other questions about shares?", [])
    page17 = [c for c in out if c.page_start <= 17 <= c.page_end]
    assert page17, "page 17 chunk missing from the top 5"
    assert page17[0].text_rank is not None and page17[0].text_rank <= 2
    assert page17[0].vector_rank is None or page17[0].vector_rank > 5
