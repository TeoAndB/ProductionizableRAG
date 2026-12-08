# Dashboard - "Assistant operations" in Langfuse (observability stage 03, D31)

One home for what the dashboard shows and how to read it. Its machine form is `_tools/dashboard.py`
(`WIDGETS`), which builds it through Langfuse's dashboards API; `_tools/check_dashboard.py` fails if the
widget names here and there differ.

- **Where:** Langfuse Cloud **EU** (`https://cloud.langfuse.com`), project `knowledge-assistant`, Dashboards ->
  **Assistant operations**. Sign in with your own login (2FA); it opens on the laptop and on the phone.
- **Rebuild** (after changing a widget): `.venv/bin/python _tools/dashboard.py`. Changes made in the Langfuse UI
  are overwritten by the next build: change the code and this file instead.
- **Time range:** the dashboard's date picker. Pick 7 or 30 days for per-day bars (the Hobby plan keeps 30 days).

## What the numbers are built from

Every `/ask` is one trace (core stage 06, `src/rag/service/tracing.py`):

| Part | Name | What the dashboard uses |
|---|---|---|
| root span | `ask` | one per question; its latency is the whole request; `environment` = `dev` or `hosted`; `release` = git commit |
| step spans | `guardrail`, `retrieve`, `grade`, `rewrite`, `generate`, `validate_citations`, `answer_general`, `refuse` | latency per step |
| generations | `<step>.model` | `providedModelName` = the model that actually answered; tokens |
| outcome event | `answer.documents`, `answer.general_knowledge`, `answer.refused` | how the question was answered (D27) |
| error event (level ERROR) | `answer.busy`, `answer.models_unavailable`, `answer.kb_unavailable`, `answer.error` | why it ended in a 503; the root `ask` is ERROR too |
| level WARNING | `validate_citations` | the answer cited an excerpt that does not exist; the graph retried |

Nothing here carries content: events and levels are names only, and restricted text is masked before export (D31).

Environments: `dev` (the laptop, port 8000 in dev mode, and the checks) and `hosted` (the phone link). Stage 08 eval
runs write their own traces as `sdk-experiment`/`eval`, which the live widgets leave out; the questions they send
through `/ask` do show as `dev`.

## Widgets

| Widget | Chart | Counts | How to read it |
|---|---|---|---|
| Questions | number | root `ask` traces, dev + hosted | volume in the selected range |
| p95 request latency (ms) | number | p95 of `ask` latency | target <= 20,000 ms (core stage 08); the first question after a start loads the model (up to ~90 s) |
| Fallback answers | number | `generate.model` / `answer_general.model` generations whose model is not the primary (`ollama_chat/kb-qwen3-4b`) | should be 0; above 0 means the primary model failed and LiteLLM fell back |
| Errors (503) | number | `answer.*` events at level ERROR | should be 0; see "Problems over time" for which kind |
| Questions over time, by environment | bars | root `ask` per time bucket, split dev / hosted | who is using it, and when |
| Answer outcomes | pie | `answer.*` events by name | `documents` (cited answers), `general_knowledge` (not found in the documents: a gap, or no access), `refused` (unsafe), and the errors |
| p95 request latency over time (ms) | line | p95 of `ask` per bucket | a step up after a release or a model change is a regression |
| Latency per step (ms) | table | p50, p95, count per step span | where time goes; `generate` and `guardrail` are model calls, `retrieve` is embed + SQL |
| Model that wrote the answer | pie | answer-writing generations by model | almost all `ollama_chat/kb-qwen3-4b`; a rising share of `qwen2.5:1.5b` or `qwen3:1.7b` means the primary is failing (VRAM, crashes) |
| Problems over time | bars | spans and events at level WARNING or ERROR, by name | `validate_citations` = failed citation checks (answer retried); `answer.busy` = more questions than answer slots; `answer.models_unavailable` / `answer.kb_unavailable` = a container down |
| Tokens over time, by environment | bars | sum of input + output tokens of every generation | load on the GPU; evals included (their own environment) |
| Eval scores per release | table | mean of each stage 08 score per `release` | `hit_at_5` and `source_correct` high, `access_leak` must be 0, `faithfulness` near 1; compare releases |

## Saved views (set up once by hand: Langfuse has no API for them)

In the Langfuse **Traces** table (and Observations for the last), set the filters, then *Save view* with the name:

| View | Table | Filters |
|---|---|---|
| slow requests | Traces | Name = `ask`; Latency > 20 s |
| general answers | Traces | Name = `ask`; Tags any of `source:general_knowledge` (questions the documents did not answer: gaps to fill) |
| fallbacks | Observations | Type = Generation; Name any of `generate.model`, `answer_general.model`; Model none of `ollama_chat/kb-qwen3-4b` |
| errors | Traces | Name = `ask`; Level = Error (tags `error:<why>` say why) |

## Not on the dashboard (known gaps)

- `401` (not logged in) and `429` (login lockout) never reach `/ask`, so they are not traced: see the `api` logs.
- Alerts (e-mail when p95 or the fallback share crosses a line): later, if the plan in use offers them.
- Self-hosting: later, on a server with 16 GB or more (plan section 4); this file stays the spec.
