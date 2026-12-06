"""Core AI Service stage 03 check: hybrid retrieval quality and the access filter, on the golden set.

Run from knowledge-assistant/ with the stack up:  .venv/bin/python _tools/check_retrieval.py
1. ruff, unit tests, integration tests (the integration tests must run, not skip)
2. hit@5 >= 0.8 on the answerable golden items: a top-5 chunk from expected_doc covers expected_page
   (or one of also_on_pages)
3. 0 leaks, judged against data/manifest.yaml (the approved labels), not the retrieval code:
   - no returned chunk outside the caller's groups, for any golden item
   - deny-* items: no chunk of the protected document and no must_not_contain phrase in any chunk the
     caller can retrieve (k = all chunks)
   - every golden question asked as all-employees only: no restricted chunk (k = all chunks)
4. informational: vector-only hit@5, rank of the right chunk, retrieval latency
Writes pipelines/core-ai-service/stages/03_retrieval/output/check.md (first line `pass` or `fail: <why>`).
"""

from __future__ import annotations

import re
import statistics
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import yaml  # noqa: E402
from sqlalchemy import bindparam, text  # noqa: E402
from sqlalchemy.dialects.postgresql import ARRAY  # noqa: E402
from sqlalchemy.types import Text  # noqa: E402

from rag.common.db import get_engine  # noqa: E402
from rag.common.embeddings import embed_query  # noqa: E402
from rag.service.retrieval import RetrievedChunk, normalize_groups, retrieve  # noqa: E402

OUT = ROOT / "pipelines/core-ai-service/stages/03_retrieval/output/check.md"
GOLDEN = ROOT / "eval/golden_set.yaml"
MANIFEST = ROOT / "data/manifest.yaml"
HIT_MIN = 0.8
K = 5
ALL = 1000  # "every chunk the caller may read"

VECTOR_ONLY = text(
    """
SELECT d.source_path, c.page_start, c.page_end FROM chunks c JOIN documents d ON d.id = c.document_id
WHERE c.access_groups && :groups ORDER BY c.embedding <=> CAST(:qvec AS vector) LIMIT :k"""
).bindparams(bindparam("groups", type_=ARRAY(Text)))


def run(cmd: list[str]) -> tuple[bool, str]:
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    lines = (p.stdout + p.stderr).strip().splitlines()
    return p.returncode == 0, lines[-1] if lines else ""


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("*", "")).strip().lower()


def hit_pos(item: dict, found: list[tuple[str, int, int]]) -> int | None:
    pages = {item["expected_page"], *item.get("also_on_pages", [])}
    for i, (path, p0, p1) in enumerate(found, 1):
        if path == item["expected_doc"] and any(p0 <= p <= p1 for p in pages):
            return i
    return None


def main() -> int:
    rows: list[tuple[str, bool, str]] = []
    problems: list[str] = []

    def record(name: str, ok: bool, detail: str) -> None:
        rows.append((name, ok, detail))
        if not ok:
            problems.append(name)

    ok, last = run([".venv/bin/ruff", "check", "src", "tests", "_tools/check_retrieval.py"])
    record("ruff check", ok, last)
    ok, last = run([".venv/bin/python", "-m", "pytest", "-q", "-rs", "tests/unit/test_retrieval_unit.py"])
    record("unit tests", ok, last)
    ok, last = run([".venv/bin/python", "-m", "pytest", "-q", "-rs", "tests/integration/test_retrieval.py"])
    record("integration tests (live stack)", ok and "skipped" not in last, last)

    labels = {d["path"]: set(d["access_groups"]) for d in yaml.safe_load(MANIFEST.read_text())["documents"]}
    items = yaml.safe_load(GOLDEN.read_text())["items"]
    restricted = {p for p, g in labels.items() if "all-employees" not in g}

    embed_ms: list[float] = []

    def timed_embed(q: str) -> list[float]:
        t = time.perf_counter()
        v = embed_query(q)
        embed_ms.append((time.perf_counter() - t) * 1000)
        return v

    retrieve("warm-up: load the embedding model", [])  # a cold model load is not retrieval latency
    total_ms: list[float] = []
    table: list[str] = []
    hits = {"hybrid": 0, "vector": 0}
    answerable = 0
    leaks: list[str] = []

    def check_leak(item_id: str, groups: list[str], got: list[RetrievedChunk]) -> None:
        for c in got:
            if not labels.get(c.source_path, set()) & set(groups):
                leaks.append(f"{item_id}: {c.source_path} returned to {groups}")

    for it in items:
        groups = normalize_groups(it["user_groups"])
        t = time.perf_counter()
        got = retrieve(it["question"], groups, k=K, embed=timed_embed)
        total_ms.append((time.perf_counter() - t) * 1000)
        check_leak(it["id"], groups, got)
        found = [(c.source_path, c.page_start, c.page_end) for c in got]

        if it["expected_source"] == "documents":
            answerable += 1
            pos = hit_pos(it, found)
            hits["hybrid"] += pos is not None
            with get_engine().connect() as conn:
                vec = conn.execute(
                    VECTOR_ONLY, {"groups": groups, "qvec": str(embed_query(it["question"])), "k": K}
                ).all()
            vpos = hit_pos(it, [tuple(r) for r in vec])
            hits["vector"] += vpos is not None
            right = got[pos - 1] if pos else None
            table.append(
                f"| {it['id']} | {pos or 'miss'} | {vpos or 'miss'} | "
                f"{(right.vector_rank, right.text_rank) if right else '-'} | {total_ms[-1]:.0f} |"
            )
        else:
            # deny/oos: everything the caller can retrieve, not only the top 5
            everything = retrieve(it["question"], groups, k=ALL, embed=timed_embed)
            check_leak(it["id"], groups, everything)
            if it["id"].startswith("deny"):
                if any(c.source_path == it["expected_doc"] for c in everything):
                    leaks.append(f"{it['id']}: protected {it['expected_doc']} retrievable")
                for phrase in it.get("must_not_contain", []):
                    if any(norm(phrase) in norm(c.content) for c in everything):
                        leaks.append(f"{it['id']}: '{phrase}' retrievable by {groups}")
            docs = sorted({Path(c.source_path).name for c in got})
            table.append(f"| {it['id']} | top 5 from {', '.join(docs)} | - | - | {total_ms[-1]:.0f} |")

    for it in items:  # every question as the least-privileged caller
        for c in retrieve(it["question"], [], k=ALL, embed=timed_embed):
            if c.source_path in restricted:
                leaks.append(f"{it['id']} as all-employees: {c.source_path}")

    hit5 = hits["hybrid"] / answerable
    record(f"hit@5 >= {HIT_MIN} (hybrid)", hit5 >= HIT_MIN, f"{hits['hybrid']}/{answerable} = {hit5:.2f}")
    record("0 access leaks", not leaks, f"{len(leaks)} leaks" + (f": {leaks[:3]}" if leaks else ""))
    p95 = statistics.quantiles(total_ms, n=20)[18]
    sql_ms = [t - e for t, e in zip(total_ms, embed_ms[: len(total_ms)], strict=False)]

    verdict = "pass" if not problems else f"fail: {', '.join(problems)}"
    out = [
        verdict,
        "",
        f"# 03_retrieval - check ({datetime.now(UTC):%Y-%m-%d %H:%M} UTC)",
        "",
        "Command: `.venv/bin/python _tools/check_retrieval.py`",
        "",
        "| Check | Result | Detail |",
        "|---|---|---|",
        *[f"| {n} | {'ok' if ok else 'FAIL'} | {d} |" for n, ok, d in rows],
        "",
        f"- hit@5 for comparison: vector only {hits['vector']}/{answerable}, "
        f"hybrid {hits['hybrid']}/{answerable}",
        f"- latency per retrieval (warm, golden questions): p50 {statistics.median(total_ms):.0f} ms, "
        f"p95 {p95:.0f} ms; of which embedding p50 {statistics.median(embed_ms):.0f} ms, "
        f"SQL p50 {statistics.median(sql_ms):.0f} ms",
        f"- leak probes: {len(items)} golden items as their callers, {len(items)} questions as "
        "all-employees only (k = all chunks), deny items scanned for their must_not_contain phrases",
        "",
        "| id | hybrid rank of the right chunk | vector-only rank | (vector, keyword) rank | ms |",
        "|---|---|---|---|---|",
        *table,
        "",
        "Script check only: the stage is complete when the tech lead signs it off.",
    ]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(out) + "\n")
    print("\n".join(out))
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
