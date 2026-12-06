# 04_agent-graph - from a question to a labelled answer

One job: a LangGraph graph that screens the question, searches only what the caller may read, keeps the relevant
chunks, and answers either from them with checked `[n]` citations or, when nothing relevant is found, from general
knowledge under the fixed D27 label.

## Inputs
- Working (this run): `pipelines/core-ai-service/stages/03_retrieval/output/report.md`
- Reference (every run): `../plans/core_ai_service_icm_plan.md` (stage 04 and "Answer sources", D27)
- Reference (every run): `_shared/coding-standards.md`
- Reference (every run): `_shared/models.md` (aliases; one chat model fits on the GPU next to the embedder)
- Reference (every run): `src/rag/service/retrieval.py`, `src/rag/common/llm.py`
- Reference (once, as a pattern): `../production-agentic-rag-course/src/services/agents/` (state, nodes, graph)

Do NOT load: the API routes (stage 05), Langfuse (stage 06), the ingestion stages.

## Process
1. If an input is missing or empty, stop and say which.
2. `src/rag/service/graph/`: `state.py` (state, structured outputs, `AskResult`, the D27 label), `prompts/*.txt`
   (one per step), `structured.py` (JSON mode, Pydantic validation, one retry), `workflow.py` (steps, routing,
   `ask()`).
3. Steps: `guardrail` (unsafe only), `retrieve` (stage 03), `grade`, `rewrite` (once), `generate` (JSON with `[n]`),
   `validate_citations` (one more try, then general), `answer_general` (label added by code, no chunks), `refuse`.
4. `tests/unit/graph/test_graph.py`: every route with a fake model and fake retrieval.

## Outputs
- `graph.md` -> `output/` (Mermaid diagram and prompt versions)
- `report.md` -> `output/`
- `check.md` -> `output/`

## Check
Run `.venv/bin/python _tools/check_graph.py`: ruff and unit tests; the graph exported; a live run on the 20 golden
items and 5 probes where code-enforced rules must hold on every answer (D27 label and no citations on general
answers, citations only to readable documents, no `must_not_contain` phrase). Model quality is reported, not gated
(stage 08 gates it). Writes `check.md` as `provisional: awaiting human review`. Then a **person** (the tech lead)
reads the prompts and `graph.md` and signs the stage off.
