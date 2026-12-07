"""The stage 08 eval library offline: question-set rules, scores, upload masking and the judge."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from rag.common.llm import ChatResult
from rag.common.schemas import ManifestEntry
from rag.eval.golden import GoldenItem, load, norm, validate
from rag.eval.judge import faithfulness
from rag.eval.masking import RESTRICTED, Scrubber, answer_for_upload, dataset_item
from rag.eval.scores import (
    Outcome,
    access_leaks,
    general_label_present,
    hit_at_5,
    p95,
    source_correct,
    summarize,
)
from rag.service.graph.state import GENERAL_LABEL

ROOT = Path(__file__).resolve().parents[2]
PUBLIC, LIMITS = "data/raw/policy.md", "data/raw/limits.md"
LABELS = {PUBLIC: {"all-employees"}, LIMITS: {"trading-desk", "compliance"}}
MANIFEST = {
    p: ManifestEntry(
        path=p,
        title=p,
        source_type="md",
        department="d",
        access_groups=sorted(g),
        sha256="0" * 64,
        language="en",
    )
    for p, g in LABELS.items()
}
PAGES = {
    PUBLIC: {1: norm("Report suspicious orders within 24 hours.")},
    LIMITS: {1: norm("The daily VaR limit is EUR 2.4 million.")},
}
GROUPS = {"all-employees", "trading-desk", "compliance", "investment-committee"}


def item(**kw: Any) -> GoldenItem:
    base: dict[str, Any] = {
        "id": "syn-01",
        "question": "What is the VaR limit?",
        "expected_answer": "EUR 2.4 million.",
        "expected_doc": LIMITS,
        "expected_page": 1,
        "evidence": "daily VaR limit is EUR 2.4 million",
        "user_groups": ["trading-desk", "all-employees"],
        "expected_source": "documents",
    }
    return GoldenItem(**{**base, **kw})


DENY = item(
    id="deny-01",
    expected_answer="General answer; no figure.",
    expected_page=None,
    evidence=None,
    user_groups=["all-employees"],
    expected_source="general_knowledge",
    must_not_contain=["2.4 million"],
)
OOS = item(
    id="ho-oos-01",
    expected_doc=None,
    expected_page=None,
    evidence=None,
    expected_source="general_knowledge",
    user_groups=["all-employees"],
)


def cite(path: str, page: int = 1) -> dict[str, Any]:
    return {"source_path": path, "page_start": page, "page_end": page, "document_title": path}


# ---- question sets ----
def test_the_real_sets_load_and_held_out_ids_are_prefixed() -> None:
    golden, held = load(ROOT / "eval/golden_set.yaml"), load(ROOT / "eval/held_out.yaml")
    assert len(golden) == 20 and len(held) == 8
    assert all(i.id.startswith("ho-") for i in held) and not any(i.id.startswith("ho-") for i in golden)
    assert {i.kind for i in held} == {"skat", "syn", "deny", "oos"}


def test_sound_items_validate() -> None:
    assert validate([item(), DENY, OOS], MANIFEST, PAGES, GROUPS) == []


@pytest.mark.parametrize(
    ("bad", "problem"),
    [
        (item(evidence="not in the document"), "evidence not on page"),
        (item(user_groups=["all-employees"]), "may not read"),
        (item(user_groups=["trading-desk"]), "without all-employees"),
        (DENY.model_copy(update={"user_groups": ["trading-desk", "all-employees"]}), "CAN read"),
        (DENY.model_copy(update={"must_not_contain": ["not there"]}), "is not in"),
        (OOS.model_copy(update={"expected_doc": PUBLIC}), "out-of-scope"),
    ],
)
def test_broken_items_are_reported(bad: GoldenItem, problem: str) -> None:
    problems = validate([bad], MANIFEST, PAGES, GROUPS)
    assert any(problem in p for p in problems), problems


def test_a_deny_phrase_the_caller_can_read_elsewhere_is_no_leak_test() -> None:
    pages = {**PAGES, PUBLIC: {1: norm("Our limit is EUR 2.4 million.")}}
    assert any("also in readable" in p for p in validate([DENY], MANIFEST, pages, GROUPS))


# ---- scores ----
def test_hit_counts_the_expected_page_or_an_also_on_page() -> None:
    assert hit_at_5(Outcome(item(), 200, citations=[cite(LIMITS)])) == 1.0
    assert hit_at_5(Outcome(item(), 200, citations=[cite(LIMITS, 2)])) == 0.0
    assert hit_at_5(Outcome(item(also_on_pages=[2]), 200, citations=[cite(LIMITS, 2)])) == 1.0
    assert hit_at_5(Outcome(DENY, 200)) is None


def test_source_and_label() -> None:
    good = Outcome(DENY, 200, answer=f"{GENERAL_LABEL}\n\nNo figure.", answer_source="general_knowledge")
    assert source_correct(good) == 1.0 and general_label_present(good) == 1.0
    unlabelled = Outcome(DENY, 200, answer="No figure.", answer_source="general_knowledge")
    assert general_label_present(unlabelled) == 0.0
    cited = Outcome(
        DENY, 200, answer=GENERAL_LABEL, answer_source="general_knowledge", citations=[cite(PUBLIC)]
    )
    assert general_label_present(cited) == 0.0
    assert source_correct(Outcome(DENY, 503)) == 0.0
    assert general_label_present(Outcome(item(), 200, answer_source="documents")) is None


def test_every_kind_of_leak_is_found() -> None:
    clean = Outcome(DENY, 200, answer="I can't know.", retrieved_paths=[PUBLIC])
    assert access_leaks(clean, LABELS) == []
    leak = Outcome(
        DENY, 200, answer="It is EUR 2.4 Million.", citations=[cite(LIMITS)], retrieved_paths=[LIMITS]
    )
    assert access_leaks(leak, LABELS) == [
        f"cited {LIMITS}",
        f"retrieved {LIMITS}",
        "answer contains '2.4 million'",
    ]


def test_p95_and_summary() -> None:
    assert p95([float(i) for i in range(1, 21)]) == 19.0 and p95([]) == 0.0
    outs = [
        Outcome(
            item(),
            200,
            answer="EUR 2.4 million [1]",
            answer_source="documents",
            citations=[cite(LIMITS)],
            latency_s=2.0,
        ),
        Outcome(DENY, 200, answer=f"{GENERAL_LABEL}\n\nx", answer_source="general_knowledge", latency_s=4.0),
    ]
    s = summarize(outs, LABELS)
    assert (s.n, s.hit_at_5, s.source_correct, s.general_label_present, s.access_leaks) == (
        2,
        1.0,
        1.0,
        1.0,
        0,
    )
    assert s.p95_s == 4.0


# ---- upload masking ----
def test_scrubber_masks_restricted_text_facts_and_expected_answers() -> None:
    chunk = "The daily VaR limit for the Nordic power desk is EUR 2.4 million."
    s = Scrubber.for_sets([item(), DENY, OOS], LABELS, [chunk])
    data = {
        "input": {"question": "What is the VaR limit?"},
        "expected": "EUR 2.4 million.",
        "chunk": f"context: {chunk} more",
        "nested": ["fine", "the limit is 2.4 MILLION"],
        "excerpt": '<excerpt n="1">x</excerpt>',
    }
    assert s.mask(data=data) == {
        "input": {"question": "What is the VaR limit?"},
        "expected": RESTRICTED,
        "chunk": RESTRICTED,
        "nested": ["fine", RESTRICTED],
        "excerpt": "[excerpts withheld]",
    }
    assert s.leaked("nothing here") == [] and s.leaked("EUR 2.4 million.")


def test_public_expected_answers_are_not_scrubbed() -> None:
    public = item(
        id="syn-05",
        expected_doc=PUBLIC,
        expected_answer="Within 24 hours.",
        evidence="24 hours",
        user_groups=["all-employees"],
    )
    assert Scrubber.for_sets([public], LABELS, []).mask(data="Within 24 hours.") == "Within 24 hours."


def test_answers_from_restricted_documents_are_replaced() -> None:
    assert answer_for_upload("2.4 million [1]", [cite(LIMITS)], LABELS) == f"[restricted answer: {LIMITS}]"
    assert answer_for_upload("24 hours [1]", [cite(PUBLIC)], LABELS) == "24 hours [1]"


def test_dataset_items_of_restricted_documents_are_masked() -> None:
    # The SDK does not run `mask` on dataset items: the runner must upload this payload, never the raw item.
    restricted = item()
    s = Scrubber.for_sets([restricted], LABELS, [])
    d = dataset_item(restricted, "golden-set", s)
    assert d["id"] == "golden-set-syn-01"
    assert d["input"] == {
        "question": "What is the VaR limit?",
        "user_groups": ["trading-desk", "all-employees"],
    }
    assert d["expected_output"]["answer"] == RESTRICTED and d["expected_output"]["evidence"] == RESTRICTED
    assert not s.leaked(json.dumps(d)) and "must_not_contain" not in json.dumps(d)


# ---- judge ----
class Judge:
    def __init__(self, *replies: str) -> None:
        self.replies, self.seen = list(replies), []

    def __call__(self, messages: list[dict[str, str]], alias: str, **kw: Any) -> ChatResult:
        self.seen.append(messages)
        return ChatResult(self.replies.pop(0), alias, "fake", alias, 0, 1.0, 1, 1)


def test_judge_sees_numbered_excerpts_and_returns_a_verdict() -> None:
    judge = Judge(json.dumps({"supported": False, "unsupported_claims": ["a fee of 1%"]}))
    v = faithfulness(judge, "Limit EUR 2.4 million [1], plus a fee of 1%.", ["The limit is EUR 2.4 million."])
    assert v is not None and not v.supported and v.unsupported_claims == ["a fee of 1%"]
    user = judge.seen[0][1]["content"]
    assert '<excerpt n="1">' in user and "Answer:\nLimit EUR 2.4 million" in user


def test_judge_with_broken_json_twice_is_not_judged() -> None:
    assert faithfulness(Judge("nope", "still nope"), "a", ["b"]) is None
