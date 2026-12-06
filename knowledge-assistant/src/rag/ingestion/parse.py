"""Parse raw documents into page-tagged words. Rules: `_shared/chunking.md`, "Parsing and cleaning"."""

from __future__ import annotations

import logging
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from docx import Document as DocxDocument
from pypdf import PdfReader

logger = logging.getLogger(__name__)

HYPHEN_BREAK = re.compile(r"(\w)-\n(\w)")
HEADING = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")


@dataclass
class Word:
    text: str
    page: int
    section: str | None = None


@dataclass
class ParsedDoc:
    words: list[Word]
    pages: int
    removed_lines: list[str] = field(default_factory=list)


def _norm(line: str) -> str:
    return re.sub(r"\d+", "#", line.strip())


def boilerplate_lines(pages: list[str], min_share: float = 0.5) -> set[str]:
    """Normalised lines that appear on at least `min_share` of the pages (headers/footers)."""
    if len(pages) < 2:
        return set()
    counts: Counter[str] = Counter()
    for text in pages:
        counts.update({_norm(line) for line in text.splitlines() if line.strip()})
    threshold = max(2, int(len(pages) * min_share + 0.999))
    return {line for line, n in counts.items() if n >= threshold}


def clean_page(text: str, boilerplate: set[str]) -> str:
    kept = [line for line in text.splitlines() if line.strip() and _norm(line) not in boilerplate]
    joined = "\n".join(kept)
    return HYPHEN_BREAK.sub(r"\1\2", joined)


def parse_pdf(path: Path) -> ParsedDoc:
    reader = PdfReader(path)
    pages = [p.extract_text() or "" for p in reader.pages]
    boiler = boilerplate_lines(pages)
    words: list[Word] = []
    for i, text in enumerate(pages, start=1):
        words.extend(Word(w, i) for w in clean_page(text, boiler).split())
    logger.info(
        "pdf %s: %d pages, %d words, %d boilerplate patterns", path.name, len(pages), len(words), len(boiler)
    )
    return ParsedDoc(words=words, pages=len(pages), removed_lines=sorted(boiler))


def strip_frontmatter(text: str) -> tuple[dict, str]:
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            return yaml.safe_load(text[3:end]) or {}, text[end + 4 :]
    return {}, text


def parse_markdown(path: Path) -> ParsedDoc:
    _, body = strip_frontmatter(path.read_text(encoding="utf-8"))
    words: list[Word] = []
    section: str | None = None
    for line in body.splitlines():
        m = HEADING.match(line)
        if m:
            section = m.group(2)
        words.extend(Word(w, 1, section) for w in line.split())
    return ParsedDoc(words=words, pages=1)


def parse_docx(path: Path) -> ParsedDoc:
    doc = DocxDocument(str(path))
    words: list[Word] = []
    section: str | None = None
    for para in doc.paragraphs:
        if para.style is not None and para.style.name.lower().startswith("heading") and para.text.strip():
            section = para.text.strip()
        words.extend(Word(w, 1, section) for w in para.text.split())
    return ParsedDoc(words=words, pages=1)


def parse(path: Path, source_type: str) -> ParsedDoc:
    if source_type == "pdf":
        return parse_pdf(path)
    if source_type == "md":
        return parse_markdown(path)
    if source_type == "docx":
        return parse_docx(path)
    raise ValueError(f"unsupported source_type {source_type!r} for {path}")
