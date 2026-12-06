"""Prompt texts, one file per step in `prompts/` (reviewed by a person; `.txt` so the image keeps them).

`VERSIONS` holds a short content hash per prompt, so a trace or an eval run can say which wording it used.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

_DIR = Path(__file__).parent / "prompts"
NAMES = ("guardrail", "grade", "rewrite", "generate", "general")

PROMPTS: dict[str, str] = {n: (_DIR / f"{n}.txt").read_text(encoding="utf-8").strip() for n in NAMES}
VERSIONS: dict[str, str] = {n: hashlib.sha256(t.encode()).hexdigest()[:8] for n, t in PROMPTS.items()}
