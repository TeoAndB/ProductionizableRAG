"""Ingestion stage 04 check: chunks.jsonl is complete, valid and clean.

Run from knowledge-assistant/:  .venv/bin/python _tools/check_chunks.py
Checks: every line validates as ChunkRecord; every manifest doc has >= 1 chunk and no unknown docs; chunk
indexes contiguous; no empty chunk, body <= 440 words, word_count matches the body; pages within the doc;
access_groups equal the manifest; header/footer patterns absent; chunk word ranges cover every parsed word.
Writes output/check.md, output/stats.md (per-doc numbers) and output/spot_check.md (5 random chunks, seed 42).
"""

from __future__ import annotations

import json
import random
import re
import sys
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import yaml  # noqa: E402
from pydantic import ValidationError  # noqa: E402

from rag.common.schemas import ChunkRecord, ManifestEntry  # noqa: E402
from rag.ingestion.chunk import MAX_BODY_WORDS  # noqa: E402
from rag.ingestion.parse import parse  # noqa: E402

STAGE = ROOT / "pipelines/ingestion/stages/04_parse-chunk/output"
CHUNKS = STAGE / "chunks.jsonl"
MANIFEST = ROOT / "data/manifest.yaml"


def pattern_regex(normalised: str) -> re.Pattern[str]:
    parts = [re.escape(p) for p in normalised.split("#")]
    return re.compile(r"\d+".join(parts).replace(r"\ ", r"\s+"))


def main() -> int:
    results: list[tuple[str, bool, str]] = []
    entries = [ManifestEntry(**e) for e in yaml.safe_load(MANIFEST.read_text())["documents"]]
    by_sha = {e.sha256: e for e in entries}

    records: list[ChunkRecord] = []
    bad_lines = []
    for n, line in enumerate(CHUNKS.read_text(encoding="utf-8").splitlines(), start=1):
        try:
            records.append(ChunkRecord(**json.loads(line)))
        except (ValidationError, json.JSONDecodeError) as e:
            bad_lines.append(f"line {n}: {str(e).splitlines()[0]}")
    results.append(
        (
            f"{len(records)} lines validate as ChunkRecord",
            not bad_lines,
            "; ".join(bad_lines[:3]) or "all valid",
        )
    )

    per_doc: dict[str, list[ChunkRecord]] = defaultdict(list)
    for r in records:
        per_doc[r.doc_sha256].append(r)

    missing = [e.path for e in entries if not per_doc.get(e.sha256)]
    unknown = [s[:12] for s in per_doc if s not in by_sha]
    results.append(
        (
            "every manifest doc has >= 1 chunk",
            not missing and not unknown,
            f"missing={missing} unknown={unknown}"
            if missing or unknown
            else f"{len(entries)}/{len(entries)} docs",
        )
    )

    problems: dict[str, list[str]] = defaultdict(list)
    stats = []
    for e in entries:
        chunks = sorted(per_doc.get(e.sha256, []), key=lambda c: c.chunk_index)
        if not chunks:
            continue
        doc = parse(ROOT / e.path, e.source_type)
        if [c.chunk_index for c in chunks] != list(range(len(chunks))):
            problems["contiguous chunk_index"].append(e.path)
        covered = [False] * len(doc.words)
        boiler = [pattern_regex(b) for b in doc.removed_lines]
        for c in chunks:
            prefix = f"{e.title}\n\n"
            body = c.content[len(prefix) :] if c.content.startswith(prefix) else None
            if body is None:
                problems["title prefix"].append(f"{e.path}#{c.chunk_index}")
                continue
            n_words = len(body.split())
            if not body.strip():
                problems["no empty chunk"].append(f"{e.path}#{c.chunk_index}")
            if n_words > MAX_BODY_WORDS:
                problems[f"body <= {MAX_BODY_WORDS} words"].append(f"{e.path}#{c.chunk_index}={n_words}")
            if n_words != c.word_count:
                problems["word_count matches body"].append(f"{e.path}#{c.chunk_index}")
            if not (1 <= c.page_start <= c.page_end <= doc.pages):
                problems["pages within document"].append(
                    f"{e.path}#{c.chunk_index}={c.page_start}-{c.page_end}"
                )
            if c.access_groups != e.access_groups or c.title != e.title or c.source_path != e.path:
                problems["labels equal manifest"].append(f"{e.path}#{c.chunk_index}")
            for rx in boiler:
                if rx.search(body):
                    problems["no header/footer boilerplate"].append(
                        f"{e.path}#{c.chunk_index}: {rx.pattern[:40]}"
                    )
            s, t = c.metadata.get("word_range", [0, 0])
            if " ".join(w.text for w in doc.words[s:t]) != body:
                problems["word_range matches body"].append(f"{e.path}#{c.chunk_index}")
            for i in range(s, min(t, len(covered))):
                covered[i] = True
        if not all(covered):
            problems["chunks cover every parsed word"].append(
                f"{e.path}: {covered.count(False)} words uncovered"
            )
        sizes = [c.word_count for c in chunks]
        stats.append(
            (
                e.path,
                doc.pages,
                len(doc.words),
                len(chunks),
                min(sizes),
                sum(sizes) / len(sizes),
                max(sizes),
                len(doc.removed_lines),
            )
        )

    for name in [
        "contiguous chunk_index",
        "title prefix",
        "no empty chunk",
        f"body <= {MAX_BODY_WORDS} words",
        "word_count matches body",
        "pages within document",
        "labels equal manifest",
        "no header/footer boilerplate",
        "word_range matches body",
        "chunks cover every parsed word",
    ]:
        p = problems.get(name, [])
        results.append((name, not p, "; ".join(p[:4]) or "ok for all chunks"))

    # per-doc stats + spot-check sample (read by a person)
    lines = [
        "# 04_parse-chunk - per-document stats",
        "",
        "Generated by `_tools/check_chunks.py`.",
        "",
        "| Document | Pages | Words parsed | Chunks | Min words | Avg words | Max words "
        "| Boilerplate patterns removed |",
        "|---|---|---|---|---|---|---|---|",
    ]
    lines += [
        f"| `{p}` | {pg} | {w} | {n} | {mn} | {av:.0f} | {mx} | {b} |" for p, pg, w, n, mn, av, mx, b in stats
    ]
    lines += [
        "",
        f"**Total: {len(records)} chunks, {sum(s[2] for s in stats)} words, {len(entries)} documents.**",
    ]
    (STAGE / "stats.md").write_text("\n".join(lines) + "\n")

    sample = random.Random(42).sample(records, k=min(5, len(records)))
    spot = [
        "# 04_parse-chunk - spot-check sample",
        "",
        "Five chunks drawn with `random.Random(42)` by `_tools/check_chunks.py`. "
        "A person reads them for broken",
        "text (split words, leftover headers, garbled characters). "
        "Agent first-read notes are in `report.md`.",
        "",
    ]
    for c in sample:
        spot += [
            f"## `{c.source_path}` chunk {c.chunk_index} "
            f"(pages {c.page_start}-{c.page_end}, {c.word_count} words)",
            "",
            "```text",
            c.content,
            "```",
            "",
        ]
    (STAGE / "spot_check.md").write_text("\n".join(spot))

    failed = [n for n, ok, _ in results if not ok]
    verdict = "pass" if not failed else f"fail: {', '.join(failed)}"
    out = [
        verdict,
        "",
        f"# 04_parse-chunk - check ({datetime.now(UTC):%Y-%m-%d %H:%M} UTC)",
        "",
        "Command: `.venv/bin/python _tools/check_chunks.py`",
        "",
        "| Check | Result | Detail |",
        "|---|---|---|",
    ]
    out += [f"| {n} | {'ok' if ok else 'FAIL'} | {d.replace('|', '/')} |" for n, ok, d in results]
    out += ["", "Person spot-check of `spot_check.md`: listed in `REVIEW.md` (reviewer away during the run)."]
    (STAGE / "check.md").write_text("\n".join(out) + "\n")
    print("\n".join(out))
    print("\n".join(lines))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
