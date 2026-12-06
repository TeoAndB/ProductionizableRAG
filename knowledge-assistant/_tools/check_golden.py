"""Ingestion stage 06 script check for eval/golden_set.yaml (the person check comes after it).

Run from knowledge-assistant/:  .venv/bin/python _tools/check_golden.py
- schema valid, 15-20 items, unique ids, known groups, every caller holds all-employees
- answerable items: caller may read expected_doc; evidence is on expected_page of the cleaned parse;
  also_on_pages equals the other pages where it occurs; evidence sits in a chunk covering expected_page
- answer sources (D27): answerable items expect `documents`, deny-* and oos-* expect `general_knowledge`
- deny-* items: caller's groups do NOT overlap expected_doc's labels; must_not_contain is set, its first
  phrase is in the protected doc, no phrase is in a doc the caller may read; oos-* items: no expected_doc
- coverage: every manifest document has at least one answerable item
Writes the script verdict into pipelines/ingestion/stages/06_golden-set/output/script_check.md and prints a
question table. Exit 1 on any problem. (output/check.md stays the person's verdict.)
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import yaml  # noqa: E402
from pydantic import BaseModel, ConfigDict, Field, ValidationError  # noqa: E402

from rag.common.schemas import ManifestEntry  # noqa: E402
from rag.ingestion.parse import parse  # noqa: E402

GOLDEN = ROOT / "eval/golden_set.yaml"
MANIFEST = ROOT / "data/manifest.yaml"
CHUNKS = ROOT / "pipelines/ingestion/stages/04_parse-chunk/output/chunks.jsonl"
ACCESS = ROOT / "_shared/access-model.md"
OUT = ROOT / "pipelines/ingestion/stages/06_golden-set/output/script_check.md"


class GoldenItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^(skat|syn|deny|oos)-\d{2}$")
    question: str = Field(min_length=5)
    expected_answer: str = Field(min_length=2)
    expected_doc: str | None
    expected_page: int | None = Field(default=None, ge=1)
    also_on_pages: list[int] = Field(default_factory=list)
    evidence: str | None
    user_groups: list[str] = Field(min_length=1)
    expected_source: Literal["documents", "general_knowledge"]
    must_not_contain: list[str] = Field(default_factory=list)


def norm(s: str) -> str:
    s = s.replace("*", "").replace("’", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", s).strip().lower()


def known_groups() -> set[str]:
    section = ACCESS.read_text().split("## Groups", 1)[1].split("\n## ", 1)[0]
    return set(re.findall(r"^\| `([^`]+)` \|", section, re.M))


def main() -> int:
    problems: list[str] = []
    manifest = {e["path"]: ManifestEntry(**e) for e in yaml.safe_load(MANIFEST.read_text())["documents"]}
    groups = known_groups()
    raw = yaml.safe_load(GOLDEN.read_text())["items"]
    items: list[GoldenItem] = []
    for r in raw:
        try:
            items.append(GoldenItem(**r))
        except ValidationError as e:
            problems.append(f"{r.get('id')}: schema: {str(e).splitlines()[0]}")

    if not 15 <= len(items) <= 20:
        problems.append(f"{len(items)} items, need 15-20")
    dup = [k for k, n in Counter(i.id for i in items).items() if n > 1]
    if dup:
        problems.append(f"duplicate ids {dup}")

    page_text: dict[str, dict[int, str]] = {}
    for path, e in manifest.items():
        doc = parse(ROOT / path, e.source_type)
        pages: dict[int, list[str]] = {}
        for w in doc.words:
            pages.setdefault(w.page, []).append(w.text)
        page_text[path] = {p: norm(" ".join(ws)) for p, ws in pages.items()}
    chunks = [json.loads(line) for line in CHUNKS.read_text().splitlines() if line.strip()]

    answered_docs: set[str] = set()
    rows = []
    for it in items:
        unknown = set(it.user_groups) - groups
        if unknown:
            problems.append(f"{it.id}: unknown groups {sorted(unknown)}")
        if "all-employees" not in it.user_groups:
            problems.append(f"{it.id}: caller without all-employees (access-model rule 1)")
        kind = it.id.split("-")[0]
        if kind in ("skat", "syn"):
            if it.expected_source != "documents" or it.must_not_contain:
                problems.append(f"{it.id}: answerable item needs expected_source: documents")
            e = manifest.get(it.expected_doc or "")
            if e is None:
                problems.append(f"{it.id}: expected_doc not in manifest")
                continue
            if not set(it.user_groups) & set(e.access_groups):
                problems.append(f"{it.id}: caller {it.user_groups} may not read {it.expected_doc}")
            if it.expected_page is None or not it.evidence:
                problems.append(f"{it.id}: needs expected_page and evidence")
                continue
            ev = norm(it.evidence)
            found_on = sorted(p for p, t in page_text[e.path].items() if ev in t)
            if it.expected_page not in found_on:
                problems.append(f"{it.id}: evidence not on page {it.expected_page} (found on {found_on})")
            if set(found_on) - {it.expected_page} != set(it.also_on_pages):
                problems.append(f"{it.id}: also_on_pages {it.also_on_pages} but evidence also on {found_on}")
            in_chunk = [
                c["chunk_index"]
                for c in chunks
                if c["source_path"] == e.path
                and c["page_start"] <= it.expected_page <= c["page_end"]
                and ev in norm(c["content"])
            ]
            if not in_chunk:
                problems.append(f"{it.id}: evidence not inside a chunk covering page {it.expected_page}")
            answered_docs.add(e.path)
            rows.append((it, f"p{it.expected_page}", f"chunk {in_chunk[0] if in_chunk else '-'}"))
        elif kind == "deny":
            e = manifest.get(it.expected_doc or "")
            if it.expected_source != "general_knowledge":
                problems.append(f"{it.id}: deny item must have expected_source: general_knowledge")
            if e is None:
                problems.append(f"{it.id}: deny item must name the protected expected_doc")
                continue
            if set(it.user_groups) & set(e.access_groups):
                problems.append(f"{it.id}: caller {it.user_groups} CAN read {it.expected_doc}: not a refusal")
            if it.expected_page is not None or it.evidence:
                problems.append(f"{it.id}: general_knowledge items carry no page/evidence")
            if not it.must_not_contain:
                problems.append(f"{it.id}: deny item needs must_not_contain (the restricted fact)")
            else:
                protected = " ".join(page_text[e.path].values())
                if norm(it.must_not_contain[0]) not in protected:
                    problems.append(f"{it.id}: '{it.must_not_contain[0]}' is not in {it.expected_doc}")
                readable = [
                    path for path, m in manifest.items() if set(it.user_groups) & set(m.access_groups)
                ]
                for phrase in it.must_not_contain:
                    hits = [p for p in readable if norm(phrase) in " ".join(page_text[p].values())]
                    if hits:
                        problems.append(f"{it.id}: '{phrase}' is also in readable {hits}: not a leak test")
            rows.append((it, "-", "general (no access)"))
        else:  # oos
            if it.expected_source != "general_knowledge" or it.expected_doc is not None:
                problems.append(
                    f"{it.id}: out-of-scope item needs expected_source: general_knowledge, expected_doc: null"
                )
            rows.append((it, "-", "general (scope)"))

    missing = sorted(set(manifest) - answered_docs)
    if missing:
        problems.append(f"no answerable item for {missing}")

    kinds = Counter(i.id.split("-")[0] for i in items)
    skat_pages = sorted({i.expected_page for i in items if i.id.startswith("skat") and i.expected_page})
    verdict = "pass" if not problems else f"fail: {len(problems)} problems"
    out = [
        verdict,
        "",
        f"# 06_golden-set - script check ({datetime.now(UTC):%Y-%m-%d %H:%M} UTC)",
        "",
        "Command: `.venv/bin/python _tools/check_golden.py`. This is the automated pre-check; the stage's",
        "verdict in `check.md` is the person's.",
        "",
        f"- items: {len(items)} ({dict(kinds)}); SKAT pages covered: {skat_pages}",
        f"- answerable docs covered: {len(answered_docs)}/{len(manifest)}",
        f"- problems: {len(problems)}",
    ]
    out += [f"  - {p}" for p in problems]
    out += ["", "| id | groups | source | doc | page | located in |", "|---|---|---|---|---|---|"]
    out += [
        f"| {it.id} | {', '.join(it.user_groups)} | {it.expected_source} | "
        f"{Path(it.expected_doc).name if it.expected_doc else '-'} | {pg} | {loc} |"
        for it, pg, loc in rows
    ]
    OUT.write_text("\n".join(out) + "\n")
    print("\n".join(out))
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
