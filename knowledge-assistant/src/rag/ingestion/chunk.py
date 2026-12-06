"""Word-window chunking with page tracking. Rules: `_shared/chunking.md`, "Chunks".

Pattern from the course's `text_chunker.py` (word windows + overlap), plus pages and a short-tail merge.
"""

from __future__ import annotations

import re
from collections import Counter

from rag.common.schemas import ChunkRecord, ManifestEntry
from rag.ingestion.parse import Word

CHUNK_WORDS = 400
OVERLAP_WORDS = 60
MIN_WORDS = 40
MAX_BODY_WORDS = CHUNK_WORDS + MIN_WORDS  # a merged short tail can add < MIN_WORDS words
TOKEN = re.compile(r"\w+|[^\w\s]")


def approx_tokens(text: str) -> int:
    return len(TOKEN.findall(text))


def windows(
    n_words: int, size: int = CHUNK_WORDS, overlap: int = OVERLAP_WORDS, min_words: int = MIN_WORDS
) -> list[tuple[int, int]]:
    """[start, end) word ranges.

    If the last window adds fewer than `min_words` new words, they join the previous window.
    """
    if overlap >= size:
        raise ValueError("overlap must be smaller than size")
    if n_words < min_words:
        return []
    step = size - overlap
    spans: list[tuple[int, int]] = []
    start = 0
    while start < n_words:
        end = min(start + size, n_words)
        spans.append((start, end))
        if end == n_words:
            break
        start += step
    if len(spans) > 1:
        new_words = spans[-1][1] - spans[-2][1]  # words the last window adds beyond the previous one
        if new_words < min_words:
            spans[-2] = (spans[-2][0], spans[-1][1])
            spans.pop()
    return spans


def chunk_words(words: list[Word], entry: ManifestEntry) -> list[ChunkRecord]:
    records: list[ChunkRecord] = []
    for idx, (s, e) in enumerate(windows(len(words))):
        span = words[s:e]
        body = " ".join(w.text for w in span)
        content = f"{entry.title}\n\n{body}"
        sections = Counter(w.section for w in span if w.section)
        metadata: dict = {"source_path": entry.path, "word_range": [s, e]}
        if span[0].section:
            metadata["section"] = span[0].section
        elif sections:
            metadata["section"] = sections.most_common(1)[0][0]
        records.append(
            ChunkRecord(
                doc_sha256=entry.sha256,
                source_path=entry.path,
                title=entry.title,
                source_type=entry.source_type,
                department=entry.department,
                access_groups=list(entry.access_groups),
                language=entry.language,
                is_synthetic=entry.is_synthetic,
                chunk_index=idx,
                page_start=span[0].page,
                page_end=span[-1].page,
                content=content,
                word_count=len(span),
                token_count=approx_tokens(content),
                metadata=metadata,
            )
        )
    return records
