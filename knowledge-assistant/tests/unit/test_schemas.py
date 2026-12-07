"""Records that cross stage boundaries: the manifest entry and the chunk record reject what they must."""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from rag.common.schemas import ChunkRecord, ManifestEntry

ENTRY: dict[str, Any] = {
    "path": "data/raw/x.md",
    "title": "Doc",
    "source_type": "md",
    "department": "risk",
    "access_groups": ["trading-desk", "compliance"],
    "sha256": "a" * 64,
    "language": "en",
}
CHUNK: dict[str, Any] = {
    "doc_sha256": "a" * 64,
    "source_path": "data/raw/x.md",
    "title": "Doc",
    "source_type": "md",
    "department": "risk",
    "access_groups": ["all-employees"],
    "language": "en",
    "is_synthetic": True,
    "chunk_index": 0,
    "page_start": 1,
    "page_end": 2,
    "content": "text",
    "word_count": 1,
    "token_count": 2,
}


def test_good_records_validate() -> None:
    assert ManifestEntry(**ENTRY).is_synthetic is False
    assert ChunkRecord(**CHUNK).metadata == {}


@pytest.mark.parametrize(
    "change",
    [
        {"access_groups": []},  # every document needs at least one group (access model rule 4)
        {"sha256": "XYZ"},
        {"source_type": "html"},
        {"title": ""},
        {"unexpected": 1},  # extra fields are rejected
    ],
)
def test_bad_manifest_entries_are_rejected(change: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        ManifestEntry(**{**ENTRY, **change})


@pytest.mark.parametrize(
    "change",
    [
        {"access_groups": []},
        {"page_start": 3, "page_end": 2},  # pages out of order
        {"page_start": 0},
        {"content": ""},
        {"chunk_index": -1},
        {"doc_sha256": "a" * 63},
    ],
)
def test_bad_chunk_records_are_rejected(change: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        ChunkRecord(**{**CHUNK, **change})
