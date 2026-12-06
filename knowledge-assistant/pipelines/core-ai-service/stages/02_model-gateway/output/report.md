---
stage: core-ai-service/02_model-gateway
status: signed
check: pass (script); signed off by the tech lead 2026-12-06
date: 2026-12-06
---
# 02_model-gateway - report

## Plan
- Ollama Modelfile alias `kb-qwen3-4b` (`FROM qwen3:4b-instruct-2507-q4_K_M`, `num_gpu 99`, `num_ctx 4096`), created
  by `ollama-init` after the pulls, only when its base model is in the pull list (so the CPU profile still works).
- LiteLLM chat aliases per D19 and the plan's router settings (2 retries, 60 s timeout, cooldown) with the fallback
  chain `chat-primary -> chat-fallback -> chat-small`. Langfuse callbacks wait for stage 06 (no keys yet).
- `src/rag/common/llm.py`: `chat(messages, alias=...) -> ChatResult`, reading which deployment answered from the
  proxy's response headers (the service container has no copy of the LiteLLM config to look it up).
- Drill script `_tools/check_fallback.py`, restoring the config in a `finally` block even if a step fails.

## What was built
| File | Purpose |
|---|---|
| `infra/ollama/kb-qwen3-4b.Modelfile` | `chat-primary`'s model: qwen3 4B instruct with `num_gpu 99` (all layers on the GPU) and `num_ctx 4096` |
| `infra/ollama/init.sh` | `ollama-init` script: pull `OLLAMA_PULL_MODELS`, then build every Modelfile alias whose base was pulled (others are skipped with a message) |
| `infra/compose.yml` | `ollama-init` runs `init.sh` from `infra/ollama/` (mounted read-only at `/modelfiles`) instead of an inline loop |
| `infra/litellm/config.yaml` | `chat-primary` (kb-qwen3-4b), `chat-fallback` (qwen2.5:1.5b-instruct), `chat-small` (qwen3:1.7b, `think: false`); router: 2 retries, 60 s timeout, 2 allowed fails, 30 s cooldown, fallbacks primary -> fallback -> small |
| `src/rag/common/llm.py` | `chat()` -> `ChatResult(text, model_used, model_name, requested, fallbacks, latency_ms, tokens)`; `LLMUnavailableError`; retries only failures to reach the proxy (not timeouts) |
| `src/rag/common/settings.py` | + `llm_timeout_s` (150 s, above the proxy's 60 s so its fallback chain can finish), `llm_connect_timeout_s` (2 s) |
| `tests/unit/test_llm.py` | 6 tests with a fake HTTP transport: alias reported, fallback visible, 3 connection attempts then unavailable, timeout not retried, 5xx = unavailable, 4xx = our bug (raised as is) |
| `_tools/check_fallback.py` | the drill (below) |

## Results
- Check passed on the **first attempt** (2026-12-06 20:03 UTC), 10/10.
- Each alias answers as itself (first call includes loading the model): `chat-fallback` 6.0 s, `chat-small` 0.5 s with
  no thinking text, `chat-primary` 8.5 s; `kb-qwen3-4b` sits **100% on the GPU** (2.9 GB, context 4096).
- Warm `chat-primary` through client -> LiteLLM -> Ollama: **1.2-1.6 s** for 52 tokens (~42 tok/s).
- Drill, primary broken (pointed at a missing model): the call **still succeeded**, answered by `chat-fallback`
  (`x-litellm-attempted-fallbacks: 1`) in 4.9 s.
- Drill, LiteLLM stopped: `LLMUnavailableError` after **1.5 s** (3 connection attempts), no hang.
- The LiteLLM config was restored byte for byte (sha256 `35ce098c1883`); `chat-primary` answered again after the
  restart. Each LiteLLM restart takes ~31 s.
- Memory after the drill: LiteLLM 1.04 GiB, Ollama 761 MiB RAM (model in VRAM), API 93 MiB, Postgres 23 MiB.
- Tests: 16 pass (6 ingestion + 4 API + 6 LLM client).
- Side note: asked "what is SKAT?" with no documents, the three models gave three different wrong answers. That
  is why answers must be grounded in retrieved chunks with citations (stages 03-04), and why an answer from
  the model's own knowledge always carries the D27 label.

## Decisions made in this stage
| Decision | Why | Governance ref |
|---|---|---|
| `model_used` comes from LiteLLM's `x-litellm-model-group` header (+ `x-litellm-model-name`, `x-litellm-attempted-fallbacks`) | the API container has no copy of the LiteLLM config; the proxy reports the truth per call | none |
| Client retries only "cannot reach the proxy"; a timeout is not retried | `APITimeoutError` subclasses `APIConnectionError` in the OpenAI SDK, so a naive retry would triple a 150 s wait | coding standards (no stacked retries) |
| A 4xx from the proxy is raised as is, not as `LLMUnavailableError` | a bad alias or parameter is our bug and must be visible, not reported as "models down" | none |
| Modelfile aliases are built by `ollama-init` from `infra/ollama/*.Modelfile`, skipped when the base isn't pulled | one home for model parameters; the CPU profile keeps working | D19 |
| `ollama-init` logic moved from an inline compose command into `infra/ollama/init.sh` | readable, and simple to review | none |
| Langfuse callbacks not added yet | no keys until stage 06; LiteLLM would log errors on every call | plan section 3 (deferred to 06) |

## Check
Command: `.venv/bin/python _tools/check_fallback.py` -> `check.md` first line: `pass` (10/10, attempt 1).

## For the next stage
- `rag.common.llm.chat()` is ready for the graph (stage 04); `rag.common.embeddings.embed_query()` for retrieval (03).
- `/api/v1/ask` (stage 05) maps `LLMUnavailableError` to HTTP 503 and returns `ChatResult.model_used` as `model_used`.
- A cold `chat-primary` call takes 5-10 s (model load); warm calls 1-2 s. `OLLAMA_MAX_LOADED_MODELS=2`: calling a
  third model evicts one, which then reloads on its next use.
