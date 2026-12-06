---
stage: ingestion/01_infra
status: checked
check: pass
date: 2026-12-06
---
# 01_infra - report

## Plan
- Confirm the host profile: `nvidia-smi`, then `docker run --gpus all`. Expected: CPU (D12).
- Write `infra/compose.yml` (postgres, ollama, ollama-init, litellm) with memory limits (D15);
  GPU reservation in `infra/compose.gpu.yml` only.
- Write `infra/litellm/config.yaml` with the `embed` alias only; `.env.example` + gitignored `.env`.
- Bring the stack up, wait for `ollama-init` to pull `nomic-embed-text` + `qwen2.5:1.5b-instruct`.
- Create the Poetry project skeleton and `poetry install` (the check runs in `.venv`).
- Write `_tools/check_infra.py`; run it; record `docker stats`.

## Host profile: CPU
| Probe | Result |
|---|---|
| `nvidia-smi` | exit 18: `Failed to initialize NVML: Driver/library version mismatch` (kernel module 580.178.04, NVML library 580.196: needs a reboot) |
| `nvidia-ctk` | not installed |
| `docker run --rm --gpus all ...` | exit 125 (no `nvidia` runtime; Docker runtimes: `runc` only) |

So: CPU profile, `OLLAMA_PULL_MODELS="nomic-embed-text qwen2.5:1.5b-instruct"` (D12). To switch to GPU see
`_shared/models.md`, Host profile.

## What was built
| File | Purpose |
|---|---|
| `infra/compose.yml` | postgres, ollama, ollama-init, litellm; 127.0.0.1-only ports; memory limits; named volumes |
| `infra/compose.gpu.yml` | optional GPU reservation override for `ollama` (unused this run) |
| `infra/litellm/config.yaml` | `embed` -> `ollama/nomic-embed-text`, `mode: embedding`, master key from env |
| `.env.example` / `.env` | variable names with placeholders / real local values (gitignored, mode 600) |
| `pyproject.toml`, `poetry.toml`, `poetry.lock` | Poetry project `rag` (src layout), venv in `.venv` |
| `src/rag/common/settings.py` | pydantic-settings reading `.env`: DB DSN, proxy URL/key, embed alias/dim |
| `_tools/check_infra.py` | the stage check |

## Results
| Service | Image (digest prefix) | Version | Port | Limit | `docker stats` after check |
|---|---|---|---|---|---|
| postgres | `pgvector/pgvector:pg16` (`sha256:484e838076e0`) | pgvector 0.8.7 | 127.0.0.1:5432 | 512 MiB | 27.5 MiB |
| ollama | `ollama/ollama:latest` (`sha256:8079c3b9ed3c`) | 0.40.21 | 127.0.0.1:11434 | 3 GiB | 451 MiB (embed model loaded) |
| litellm | `ghcr.io/berriai/litellm:main-stable` (`sha256:3c608333c550`) | 1.112.2 | 127.0.0.1:4000 | 1.5 GiB | 1.036 GiB |
| ollama-init | `ollama/ollama:latest` | - | - | 256 MiB | exited 0 |

- Models pulled: `nomic-embed-text:latest` (274 MB), `qwen2.5:1.5b-instruct` (986 MB); `up` + pull took 33 s.
- Volumes created by this project: `knowledge-assistant_postgres_data`, `knowledge-assistant_ollama_models`.
- Host after the check: 7.5 GiB total, ~826 MiB available, swap 2.0/2.0 GiB used (desktop apps: Chrome,
  VS Code, GNOME). Containers total ~1.5 GiB. No other containers were running, so none were stopped.
- Image disk: litellm 2.37 GB, ollama 5.14 GB, pgvector 456 MB.

## Decisions made in this stage
| Decision | Why | Governance ref |
|---|---|---|
| CPU profile, short model list, GPU in an override file | NVML mismatch + no toolkit; a GPU reservation would stop compose from starting | D12 |
| Memory limits; LiteLLM raised 1 GiB -> 1.5 GiB | LiteLLM idles at ~965 MiB and was cgroup-OOM-killed on the first embed call | D15 |
| Pull list variable named `OLLAMA_PULL_MODELS` | `OLLAMA_MODELS` is the Ollama server's models-directory variable | none (factory: `models.md`) |
| `poetry.toml`: `use-poetry-python = true` | `/usr/bin/python` is Python 2 on this host, Poetry picked it up and failed | D16 |
| Ports bound to 127.0.0.1, LiteLLM master key from `.env` | local-only exposure; no secrets in code | none |
| `LITELLM_LOCAL_MODEL_COST_MAP=True` | proxy starts without fetching the cost map from the internet (offline-capable) | none |
| All runtime deps installed now (not only what the check needs) | one `poetry install`, stages 02-05 reuse the lockfile | none |

## Check
Command: `.venv/bin/python _tools/check_infra.py` -> `check.md` first line: `pass`.
- Attempt 1: `fail: embed returns 768 floats`, `RemoteDisconnected`. Kernel log: `Memory cgroup out of
  memory: Killed process (litellm) anon-rss:1040520kB` (limit 1 GiB). Fix: limit 1.5 GiB.
- Attempt 2: pass (all 5 checks ok, LiteLLM restarts = 0).

## For the next stage
- Bring up: `docker compose -f infra/compose.yml --env-file .env up -d postgres ollama ollama-init litellm`.
- `infra/db/init/` is mounted read-only at `/docker-entrypoint-initdb.d`; the volume already exists, so
  stage 02 must also apply its SQL to the running DB (init scripts only run on an empty volume).
- The `vector` extension already exists (created by the check).
- RAM is the scarce resource: keep only these containers running.
