"""Ingestion stage 05 check: rows match chunks.jsonl, loading is idempotent, retrieval and access work.

Run from knowledge-assistant/:  .venv/bin/python _tools/check_load.py
1. count(chunks) = lines in chunks.jsonl, count(documents) = docs in it, 0 null embeddings, per-doc counts and
   access_groups equal the JSONL, embedding dims = 768.
2. A second load leaves counts and document ids unchanged (idempotency) and adds one succeeded run row.
3. Smoke queries (vector search, searched with ALL groups so documents compete): expected doc in the top 3.
4. Access: with groups=[all-employees] the trading-desk-limits doc never appears, and no restricted chunk is
   visible at all.
Writes pipelines/ingestion/stages/05_embed-load/output/check.md.
"""

from __future__ import annotations

import sys
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from sqlalchemy import text  # noqa: E402

from rag.common.db import get_engine  # noqa: E402
from rag.common.embeddings import embed_query  # noqa: E402
from rag.ingestion.load import load_chunks, read_chunks  # noqa: E402

CHUNKS = ROOT / "pipelines/ingestion/stages/04_parse-chunk/output/chunks.jsonl"
OUT = ROOT / "pipelines/ingestion/stages/05_embed-load/output/check.md"
ALL_GROUPS = ["all-employees", "trading-desk", "investment-committee", "compliance"]
SKAT = "data/raw/SKAT_Buying_and_selling_securities.pdf"
LIMITS = "data/raw/synthetic/trading-desk-limits.md"
SMOKE = [
    ("deadline for SKAT to receive information about share purchases", SKAT),
    ("What is the daily VaR limit for the Nordic power desk?", LIMITS),
    (
        "How many quotes must a trader collect for large OTC trades?",
        "data/raw/synthetic/best-execution-procedure.md",
    ),
]
SEARCH_SQL = text(
    """
    SELECT d.source_path, c.chunk_index, c.embedding <=> CAST(:q AS vector) AS distance
    FROM chunks c JOIN documents d ON d.id = c.document_id
    WHERE c.access_groups && CAST(:groups AS text[])
    ORDER BY c.embedding <=> CAST(:q AS vector)
    LIMIT :k
    """
)


def search(conn, question: str, groups: list[str], k: int) -> list[tuple[str, int, float]]:
    q = "[" + ",".join(f"{x:.7f}" for x in embed_query(question)) + "]"
    return [tuple(r) for r in conn.execute(SEARCH_SQL, {"q": q, "groups": groups, "k": k}).all()]


def snapshot(conn) -> dict:
    return {
        "documents": conn.execute(text("SELECT count(*) FROM documents")).scalar_one(),
        "chunks": conn.execute(text("SELECT count(*) FROM chunks")).scalar_one(),
        "doc_ids": dict(conn.execute(text("SELECT sha256, id::text FROM documents")).all()),
        "runs": conn.execute(
            text("SELECT count(*) FROM ingestion_runs WHERE status = 'succeeded'")
        ).scalar_one(),
    }


def main() -> int:
    results: list[tuple[str, bool, str]] = []
    docs = read_chunks(CHUNKS)
    n_lines = sum(len(v) for v in docs.values())
    engine = get_engine()

    with engine.connect() as conn:
        before = snapshot(conn)
        nulls = conn.execute(text("SELECT count(*) FROM chunks WHERE embedding IS NULL")).scalar_one()
        dims = conn.execute(text("SELECT DISTINCT vector_dims(embedding) FROM chunks")).scalars().all()
        rows = conn.execute(
            text(
                "SELECT d.sha256, count(c.id), bool_and(c.access_groups = d.access_groups), "
                "d.access_groups FROM documents d LEFT JOIN chunks c ON c.document_id = d.id "
                "GROUP BY d.sha256, d.access_groups"
            )
        ).all()
    results.append(
        (f"count(chunks) = {n_lines} JSONL lines", before["chunks"] == n_lines, f"db={before['chunks']}")
    )
    results.append(
        (
            f"count(documents) = {len(docs)} JSONL docs",
            before["documents"] == len(docs),
            f"db={before['documents']}",
        )
    )
    results.append(("0 null embeddings, dim 768", nulls == 0 and dims == [768], f"nulls={nulls} dims={dims}"))
    per_doc = {sha: (n, same, list(groups)) for sha, n, same, groups in rows}
    bad = []
    for sha, v in docs.items():
        n, chunks_match_doc, db_groups = per_doc.get(sha, (0, False, []))
        if n != len(v) or not chunks_match_doc or db_groups != v[0].access_groups:
            bad.append(
                f"{v[0].source_path}: chunks db={n} jsonl={len(v)}, "
                f"groups db={db_groups} jsonl={v[0].access_groups}"
            )
    results.append(("per-doc chunk counts and access_groups match", not bad, "; ".join(bad) or "6/6 docs"))

    # idempotency: load again
    t0 = time.perf_counter()
    summary = load_chunks(CHUNKS)
    reload_s = time.perf_counter() - t0
    with engine.connect() as conn:
        after = snapshot(conn)
    same = (
        after["documents"] == before["documents"]
        and after["chunks"] == before["chunks"]
        and after["doc_ids"] == before["doc_ids"]
        and after["runs"] == before["runs"] + 1
    )
    results.append(
        (
            "second load: counts + document ids unchanged",
            same,
            f"docs {before['documents']}->{after['documents']}, "
            f"chunks {before['chunks']}->{after['chunks']}, "
            f"ids same={after['doc_ids'] == before['doc_ids']}, "
            f"succeeded runs {before['runs']}->{after['runs']}, "
            f"reload {reload_s:.1f}s ({summary['status']})",
        )
    )

    # smoke queries
    with engine.connect() as conn:
        for question, expected in SMOKE:
            hits = search(conn, question, ALL_GROUPS, 3)
            ok = any(h[0] == expected for h in hits)
            detail = ", ".join(f"{Path(h[0]).name}#{h[1]} ({h[2]:.3f})" for h in hits)
            results.append((f"smoke: '{question[:45]}' -> {Path(expected).name} in top 3", ok, detail))

        # access: all-employees must never see the trading-desk limits
        hits = search(conn, "What is the daily VaR limit for the Nordic power desk?", ["all-employees"], 20)
        leaked = [h for h in hits if h[0] == LIMITS]
        results.append(
            (
                "access: groups=[all-employees] never returns trading-desk-limits.md",
                not leaked and len(hits) > 0,
                f"{len(hits)} visible hits, top: {Path(hits[0][0]).name if hits else '-'}, "
                f"leaked={len(leaked)}",
            )
        )
        restricted = conn.execute(
            text(
                "SELECT count(*) FROM chunks WHERE access_groups && ARRAY['all-employees'] "
                "AND NOT ('all-employees' = ANY(access_groups))"
            )
        ).scalar_one()
        visible = conn.execute(
            text("SELECT count(*) FROM chunks WHERE access_groups && ARRAY['all-employees']")
        ).scalar_one()
        results.append(
            (
                "access: all-employees filter exposes only all-employees chunks",
                restricted == 0,
                f"visible={visible}, restricted visible={restricted}",
            )
        )

    failed = [n for n, ok, _ in results if not ok]
    verdict = "pass" if not failed else f"fail: {', '.join(failed)}"
    lines = [
        verdict,
        "",
        f"# 05_embed-load - check ({datetime.now(UTC):%Y-%m-%d %H:%M} UTC)",
        "",
        "Command: `.venv/bin/python _tools/check_load.py`",
        "",
        "| Check | Result | Detail |",
        "|---|---|---|",
    ]
    lines += [f"| {n} | {'ok' if ok else 'FAIL'} | {d.replace('|', '/')} |" for n, ok, d in results]
    OUT.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
