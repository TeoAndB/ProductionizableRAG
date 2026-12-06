"""Core AI Service stage 02 check: the fallback drill for the model gateway.

Run from knowledge-assistant/:  .venv/bin/python _tools/check_fallback.py
1. ruff + tests/unit/test_llm.py
2. every chat alias answers by itself; chat-small answers without thinking text
3. chat-primary answers as chat-primary and runs 100% on the GPU (GPU profile, D19/D24)
4. drill: chat-primary pointed at a missing model -> the call still succeeds, answered by chat-fallback
5. drill: LiteLLM stopped -> llm.chat raises LLMUnavailableError within 10 s (no hang)
6. the LiteLLM config is restored byte for byte (also if a step fails) and chat-primary works again
Writes pipelines/core-ai-service/stages/02_model-gateway/output/check.md (first line `pass` or `fail: <why>`).
"""

from __future__ import annotations

import hashlib
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rag.common import llm  # noqa: E402

OUT = ROOT / "pipelines/core-ai-service/stages/02_model-gateway/output/check.md"
CONFIG = ROOT / "infra/litellm/config.yaml"
PRIMARY_LINE = "model: ollama_chat/kb-qwen3-4b"
BROKEN_LINE = "model: ollama_chat/does-not-exist:latest"
ASK = [{"role": "user", "content": "Reply with one short sentence: what is a vector database?"}]


def compose_cmd() -> list[str]:
    cmd = ["docker", "compose", "-f", str(ROOT / "infra/compose.yml")]
    runtimes = subprocess.run(
        ["docker", "info", "--format", "{{json .Runtimes}}"], capture_output=True, text=True
    )
    if "nvidia" in runtimes.stdout:
        cmd += ["-f", str(ROOT / "infra/compose.gpu.yml")]
    return [*cmd, "--env-file", str(ROOT / ".env")]


COMPOSE = compose_cmd()
GPU = "compose.gpu.yml" in " ".join(COMPOSE)


def run(cmd: list[str], timeout: int = 600) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT, timeout=timeout)


def wait_litellm(timeout_s: int = 240) -> float:
    start = time.perf_counter()
    while time.perf_counter() - start < timeout_s:
        cid = run([*COMPOSE, "ps", "-q", "litellm"]).stdout.strip()
        if (
            cid
            and run(["docker", "inspect", "-f", "{{.State.Health.Status}}", cid]).stdout.strip() == "healthy"
        ):
            return time.perf_counter() - start
        time.sleep(2)
    raise TimeoutError("litellm not healthy")


def restart_litellm() -> float:
    run([*COMPOSE, "restart", "litellm"])
    return wait_litellm()


def main() -> int:
    results: list[tuple[str, bool, str]] = []
    original = CONFIG.read_bytes()
    original_sha = hashlib.sha256(original).hexdigest()[:12]

    p = run([str(ROOT / ".venv/bin/ruff"), "check", "src", "tests", "_tools"])
    results.append(("ruff check", p.returncode == 0, (p.stdout.strip().splitlines() or ["clean"])[-1]))
    p = run([str(ROOT / ".venv/bin/pytest"), "tests/unit/test_llm.py", "-q"])
    results.append(
        ("unit tests (test_llm.py)", p.returncode == 0, (p.stdout.strip().splitlines() or ["?"])[-1])
    )

    try:
        # 2-3. every alias answers by itself (the first call also loads each model)
        for alias in ("chat-fallback", "chat-small", "chat-primary"):
            try:
                r = llm.chat(ASK, alias=alias, max_tokens=80)
                ok = r.model_used == alias and r.fallbacks == 0 and bool(r.text)
                if alias == "chat-small":
                    ok = ok and "<think>" not in r.text
                detail = (
                    f"{r.model_name}, {r.latency_ms / 1000:.1f} s, {r.completion_tokens} tok: {r.text[:60]!r}"
                )
            except Exception as e:  # noqa: BLE001
                ok, detail = False, repr(e)[:200]
            results.append((f"{alias} answers as itself", ok, detail))

        if GPU:
            ps = run(["docker", "exec", "knowledge-assistant-ollama-1", "ollama", "ps"]).stdout
            line = next((x for x in ps.splitlines() if x.startswith("kb-qwen3-4b")), "")
            results.append(
                ("chat-primary 100% on the GPU", "100% GPU" in line, " ".join(line.split()) or "not loaded")
            )

        # 4. broken primary -> fallback answers
        CONFIG.write_bytes(original.replace(PRIMARY_LINE.encode(), BROKEN_LINE.encode()))
        restart_s = restart_litellm()
        try:
            r = llm.chat(ASK, alias="chat-primary", max_tokens=80)
            ok = r.model_used == "chat-fallback" and r.fallbacks >= 1 and bool(r.text)
            detail = (
                f"asked chat-primary (broken), answered by {r.model_used} ({r.model_name}), "
                f"fallbacks={r.fallbacks}, {r.latency_ms / 1000:.1f} s"
            )
        except Exception as e:  # noqa: BLE001
            ok, detail = False, repr(e)[:200]
        results.append(
            ("drill: primary broken -> chat-fallback answers", ok, f"{detail}; restart {restart_s:.0f} s")
        )
    finally:
        CONFIG.write_bytes(original)
        restored = hashlib.sha256(CONFIG.read_bytes()).hexdigest()[:12] == original_sha
        restart_s = restart_litellm()
    results.append(("config restored byte for byte", restored, f"sha256 {original_sha}"))

    # 5. proxy down -> fast, typed failure
    run([*COMPOSE, "stop", "litellm"])
    start = time.perf_counter()
    try:
        llm.chat(ASK, alias="chat-primary", max_tokens=20)
        ok, detail = False, "call succeeded with LiteLLM stopped?"
    except llm.LLMUnavailableError as e:
        secs = time.perf_counter() - start
        ok, detail = secs < 10, f"LLMUnavailableError after {secs:.1f} s: {str(e)[:90]}"
    except Exception as e:  # noqa: BLE001
        ok, detail = False, f"wrong error type: {e!r}"[:200]
    results.append(("drill: LiteLLM stopped -> LLMUnavailableError < 10 s", ok, detail))
    run([*COMPOSE, "start", "litellm"])
    back_s = wait_litellm()

    # 6. back to normal
    try:
        r = llm.chat(ASK, alias="chat-primary", max_tokens=80)
        ok = r.model_used == "chat-primary"
        detail = f"after restart ({back_s:.0f} s): {r.model_used}, {r.latency_ms / 1000:.1f} s"
    except Exception as e:  # noqa: BLE001
        ok, detail = False, repr(e)[:200]
    results.append(("restored: chat-primary answers again", ok, detail))

    failed = [name for name, ok, _ in results if not ok]
    verdict = "pass" if not failed else f"fail: {', '.join(failed)}"
    lines = [
        verdict,
        "",
        f"# 02_model-gateway - check ({datetime.now(UTC):%Y-%m-%d %H:%M} UTC)",
        "",
        "Command: `.venv/bin/python _tools/check_fallback.py`",
        "",
        "| Check | Result | Detail |",
        "|---|---|---|",
        *[f"| {n} | {'ok' if ok else 'FAIL'} | {d.replace('|', '/')} |" for n, ok, d in results],
        "",
        f"- compose files: {' '.join(Path(a).name for a in COMPOSE if a.endswith('.yml'))}",
        "",
        "Script check only: the stage is complete when the tech lead signs it off.",
    ]
    OUT.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
