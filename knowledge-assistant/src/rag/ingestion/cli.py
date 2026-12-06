"""`ingest` CLI (Poetry script). Run from knowledge-assistant/.

    poetry run ingest parse --manifest data/manifest.yaml \
        --out pipelines/ingestion/stages/04_parse-chunk/output/chunks.jsonl
    poetry run ingest load --chunks pipelines/ingestion/stages/04_parse-chunk/output/chunks.jsonl
"""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path

import typer
import yaml

from rag.common.schemas import ManifestEntry
from rag.common.settings import WORKSPACE_ROOT
from rag.ingestion.chunk import chunk_words
from rag.ingestion.parse import parse

app = typer.Typer(help="Knowledge ingestion: parse/chunk documents, embed and load them into Postgres.")


def _resolve(p: Path) -> Path:
    return p if p.is_absolute() else (Path.cwd() / p)


@app.callback()
def _main(verbose: bool = typer.Option(False, "--verbose", "-v")) -> None:
    logging.basicConfig(
        level=logging.INFO if verbose else logging.WARNING, format="%(levelname)s %(name)s: %(message)s"
    )


@app.command("parse")
def parse_cmd(
    manifest: Path = typer.Option(..., help="data/manifest.yaml"),
    out: Path = typer.Option(..., help="output chunks.jsonl"),
) -> None:
    """Parse every manifest document and write one ChunkRecord per line."""
    t0 = time.perf_counter()
    entries = [ManifestEntry(**e) for e in yaml.safe_load(_resolve(manifest).read_text())["documents"]]
    out = _resolve(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    total = 0
    with out.open("w", encoding="utf-8") as f:
        for entry in entries:
            doc = parse(WORKSPACE_ROOT / entry.path, entry.source_type)
            records = chunk_words(doc.words, entry)
            for r in records:
                f.write(json.dumps(r.model_dump(), ensure_ascii=False) + "\n")
            total += len(records)
            typer.echo(f"{entry.path}: {doc.pages} page(s), {len(doc.words)} words -> {len(records)} chunks")
    typer.echo(
        f"wrote {total} chunks for {len(entries)} documents to {out} in {time.perf_counter() - t0:.2f}s"
    )


@app.command("load")
def load_cmd(
    chunks: Path = typer.Option(..., help="chunks.jsonl from `ingest parse`"),
) -> None:
    """Embed chunks via the LiteLLM `embed` alias and upsert them into Postgres (idempotent)."""
    from rag.ingestion.load import load_chunks  # imported lazily: parse must not need the DB

    summary = load_chunks(_resolve(chunks))
    typer.echo(json.dumps(summary, indent=2, default=str))


if __name__ == "__main__":
    app()
