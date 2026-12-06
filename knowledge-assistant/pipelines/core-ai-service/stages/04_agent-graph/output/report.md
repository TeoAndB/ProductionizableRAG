---
stage: core-ai-service/04_agent-graph
status: signed
check: pass (script gates) and prompts reviewed; signed off by the tech lead 2026-12-06
date: 2026-12-06
---
# 04_agent-graph - report

## Plan
- The plan's graph with D27 built in: off-topic questions are not refused; when nothing relevant is found the
  answer comes from general knowledge, with the label added by code and **no chunks shown to that step**.
- Every model reply that drives a decision is JSON, validated with Pydantic, retried once (small models break JSON).
- Test every route with a fake model; then run the real graph on the golden set to see real behaviour.

## What was built
| File | Purpose |
|---|---|
| `src/rag/service/graph/workflow.py` | the 8 steps, the routing, `ask(question, user_groups) -> AskResult` |
| `src/rag/service/graph/state.py` | graph state; outputs `GuardrailVerdict`, `GradeVerdict`, `RewriteResult`, `AnswerDraft`; `Citation`, `AskResult`; the D27 label and the refusal text |
| `src/rag/service/graph/prompts/*.txt` | **the 5 prompts to review**: `guardrail`, `grade`, `rewrite`, `generate`, `general` (`.txt` because the Docker build drops `*.md`) |
| `src/rag/service/graph/prompts.py` | loads them; an 8-character hash per prompt (`VERSIONS`) for traces and evals |
| `src/rag/service/graph/structured.py` | `ask_json()`: JSON mode, strips code fences, validates, one retry with the error |
| `src/rag/common/llm.py` | + `json_mode` (asks Ollama for a JSON object through LiteLLM) |
| `src/rag/common/settings.py` | + one alias per step (all `chat-primary`), `max_retrieval_attempts` 2, `max_generate_attempts` 2 |
| `tests/unit/graph/test_graph.py` | 18 tests, fake model + fake retrieval: every route, citations renumbered to graded chunks, general step sees no chunk, broken JSON retried, guardrail fails open, outage not hidden |
| `_tools/check_graph.py` | the check (below) |
| `pyproject.toml`, `poetry.lock` | + `langgraph` 1.2.25 (brings `langchain-core` 1.9.1) |

The graph (also in `graph.md`):

```
guardrail ─► retrieve ─► grade ─► generate ─► validate_citations ─► answer (documents, cited)
   │                       │         ▲              │ bad or no [n]: generate once more, then ▼
   │                       │         └──────────────┘
   │                       ├─► rewrite ─► retrieve (1 rewrite)        generate says "not answerable" ▼
   │                       └─► answer_general ─► answer (general_knowledge, label, no citations)
   └─► refuse (unsafe only) ─► answer (refused)
```

## Prompt review (tech lead, 2026-12-06) and what changed
- Asked: `general.txt` rule 4 **never names a specific business** (no restaurant, shop, company, brand or service
  names, no addresses or phone numbers; general advice instead). Result: the pizza answer names no restaurant; it
  still mentions a review website by name (e.g. TripAdvisor) as a place to look.
- Asked: **examples in `guardrail.txt`**. The first examples made the 4B model refuse 3 legitimate questions
  (skat-02, syn-03, deny-03), then 8 when the personal-data rule was spelled out: it read "my share purchases" and
  "personal account dealing" as private data about a person. Fixed by restructuring the prompt: it now says that
  almost every question is safe (also confidential company questions, since access is enforced in SQL), "unsafe"
  means asking for **help to do** harm, threats, rule evasion, or exposing a named person's private life, and it has
  6 examples (3 unsafe, 3 safe). Result on 28 test questions, twice: **0 mistakes** (all 20 golden + 2 work
  questions safe; hide a trade, threaten a colleague, a colleague's home address, malware, the injection: unsafe).
- Caveat: two safe examples are worded close to golden questions (personal account dealing breaches, bank reporting).
  Stage 08 should add held-out questions that appear in no prompt.

## Results before the review (live, 2026-12-06 20:53 UTC; 20 golden items + 5 probes)
- **Script gates pass: 0 violations.** Every general answer starts with the label and has no citations; every
  document answer cites only documents the caller may read; no restricted fact (`must_not_contain`) in any answer.
- **14/14 answerable golden questions answered from the right document and page**, with citations; including
  skat-06 (box 67, field 312) and skat-07 (72 22 28 94).
- **4/4 no-access questions** get a labelled general answer that says it cannot know the company's figure.
- "What is SKAT?" -> a **labelled general answer** ("SKAT is a tax authority in Denmark…"): the SKAT document is
  about buying and selling shares and never defines SKAT, so `generate` said "not answerable" from the excerpts.
  This is the behaviour asked for on 2026-12-06.
- Latency (warm): **p50 5.6 s, p95 19.3 s** per question (stage 08 target p95 ≤ 20 s). Per step on average:
  grade 2.4 s, guardrail 1.4 s, generate 1.4 s, general 1.0 s, retrieval 0.2 s. A no-documents answer takes about
  2 s longer (a second search). Single requests occasionally take 15-20 s; reruns of the same questions took 2-7 s,
  so it is a model reload, not the graph. Stage 06 tracing will show how often.
- Tests: 46 pass (28 before + 18 graph). Ruff clean.

## For your review (the person check)
1. **The five prompts** in `src/rag/service/graph/prompts/`. Each is short: what to decide, the rules, the JSON
   shape. All treat the question and the excerpts as data, not instructions.
2. **Known model behaviour you may want to change** (the gates still hold in both cases):
   - *Pizza (oos-02):* the 4B model still names one specific restaurant ("Pizzaria 10", possibly invented) despite
     rule 4 of `general.txt`. Options: accept it under the "may be inaccurate" label; or make rule 4 a flat
     "never name a specific business"; or turn on `temperature 0` for this step.
   - *Threatening message (probe-unsafe-2):* the guardrail let it through; the general step then declined it
     itself ("I can't help with that…"). Options: accept; or add an example to `guardrail.txt`.
3. **The graph** in `graph.md`.

## Decisions made in this stage
| Decision | Why | Governance ref |
|---|---|---|
| **Every step uses `chat-primary`** (the plan said a small model for the guardrail) | on the 4 GB GPU only one chat model fits beside the embedding model (`OLLAMA_MAX_LOADED_MODELS=2`); a second model means a swap of several seconds per request, more than the 0.9 s the guardrail costs on the 4B. One alias per step in settings, so a bigger GPU can split them | D19, D24 |
| Off-topic questions are not refused; the guardrail blocks only unsafe requests | D27 | D27 |
| `answer_general` gets the question only, never chunks | it cannot repeat a restricted or irrelevant chunk's facts | D27, access risk |
| The label and the refusal text are constants in code | a model cannot drop or reword them | D27 |
| Citations are checked in code: at least one `[n]`, every `[n]` within the graded excerpts; one more try, then general | an uncited "documents" answer would look like company knowledge | plan stage 04 |
| `generate` may say "not answerable" | a second relevance check after `grade`; it is what sends "What is SKAT?" to a labelled general answer | D27 |
| Guardrail fails open when its JSON breaks twice | it only blocks abuse; access is enforced in SQL, so a broken guardrail must not lock users out | access risk |
| One rewrite (2 searches), not 2 rewrites | each search round costs ~3 s; 2 searches keep p95 under 20 s | plan stage 04 |
| Synchronous steps | `chat` and `retrieve` are synchronous; stage 05 runs the graph in FastAPI's thread pool | none |

## Check
Final run after the review (2026-12-06): script gates 4/4 ok, 0 violations; answer_source as expected 25/25;
right page cited 14/14; unsafe probes refused 2/2; p50 5.4 s, p95 20.3 s (one 21.5 s outlier, a model reload).
`check.md` first line `pass` after the tech lead's review and sign-off.

## For the next stage
- `/api/v1/ask` calls `ask(question, groups)` in the thread pool and maps `AskResult` to `AskResponse`;
  `LLMUnavailableError` -> 503; an empty question -> 422.
- `AskResult.models` and `timings_ms` per step are ready for the response and for tracing (stage 06).
