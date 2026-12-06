# Models - aliases, Ollama tags, embedding dimension, host profile

Code never names an Ollama model: it calls the LiteLLM proxy (`http://localhost:4000/v1` from the host,
`http://litellm:4000` inside compose) by **alias** (D4). The alias table lives in
`infra/litellm/config.yaml`; this file is the reason behind it.

## Embeddings (used by ingestion and by queries: they must match, D6)

| Alias | LiteLLM model | Dimension |
|---|---|---|
| `embed` | `ollama/nomic-embed-text` | **768** |

- Task prefixes (nomic-embed-text was trained with them): documents are embedded as
  `search_document: <chunk content>`, queries as `search_query: <question>`. The stored `content`
  column does **not** carry the prefix.
- Batch size 32 per request (`load.py`).
- Changing the model or the prefixes requires re-running ingestion stage 05 for every document.

## Chat models (aliases added by core-ai-service stage 02; client: `src/rag/common/llm.py`)

| Alias | Ollama tag | Role |
|---|---|---|
| `chat-primary` | `qwen3:4b-instruct-2507-q4_K_M`, served as Modelfile alias `kb-qwen3-4b` (`infra/ollama/kb-qwen3-4b.Modelfile`: `num_gpu 99`, `num_ctx 4096`; built by `ollama-init`) | primary (GPU profile) |
| `chat-fallback` | `qwen2.5:1.5b-instruct` | fallback; the only chat model in the CPU profile |
| `chat-small` | `qwen3:1.7b`, called with thinking off (`think: false` in the LiteLLM config, verified in stage 02) | last local fallback (GPU profile) |

Fallback chain (LiteLLM router): `chat-primary -> chat-fallback -> chat-small`; 2 retries per model, 60 s timeout,
30 s cooldown after 2 fails. The app reads which alias answered from the `x-litellm-model-group` response header.

Models and licences: D19 (accepted 2026-12-06). All are Apache-2.0. `qwen2.5:3b-instruct` (Qwen Research licence) and
`llama3.2:3b` (Llama community licence) are no longer used. `qwen3:4b` is the `instruct-2507` variant: it answers
directly, with no thinking tokens.

### Measured on the RTX 3050 4 GB (2026-12-06, GPU profile, RAG prompt of ~2,400 tokens, embedder loaded)

| Model | Where Ollama puts it | Answer speed | Whole answer (warm) |
|---|---|---|---|
| `qwen3:4b-instruct-2507` default | 85% GPU / 15% CPU, pushes the embedder out | ~12 tok/s | 8-40 s |
| `qwen3:4b-instruct-2507` + `num_gpu 99` | 100% GPU, embedder stays (VRAM 3.4 / 4.0 GB) | ~36 tok/s | 3.5-14 s |
| `qwen2.5:1.5b-instruct` | 100% GPU, next to the embedder | ~81 tok/s | 1-5 s |
| `qwen3:1.7b` (`think: false`) | 100% GPU | ~78 tok/s | ~2-3 s |

The first request after a start loads the model (5-50 s). `compose.gpu.yml` sets flash attention, an 8-bit KV cache and
2 loaded models, so the embedder and the chat model stay in VRAM together. The pinned primary leaves about 0.6 GB of
VRAM headroom. If the desktop takes more, loading fails and LiteLLM falls back to `chat-fallback`.

## Host profile (which models are pulled)

`ollama-init` pulls the space-separated list in `OLLAMA_PULL_MODELS` (`.env`). (Not `OLLAMA_MODELS`: the Ollama server reads that name as its models directory.)

| Profile | When | `OLLAMA_PULL_MODELS` | Compose files |
|---|---|---|---|
| GPU | `nvidia-smi` works **and** `docker run --gpus all` works | `nomic-embed-text qwen3:4b-instruct-2507-q4_K_M qwen2.5:1.5b-instruct qwen3:1.7b` | `compose.yml` + `compose.gpu.yml` |
| CPU | otherwise | `nomic-embed-text qwen2.5:1.5b-instruct` | `compose.yml` only |

**Active profile (since 2026-12-06 evening): GPU** (D24; replaces D12). NVIDIA Container Toolkit 1.20.2
installed, Docker has the `nvidia` runtime, and Ollama reports CUDA on the RTX 3050 Laptop GPU (3.7 GiB).
Both pulled models run "100% GPU" (`ollama ps`); `qwen2.5:1.5b-instruct` generates about 99 tokens/s warm.
The first request after a start takes up to ~90 s while the model loads into VRAM.
Start the stack with the GPU override:
`docker compose -f infra/compose.yml -f infra/compose.gpu.yml --env-file .env up -d`.
`OLLAMA_PULL_MODELS` lists the GPU row's models (D19, pulled 2026-12-06).
Fall back to CPU (drop the override) only if `docker run --rm --gpus all ubuntu nvidia-smi` fails again,
e.g. after a driver update before the reboot.
