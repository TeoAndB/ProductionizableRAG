pass

# 02_model-gateway - check (2026-12-06 20:03 UTC)

Command: `.venv/bin/python _tools/check_fallback.py`

| Check | Result | Detail |
|---|---|---|
| ruff check | ok | All checks passed! |
| unit tests (test_llm.py) | ok | 6 passed in 0.82s |
| chat-fallback answers as itself | ok | ollama_chat/qwen2.5:1.5b-instruct, 6.0 s, 25 tok: 'A vector database is a type of database that stores and retr' |
| chat-small answers as itself | ok | ollama_chat/qwen3:1.7b, 0.5 s, 28 tok: 'A vector database is a type of database that stores and mana' |
| chat-primary answers as itself | ok | ollama_chat/kb-qwen3-4b, 8.5 s, 34 tok: 'A vector database is a type of database designed to store an' |
| chat-primary 100% on the GPU | ok | kb-qwen3-4b:latest f94aab6afd5c 2.9 GB 100% GPU 4096 llamacpp 4 minutes from now |
| drill: primary broken -> chat-fallback answers | ok | asked chat-primary (broken), answered by chat-fallback (ollama_chat/qwen2.5:1.5b-instruct), fallbacks=1, 4.9 s; restart 31 s |
| config restored byte for byte | ok | sha256 35ce098c1883 |
| drill: LiteLLM stopped -> LLMUnavailableError < 10 s | ok | LLMUnavailableError after 1.5 s: LiteLLM proxy unreachable: Connection error. |
| restored: chat-primary answers again | ok | after restart (32 s): chat-primary, 9.3 s |

- compose files: compose.yml compose.gpu.yml

Script check only: the stage is complete when the tech lead signs it off.

**Signed off by Teodora Andreea, 2026-12-06** (tech lead): stage 02 approved as built.
