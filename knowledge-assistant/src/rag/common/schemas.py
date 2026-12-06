"""Pydantic records that cross stage boundaries (manifest entries, chunk JSON lines).

Shapes defined by `_shared/chunking.md` (ChunkRecord) and `data/manifest.yaml` (ManifestEntry).
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

SourceType = Literal["pdf", "docx", "md", "confluence", "sharepoint"]


class ManifestEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: str
    title: str = Field(min_length=1)
    source_type: SourceType
    department: str = Field(min_length=1)
    access_groups: list[str] = Field(min_length=1)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    language: str = Field(min_length=2, max_length=5)
    is_synthetic: bool = False


class ChunkRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    doc_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_path: str
    title: str = Field(min_length=1)
    source_type: SourceType
    department: str
    access_groups: list[str] = Field(min_length=1)
    language: str
    is_synthetic: bool
    chunk_index: int = Field(ge=0)
    page_start: int = Field(ge=1)
    page_end: int = Field(ge=1)
    content: str = Field(min_length=1)
    word_count: int = Field(ge=1)
    token_count: int = Field(ge=1)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _pages_ordered(self) -> ChunkRecord:
        if self.page_end < self.page_start:
            raise ValueError("page_end < page_start")
        return self
