"""Ingestion stage 02 check: the live database matches `_shared/db-schema.md`.

Run from knowledge-assistant/:  .venv/bin/python _tools/check_schema.py
Parses the column and index tables of db-schema.md (the contract stays the one source), then compares:
tables, columns, types, NOT NULL, the generated tsvector column, vector dim, indexes (name, method, opclass),
and the SQLAlchemy models in rag.common.db. Writes pipelines/ingestion/stages/02_schema/output/check.md.
"""

from __future__ import annotations

import re
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import psycopg  # noqa: E402

from rag.common.db import Base  # noqa: E402
from rag.common.settings import get_settings  # noqa: E402

CONTRACT = ROOT / "_shared/db-schema.md"
OUT = ROOT / "pipelines/ingestion/stages/02_schema/output/check.md"
TYPE_MAP = {"timestamptz": "timestamp with time zone"}
TICK = re.compile(r"`([^`]+)`")


def parse_contract() -> tuple[dict[str, dict[str, dict]], list[dict]]:
    """Return ({table: {column: {type, not_null}}}, [index rows]) from the markdown tables."""
    tables: dict[str, dict[str, dict]] = {}
    indexes: list[dict] = []
    section = None
    for line in CONTRACT.read_text().splitlines():
        h = re.match(r"^## (.+)$", line)
        if h:
            m = TICK.fullmatch(h.group(1).strip())
            section = m.group(1) if m else h.group(1).strip()
            continue
        if not line.startswith("| `"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if section == "Indexes":
            name, on, kind = TICK.findall(cells[0])[0], TICK.findall(cells[1])[0], cells[2]
            indexes.append({"name": name, "on": on, "kind": kind})
        elif section in ("documents", "chunks", "ingestion_runs"):
            col = TICK.findall(cells[0])[0]
            typ = TICK.findall(cells[1])[0]
            spec = cells[1].lower()
            tables.setdefault(section, {})[col] = {
                "type": TYPE_MAP.get(typ, typ),
                "not_null": "not null" in spec or " pk" in spec,
            }
    return tables, indexes


def main() -> int:
    s = get_settings()
    contract, contract_idx = parse_contract()
    results: list[tuple[str, bool, str]] = []

    with psycopg.connect(s.psycopg_dsn, connect_timeout=10) as conn:
        live: dict[str, dict[str, dict]] = {}
        rows = conn.execute(
            """
            SELECT c.relname, a.attname, format_type(a.atttypid, a.atttypmod), a.attnotnull, a.attgenerated
            FROM pg_attribute a JOIN pg_class c ON c.oid = a.attrelid
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public' AND c.relkind = 'r' AND a.attnum > 0 AND NOT a.attisdropped
            """
        ).fetchall()
        for rel, col, typ, notnull, gen in rows:
            live.setdefault(rel, {})[col] = {"type": typ, "not_null": notnull, "generated": gen}
        idx_rows = conn.execute(
            "SELECT indexname, tablename, indexdef FROM pg_indexes WHERE schemaname = 'public'"
        ).fetchall()
        live_idx = {name: (tbl, d.lower()) for name, tbl, d in idx_rows}

    # tables and columns
    for table, cols in contract.items():
        if table not in live:
            results.append((f"table {table}", False, "missing"))
            continue
        problems = []
        for col, spec in cols.items():
            got = live[table].get(col)
            if got is None:
                problems.append(f"{col} missing")
                continue
            if got["type"] != spec["type"]:
                problems.append(f"{col} type {got['type']} != {spec['type']}")
            if spec["not_null"] and not got["not_null"]:
                problems.append(f"{col} nullable, contract says not null")
        extra = set(live[table]) - set(cols)
        if extra:
            problems.append(f"columns not in contract: {sorted(extra)}")
        results.append((f"table {table}: {len(cols)} columns", not problems, "; ".join(problems) or "match"))

    # generated tsvector + vector dim
    tsv = live.get("chunks", {}).get("content_tsv", {})
    results.append(
        (
            "content_tsv is GENERATED STORED",
            tsv.get("generated") == "s",
            f"attgenerated={tsv.get('generated')!r}",
        )
    )
    emb = live.get("chunks", {}).get("embedding", {})
    results.append(("embedding dim = 768", emb.get("type") == "vector(768)", str(emb.get("type"))))

    # indexes
    for ix in contract_idx:
        got = live_idx.get(ix["name"])
        if not got:
            results.append((f"index {ix['name']}", False, "missing"))
            continue
        tbl, d = got
        table, col = ix["on"].split(".")
        kind = ix["kind"].lower()
        method = next(m for m in ("hnsw", "gin", "btree") if m in kind)
        ok = tbl == table and f"using {method}" in d and col in d
        if "vector_cosine_ops" in kind:
            ok = ok and "vector_cosine_ops" in d
        results.append((f"index {ix['name']}", ok, d))
    for name in ("documents_sha256_key", "chunks_document_id_chunk_index_key"):
        results.append((f"unique {name}", name in live_idx, live_idx.get(name, ("", "missing"))[1]))

    # SQLAlchemy models mirror the DB
    problems = []
    for table in contract:
        model = Base.metadata.tables.get(table)
        if model is None:
            problems.append(f"no model for {table}")
            continue
        mcols, lcols = set(model.columns.keys()), set(live.get(table, {}))
        if mcols != lcols:
            problems.append(f"{table}: model-only {sorted(mcols - lcols)}, db-only {sorted(lcols - mcols)}")
    results.append(("SQLAlchemy models match DB", not problems, "; ".join(problems) or "3 tables match"))

    failed = [n for n, ok, _ in results if not ok]
    verdict = "pass" if not failed else f"fail: {', '.join(failed)}"
    lines = [
        verdict,
        "",
        f"# 02_schema - check ({datetime.now(UTC):%Y-%m-%d %H:%M} UTC)",
        "",
        "Command: `.venv/bin/python _tools/check_schema.py` (contract parsed from `_shared/db-schema.md`)",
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
