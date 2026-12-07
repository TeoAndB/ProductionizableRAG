"""Embed chunks and load them into Postgres, idempotently (ingestion stage 05).

Per document, in one transaction: upsert `documents` by `sha256` (the id survives re-runs), delete that
document's chunks, insert the new ones. Embedding happens before the transaction so it stays short.
One `ingestion_runs` row per call records what happened.
"""

from __future__ import annotations

import json
import logging
import time
from collections import OrderedDict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import delete, insert, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from rag.common.db import Chunk, Document, IngestionRun, get_engine
from rag.common.embeddings import embed_documents, embedding_model_label
from rag.common.schemas import ChunkRecord

logger = logging.getLogger(__name__)


def read_chunks(path: Path) -> OrderedDict[str, list[ChunkRecord]]:
    docs: OrderedDict[str, list[ChunkRecord]] = OrderedDict()
    with path.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                r = ChunkRecord(**json.loads(line))
                docs.setdefault(r.doc_sha256, []).append(r)
    return docs


def _upsert_document(conn: Any, first: ChunkRecord) -> Any:
    values = {
        "source_path": first.source_path,
        "title": first.title,
        "source_type": first.source_type,
        "department": first.department,
        "access_groups": first.access_groups,
        "sha256": first.doc_sha256,
        "language": first.language,
        "is_synthetic": first.is_synthetic,
    }
    insert = pg_insert(Document).values(**values)
    upsert = insert.on_conflict_do_update(
        index_elements=[Document.sha256],
        set_={k: insert.excluded[k] for k in values if k != "sha256"} | {"ingested_at": datetime.now(UTC)},
    ).returning(Document.id)
    return conn.execute(upsert).scalar_one()


def load_chunks(path: Path) -> dict[str, Any]:
    t0 = time.perf_counter()
    docs = read_chunks(path)
    engine = get_engine()
    model = embedding_model_label()
    with engine.begin() as conn:
        run_id = conn.execute(
            insert(IngestionRun)
            .values(
                started_at=datetime.now(UTC), status="running", embedding_model=model, docs_seen=len(docs)
            )
            .returning(IngestionRun.id)
        ).scalar_one()

    docs_loaded = chunks_loaded = 0
    embed_s = 0.0
    try:
        for records in docs.values():
            records.sort(key=lambda r: r.chunk_index)
            te = time.perf_counter()
            vectors = embed_documents([r.content for r in records])
            embed_s += time.perf_counter() - te
            with engine.begin() as conn:  # one transaction per document
                doc_id = _upsert_document(conn, records[0])
                conn.execute(delete(Chunk).where(Chunk.document_id == doc_id))
                conn.execute(
                    insert(Chunk),
                    [
                        {
                            "document_id": doc_id,
                            "chunk_index": r.chunk_index,
                            "page_start": r.page_start,
                            "page_end": r.page_end,
                            "content": r.content,
                            "token_count": r.token_count,
                            "embedding": v,
                            "access_groups": r.access_groups,
                            "metadata_": r.metadata,
                        }
                        for r, v in zip(records, vectors, strict=True)
                    ],
                )
            docs_loaded += 1
            chunks_loaded += len(records)
            logger.info("loaded %s (%d chunks)", records[0].source_path, len(records))
        status = "succeeded"
    except Exception:
        status = "failed"
        raise
    finally:
        with engine.begin() as conn:
            conn.execute(
                update(IngestionRun)
                .where(IngestionRun.id == run_id)
                .values(
                    finished_at=datetime.now(UTC),
                    docs_loaded=docs_loaded,
                    chunks_loaded=chunks_loaded,
                    status=status,
                )
            )

    return {
        "run_id": run_id,
        "status": status,
        "docs_seen": len(docs),
        "docs_loaded": docs_loaded,
        "chunks_loaded": chunks_loaded,
        "embedding_model": model,
        "embed_seconds": round(embed_s, 2),
        "total_seconds": round(time.perf_counter() - t0, 2),
    }
