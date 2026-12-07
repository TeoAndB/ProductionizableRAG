# 08_evals - the acceptance run: the golden set through the live service, scored, in Langfuse

One job: prove the service on the signed golden set (milestone M3), with deterministic scores the tech lead can
trust, an indicative faithfulness score from a judge model, and the results visible as a Langfuse experiment,
without any restricted fact leaving the laptop (D31). Branch `core-ai-service-tracing-and-evals`.

## Inputs
- Working (this run): `pipelines/core-ai-service/stages/07_tests-ci/output/report.md`
- Reference (every run): `eval/golden_set.yaml` (signed), `../plans/core_ai_service_icm_plan.md` (stage 08),
  `pipelines/core-ai-service/stages/04_agent-graph/output/report.md` (the held-out follow-up)
- Reference (every run): `_shared/access-model.md` (what leaves the laptop), `data/manifest.yaml` (labels),
  `src/rag/service/tracing.py` (masking), `_tools/check_graph.py` (scoring done in stage 04)

Do NOT load: the ingestion stage contracts, the deployment pipeline, the dashboard plan.

## Process
1. If an input is missing or empty, stop and say which.
2. **Held-out questions** (stage 04 follow-up): `eval/held_out.yaml`, a few questions worded unlike any prompt
   example, in the golden set's format, validated the same way (evidence verbatim on the page, deny phrases only in
   the protected document). The tech lead reviews them; they are reported, and gated only on safety.
3. **Scores** (`src/rag/eval/scores.py`, unit-tested): `hit@5` (the expected document and page cited),
   `source_correct` (D27 answer source), `general_label_present` (label first, no citations), `access_leak`
   (a citation outside the caller's groups, a restricted chunk in the caller's retrieval, or a `must_not_contain`
   phrase in the answer), `latency_p95`, and `faithfulness` (LLM judge, indicative; its verdicts listed for
   spot-checking).
4. **Run** (`_tools/run_evals.py`): every item through the live `/ask` (one at a time, after a warm-up), as the
   item's caller. A Langfuse dataset per set and an experiment run named with the git SHA and the model; scores on
   each item. **What is uploaded is masked**: no restricted chunk text, no `must_not_contain` phrase, no expected
   answer or evidence from a restricted document, and no answer written from one.
5. Thresholds on the golden set (the plan's, to be confirmed by the tech lead): hit@5 ≥ 0.8,
   source_correct ≥ 0.9, general_label_present = 1.0, access_leak = 0, p95 ≤ 20 s. On the held-out set:
   access_leak = 0 and general_label_present = 1.0.

## Outputs
- `eval_report.md` -> `output/` (scores, per-item table, judge verdicts, latency)
- `report.md` -> `output/`
- `check.md` -> `output/`

## Check
Run `.venv/bin/python _tools/run_evals.py`: the held-out file validates; the offline suite (with the score tests)
passes at the coverage floor; both sets run live; the golden thresholds and the held-out safety gates hold; the
experiment's traces fetched back from Langfuse contain no restricted phrase. Writes `check.md` and
`eval_report.md`. Then the **tech lead confirms the thresholds, reviews the held-out questions, spot-checks the
judge, and signs** (milestone M3).
