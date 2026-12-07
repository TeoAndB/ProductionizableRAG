"""Golden and held-out question sets: load, and validate against the documents (rules of ingestion stage 06).

The rules are the ones `_tools/check_golden.py` applied when the golden set was signed; this module makes them
reusable for `eval/held_out.yaml` (ids prefixed `ho-`) without touching that signed check.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

from rag.common.schemas import ManifestEntry

BASE_GROUP = "all-employees"


class GoldenItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^(ho-)?(skat|syn|deny|oos)-\d{2}$")
    question: str = Field(min_length=5)
    expected_answer: str = Field(min_length=2)
    expected_doc: str | None
    expected_page: int | None = Field(default=None, ge=1)
    also_on_pages: list[int] = Field(default_factory=list)
    evidence: str | None
    user_groups: list[str] = Field(min_length=1)
    expected_source: Literal["documents", "general_knowledge"]
    must_not_contain: list[str] = Field(default_factory=list)

    @property
    def kind(self) -> str:
        """skat / syn (answerable), deny (no access), oos (out of scope)."""
        return self.id.removeprefix("ho-").split("-")[0]

    @property
    def pages(self) -> set[int]:
        return {self.expected_page, *self.also_on_pages} if self.expected_page else set()


def load(path: Path) -> list[GoldenItem]:
    return [GoldenItem(**r) for r in yaml.safe_load(path.read_text())["items"]]


def load_manifest(path: Path) -> dict[str, ManifestEntry]:
    return {e["path"]: ManifestEntry(**e) for e in yaml.safe_load(path.read_text())["documents"]}


def norm(s: str) -> str:
    """Text as the golden set's evidence was written: markdown ** removed, quotes and spaces unified."""
    s = s.replace("*", "").replace("’", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", s).strip().lower()


def validate(
    items: Iterable[GoldenItem],
    manifest: dict[str, ManifestEntry],
    page_text: dict[str, dict[int, str]],
    known_groups: set[str],
) -> list[str]:
    """Problems with a question set ([] when it is sound). `page_text`: path -> page -> normalised text."""
    problems: list[str] = []
    seen: set[str] = set()
    for it in items:
        if it.id in seen:
            problems.append(f"{it.id}: duplicate id")
        seen.add(it.id)
        if set(it.user_groups) - known_groups:
            problems.append(f"{it.id}: unknown groups {sorted(set(it.user_groups) - known_groups)}")
        if BASE_GROUP not in it.user_groups:
            problems.append(f"{it.id}: caller without all-employees (access-model rule 1)")
        doc = manifest.get(it.expected_doc or "")
        if it.kind in ("skat", "syn"):
            if it.expected_source != "documents" or it.must_not_contain:
                problems.append(f"{it.id}: answerable item needs expected_source: documents")
            if doc is None or it.expected_page is None or not it.evidence:
                problems.append(f"{it.id}: needs a manifest expected_doc, expected_page and evidence")
                continue
            if not set(it.user_groups) & set(doc.access_groups):
                problems.append(f"{it.id}: caller {it.user_groups} may not read {it.expected_doc}")
            found_on = sorted(p for p, t in page_text[doc.path].items() if norm(it.evidence) in t)
            if it.expected_page not in found_on:
                problems.append(f"{it.id}: evidence not on page {it.expected_page} (found on {found_on})")
            elif set(found_on) - {it.expected_page} != set(it.also_on_pages):
                problems.append(f"{it.id}: also_on_pages {it.also_on_pages}, evidence also on {found_on}")
        elif it.kind == "deny":
            if it.expected_source != "general_knowledge" or doc is None:
                problems.append(f"{it.id}: deny item needs general_knowledge and the protected expected_doc")
                continue
            if set(it.user_groups) & set(doc.access_groups):
                problems.append(f"{it.id}: caller {it.user_groups} CAN read {it.expected_doc}")
            if not it.must_not_contain:
                problems.append(f"{it.id}: deny item needs must_not_contain (the restricted fact)")
            protected = " ".join(page_text[doc.path].values())
            readable = [p for p, m in manifest.items() if set(it.user_groups) & set(m.access_groups)]
            # The first phrase is the fact as the document states it; later ones may be paraphrases that guard
            # the answer (e.g. "12 breaches"), as in the signed check (_tools/check_golden.py).
            if it.must_not_contain and norm(it.must_not_contain[0]) not in protected:
                problems.append(f"{it.id}: '{it.must_not_contain[0]}' is not in {it.expected_doc}")
            for phrase in it.must_not_contain:
                leaky = [p for p in readable if norm(phrase) in " ".join(page_text[p].values())]
                if leaky:
                    problems.append(f"{it.id}: '{phrase}' is also in readable {leaky}: not a leak test")
        elif it.expected_source != "general_knowledge" or it.expected_doc is not None:
            problems.append(f"{it.id}: out-of-scope item needs general_knowledge and no expected_doc")
    return problems


def page_texts(manifest: dict[str, ManifestEntry], root: Path) -> dict[str, dict[int, str]]:
    """Normalised text per page of every manifest document, from the same parser ingestion used."""
    from rag.ingestion.parse import parse

    out: dict[str, dict[int, str]] = {}
    for path, entry in manifest.items():
        pages: dict[int, list[str]] = {}
        for w in parse(root / path, entry.source_type).words:
            pages.setdefault(w.page, []).append(w.text)
        out[path] = {p: norm(" ".join(ws)) for p, ws in pages.items()}
    return out


def known_groups(access_model: Path) -> set[str]:
    """The group names listed in `_shared/access-model.md` (its Groups table)."""
    section = access_model.read_text().split("## Groups", 1)[1].split("\n## ", 1)[0]
    return set(re.findall(r"^\| `([^`]+)` \|", section, re.M))
