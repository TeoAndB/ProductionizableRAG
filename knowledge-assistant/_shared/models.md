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

## Chat models (aliases added by core-ai-service stage 02, not by ingestion)

| Alias | Ollama tag | Role |
|---|---|---|
| `chat-primary` | `qwen2.5:3b-instruct` | primary (GPU profile) |
| `chat-fallback` | `llama3.2:3b` | fallback (GPU profile) |
| `chat-small` | `qwen2.5:1.5b-instruct` | last local fallback; the only chat model in the CPU profile |

## Host profile (which models are pulled)

`ollama-init` pulls the space-separated list in `OLLAMA_PULL_MODELS` (`.env`). (Not `OLLAMA_MODELS`: the Ollama server reads that name as its models directory.)

| Profile | When | `OLLAMA_PULL_MODELS` | Compose files |
|---|---|---|---|
| GPU | `nvidia-smi` works **and** `docker run --gpus all` works | `nomic-embed-text qwen2.5:3b-instruct llama3.2:3b qwen2.5:1.5b-instruct` | `compose.yml` + `compose.gpu.yml` |
| CPU | otherwise | `nomic-embed-text qwen2.5:1.5b-instruct` | `compose.yml` only |

**Active profile (2026-12-06): CPU.** `nvidia-smi` fails with "Driver/library version mismatch"
(usually cleared by a reboot after a driver update) and the NVIDIA Container Toolkit is not installed
(`nvidia-ctk` absent, Docker has only the `runc` runtime). Decision D12 in the governance file.
To switch to GPU: reboot, install the toolkit, check `docker run --rm --gpus all ubuntu nvidia-smi`,
set the GPU `OLLAMA_PULL_MODELS`, and add `-f infra/compose.gpu.yml`.
