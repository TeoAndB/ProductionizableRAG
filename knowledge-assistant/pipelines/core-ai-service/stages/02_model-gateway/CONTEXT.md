# 02_model-gateway - chat models behind one endpoint, with retry and fallback

One job: the service can call a chat model by alias through the LiteLLM proxy, survives a broken primary model by
falling back, fails fast and clearly when the proxy is gone, and reports which model actually answered.

## Inputs
- Reference (every run): `_shared/models.md` (aliases, tags, D19 measurements)
- Reference (every run): `_shared/coding-standards.md` (retry only at the edge, no stacked retries)
- Reference (every run): `infra/litellm/config.yaml`, `infra/compose.yml`, `infra/compose.gpu.yml`
- Reference (every run): `src/rag/common/embeddings.py` (the existing proxy client pattern)
- Plan section: `../plans/core_ai_service_icm_plan.md` section 3 (config and app-side resilience)

Do NOT load: retrieval, LangGraph, Langfuse, the ingestion stages, `eval/`.

## Process
1. If an input is missing or empty, stop and say which.
2. `infra/ollama/kb-qwen3-4b.Modelfile` (`num_gpu 99`, `num_ctx 4096`, D19); `ollama-init` creates every
   Modelfile alias whose base model was pulled.
3. `infra/litellm/config.yaml`: aliases `chat-primary` (kb-qwen3-4b), `chat-fallback` (qwen2.5:1.5b-instruct),
   `chat-small` (qwen3:1.7b, thinking off), router retries, timeout, cooldown, and the fallback chain
   primary -> fallback -> small.
4. `src/rag/common/llm.py`: OpenAI SDK client on the proxy; `tenacity` retry only for connection errors to the
   proxy; `LLMUnavailableError` when the proxy is unreachable or every model failed; `ChatResult` with the
   answer, `model_used` (the alias that answered), the Ollama tag, latency and token counts.
5. `tests/unit/test_llm.py` with a fake HTTP transport (no containers).

## Outputs
- `report.md` -> `output/`
- `check.md` -> `output/`

## Check
Run `.venv/bin/python _tools/check_fallback.py` (the fallback drill): ruff + unit tests; each alias answers;
`chat-primary` answers with `model_used = chat-primary` and runs 100% on the GPU; with `chat-primary` pointed at a
missing model the call still succeeds with `model_used = chat-fallback`; with LiteLLM stopped the client raises
`LLMUnavailableError` within 10 s instead of hanging; the config is restored byte for byte and calls work again.
Writes `check.md`. Then the **tech lead signs off** the stage.
