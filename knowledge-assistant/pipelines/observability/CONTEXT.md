# Observability pipeline - from traced questions to a dashboard the tech lead reads on the laptop or the phone

The flow in one line: **every `/ask` is a masked Langfuse trace (core 06) -> the trace says how it ended -> a
dashboard "Assistant operations" in Langfuse Cloud EU shows volume, latency, answer sources, models, errors,
tokens and eval scores.**

Plan of record: `../plans/langfuse_dashboard_icm_plan.md` (repo root); hosting of the dashboard D31 (Langfuse
Cloud EU, Hobby; self-hosting waits for a 16 GB+ server). Branch `langfuse-dashboard`, from `main`.

| Stage | Job | Check |
|---|---|---|
| 01_langfuse-project | the Langfuse project, keys, settings in `.env` | **built in core-ai-service `06_tracing`** (D31, accepted with that change; signed 2026-12-07) |
| 02_instrumentation | a trace per `/ask`, a span per step, masking, outage-safe | **built in core-ai-service `06_tracing`** (same) |
| [03_dashboard](stages/03_dashboard/CONTEXT.md) | the dashboard spec, the answer-outcome events it groups by, the dashboard built through the API | script `_tools/check_dashboard.py` + **person** opens it on the laptop and the phone, saves the views, signs |

A stage's contract (`stages/NN_*/CONTEXT.md`) is written from the plan's stage section. Paths are relative to the
workspace root (`knowledge-assistant/`), where every command runs.

**Done and signed:** `output/check.md` starts with `pass` **and** the tech lead has signed it off. Then the agent
records it in `../project_governance.md` and commits `stage(observability/03): ...`. When the plan is finished,
`langfuse-dashboard` goes to `main` by pull request (merge commit), and the deployer puts it live.
