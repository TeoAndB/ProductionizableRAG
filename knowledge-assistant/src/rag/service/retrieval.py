"""Hybrid retrieval with the access filter (core-ai-service stage 03).

One SQL statement: a vector top-N and a full-text top-N, each filtered with `access_groups && :groups` inside
its own sub-query (so a restricted chunk never enters ranking), fused with Reciprocal Rank Fusion.
Rules: `_shared/db-schema.md` (access filter), `_shared/access-model.md` (groups).
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable, Sequence
from uuid import UUID

from pydantic import BaseModel, Field
from sqlalchemy import bindparam, text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.engine import Engine
from sqlalchemy.types import Text

from rag.common.db import get_engine
from rag.common.embeddings import embed_query
from rag.common.settings import get_settings

logger = logging.getLogger(__name__)

BASE_GROUP = "all-employees"


class AccessViolationError(RuntimeError):
    """A chunk outside the caller's groups came back. The SQL filter should make this impossible."""


class RetrievedChunk(BaseModel):
    chunk_id: UUID
    document_title: str
    source_path: str
    page_start: int
    page_end: int
    content: str
    score: float  # RRF score, higher is better
    vector_rank: int | None  # 1-based rank in the vector top-N, None if not there
    text_rank: int | None  # 1-based rank in the full-text top-N, None if not there
    # The chunk's labels. Empty (unknown) counts as restricted, so tracing masks it (fail closed).
    access_groups: list[str] = Field(default_factory=list)


def is_restricted(chunk: RetrievedChunk) -> bool:
    """True unless every employee may read the chunk. Tracing masks restricted text (D31)."""
    return set(chunk.access_groups) != {BASE_GROUP}


def normalize_groups(groups: Iterable[str] | None) -> list[str]:
    """Trim, lowercase, dedupe; every caller holds `all-employees` (access-model rule 1)."""
    out = {g.strip().lower() for g in (groups or []) if g and g.strip()}
    out.add(BASE_GROUP)
    return sorted(out)


# Keyword side: IDF-weighted word match (BM25's idea without the term-frequency and length terms).
# Postgres' ts_rank has no notion of how rare a word is, so in a corpus where every chunk says "share" it
# ranks the wrong chunks; weighting each matched word by ln(1 + N / chunks containing it) fixes that.
# Word counts come from ts_stat over all chunks: fine at this size; a large corpus needs a lexeme-stats table
# refreshed by ingestion. Counts over all chunks affect ranking only, never which chunks a caller can see.
# Words: the question's stemmed lexemes ('english' stems; 'simple' keeps them as they are).
_HYBRID_SQL = text(
    """
WITH words AS (
    SELECT DISTINCT w FROM unnest(tsvector_to_array(to_tsvector('english', :question))) AS w
),
q AS (
    SELECT to_tsquery('simple', string_agg(quote_literal(w), ' | ')) AS tsq FROM words
),
idf AS (
    SELECT words.w, to_tsquery('simple', quote_literal(words.w)) AS wq,
           ln(1 + (SELECT count(*) FROM chunks)::float / s.ndoc) AS idf
    FROM words JOIN ts_stat('SELECT content_tsv FROM chunks') AS s ON s.word = words.w
),
vec AS (  -- inner ORDER BY + LIMIT lets the HNSW index serve it; rank afterwards
    SELECT id, row_number() OVER (ORDER BY dist, id) AS rnk
    FROM (
        SELECT c.id, c.embedding <=> CAST(:qvec AS vector) AS dist
        FROM chunks c
        WHERE c.access_groups && :groups
        ORDER BY dist
        LIMIT :n
    ) v
),
fts AS (
    SELECT id, row_number() OVER (ORDER BY score DESC, id) AS rnk
    FROM (
        SELECT c.id, sum(idf.idf) AS score
        FROM chunks c
        CROSS JOIN q
        JOIN idf ON c.content_tsv @@ idf.wq
        WHERE c.access_groups && :groups AND c.content_tsv @@ q.tsq
        GROUP BY c.id
        ORDER BY score DESC, c.id
        LIMIT :n
    ) t
),
fused AS (
    SELECT coalesce(vec.id, fts.id) AS id,
           coalesce(1.0 / (:rrf_k + vec.rnk), 0) + coalesce(1.0 / (:rrf_k + fts.rnk), 0) AS score,
           vec.rnk AS vector_rank,
           fts.rnk AS text_rank
    FROM vec FULL OUTER JOIN fts ON vec.id = fts.id
)
SELECT c.id AS chunk_id, d.title AS document_title, d.source_path, c.page_start, c.page_end, c.content,
       c.access_groups, f.score, f.vector_rank, f.text_rank
FROM fused f
JOIN chunks c ON c.id = f.id
JOIN documents d ON d.id = c.document_id
ORDER BY f.score DESC, f.vector_rank NULLS LAST
LIMIT :k
"""
).bindparams(bindparam("groups", type_=ARRAY(Text)))


def _vector_literal(vec: Sequence[float]) -> str:
    return "[" + ",".join(repr(float(x)) for x in vec) + "]"


def retrieve(
    question: str,
    user_groups: Iterable[str] | None,
    *,
    k: int | None = None,
    engine: Engine | None = None,
    embed: Callable[[str], list[float]] = embed_query,
) -> list[RetrievedChunk]:
    """Top-k chunks for `question` that `user_groups` may read, best first."""
    question = question.strip()
    if not question:
        raise ValueError("question is empty")
    s = get_settings()
    groups = normalize_groups(user_groups)
    k = k or s.retrieval_top_k
    params = {
        "question": question,
        "qvec": _vector_literal(embed(question)),
        "groups": groups,
        "n": s.retrieval_candidates,
        "rrf_k": s.rrf_k,
        "k": k,
    }
    with (engine or get_engine()).begin() as conn:
        # pgvector >= 0.8: keep scanning the HNSW index until enough rows pass the access filter
        conn.execute(text("SET LOCAL hnsw.iterative_scan = relaxed_order"))
        rows = conn.execute(_HYBRID_SQL, params).mappings().all()

    allowed = set(groups)
    out: list[RetrievedChunk] = []
    for r in rows:
        if not allowed & set(r["access_groups"]):
            raise AccessViolationError(f"chunk {r['chunk_id']} is outside the caller's groups")
        out.append(RetrievedChunk(**{key: r[key] for key in RetrievedChunk.model_fields}))
    logger.info("retrieved %d chunks for groups %s", len(out), groups)
    return out


_TITLES_SQL = text(
    "SELECT DISTINCT title FROM documents WHERE access_groups && :groups ORDER BY title"
).bindparams(bindparam("groups", type_=ARRAY(Text)))


def visible_titles(user_groups: Iterable[str] | None, *, engine: Engine | None = None) -> list[str]:
    """Titles of the documents `user_groups` may read (same filter as retrieval, kept in this module)."""
    with (engine or get_engine()).connect() as conn:
        return list(conn.execute(_TITLES_SQL, {"groups": normalize_groups(user_groups)}).scalars())
