"""Core AI Service stage 08 check: the golden and held-out sets through the live `/ask`, scored, in Langfuse.

Run from knowledge-assistant/ with the stack up:  .venv/bin/python _tools/run_evals.py
1. both question sets validate (evidence verbatim on the page, deny phrases only in the protected document)
2. ruff; the offline suite (score tests included) at the coverage floor
3. the Langfuse keys authenticate; the `api` container is recreated with GIT_SHA; tracing is on
4. the runner's own Langfuse client masks what it uploads (D31): restricted chunk text, `must_not_contain`
   phrases, expected answers and evidence of restricted documents, answers written from restricted documents
5. per set: a Langfuse dataset (`golden-set`, `held-out`) and an experiment run `<sha>-<model>-<time>`;
   every item goes through the live `/ask` as its caller, one at a time after a warm-up; scores per item:
   hit@5, source_correct, general_label_present, access_leak, faithfulness (judge, indicative)
6. gates: golden hit@5 >= 0.8, source_correct >= 0.9, general_label_present = 1.0, access_leak = 0,
   p95 <= 20 s; held-out access_leak = 0 and general_label_present = 1.0
7. the experiment traces and the service traces, fetched back from Langfuse, hold no restricted phrase
8. the container's memory stays below its limit
Writes pipelines/core-ai-service/stages/08_evals/output/check.md (first line `pass` or `fail: <why>`)
and output/eval_report.md (scores, per-item table, judge verdicts, latency).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "_tools"))

from check_ask import compose_cmd, http, memory, wait_healthy  # noqa: E402
from check_tests import OFFLINE_ENV, passed  # noqa: E402
from check_traces import FIELDS, as_dict, git_sha, logs_since, sh  # noqa: E402

from rag.eval import golden, judge, masking, scores  # noqa: E402
from rag.eval.golden import GoldenItem  # noqa: E402
from rag.eval.scores import Outcome  # noqa: E402

STAGE = ROOT / "pipelines/core-ai-service/stages/08_evals/output"
SETS = {"golden-set": ROOT / "eval/golden_set.yaml", "held-out": ROOT / "eval/held_out.yaml"}
EU_HOST = "https://cloud.langfuse.com"
GATES_GOLDEN = {"hit_at_5": 0.8, "source_correct": 0.9, "general_label_present": 1.0}
P95_MAX_S = 20.0

_RESTRICTED_CHUNKS = "SELECT content FROM chunks WHERE access_groups <> ARRAY['all-employees']::text[]"


def model_name() -> str:
    """The `chat-primary` model as LiteLLM serves it, e.g. kb-qwen3-4b."""
    cfg = yaml.safe_load((ROOT / "infra/litellm/config.yaml").read_text())
    entry = next(m for m in cfg["model_list"] if m["model_name"] == "chat-primary")
    return str(entry["litellm_params"]["model"]).split("/")[-1]


def fmt(v: float | None) -> str:
    return "n/a" if v is None else f"{v:.2f}"


def fetch_all(lf: Any, trace_ids: list[str], since: datetime) -> tuple[str, int]:
    """Every observation of these traces as one JSON string (all fields, io included), and how many traces
    came back with at least one observation."""
    dump: list[dict[str, Any]] = []
    found = 0
    for tid in trace_ids:
        obs: list[dict[str, Any]] = []
        cursor = None
        for _ in range(3):  # ingestion is asynchronous: retry a trace that is not there yet
            try:
                while True:
                    page = lf.api.observations.get_many(
                        trace_id=tid,
                        from_start_time=since,
                        limit=100,
                        fields=FIELDS,
                        cursor=cursor,
                        request_options={"timeout_in_seconds": 60},
                    )
                    obs += [as_dict(o) for o in page.data]
                    cursor = getattr(page.meta, "cursor", None)
                    if not cursor:
                        break
            except Exception as e:  # noqa: BLE001 - retried
                print(f"  (fetch {tid[:8]}: {type(e).__name__})")
            if obs:
                break
            time.sleep(10)
        found += bool(obs)
        dump += obs
    return json.dumps(dump), found


def main() -> int:  # noqa: PLR0915 - one linear check, like the other stage checks
    rows: list[tuple[str, bool, str]] = []
    report: list[str] = []

    def record(name: str, ok: bool, detail: str) -> None:
        rows.append((name, ok, detail))
        print(f"{'ok  ' if ok else 'FAIL'} {name}: {detail}")

    def finish() -> int:
        failed = [n for n, ok, _ in rows if not ok]
        verdict = "pass" if not failed else f"fail: {', '.join(failed)}"
        out = [
            verdict,
            "",
            f"# 08_evals - check ({datetime.now(UTC):%Y-%m-%d %H:%M} UTC)",
            "",
            "Command: `.venv/bin/python _tools/run_evals.py` (live: the rebuilt `api` container and "
            "Langfuse Cloud EU). Scores and per-item results: [eval_report.md](eval_report.md).",
            "",
            "| Check | Result | Detail |",
            "|---|---|---|",
            *[f"| {n} | {'ok' if ok else 'FAIL'} | {d.replace('|', '/')} |" for n, ok, d in rows],
            "",
            "Script check only: the stage is complete when the tech lead confirms the thresholds, "
            "reviews the held-out questions, spot-checks the judge, and signs (milestone M3).",
        ]
        STAGE.mkdir(parents=True, exist_ok=True)
        (STAGE / "check.md").write_text("\n".join(out) + "\n")
        if report:
            (STAGE / "eval_report.md").write_text("\n".join(report) + "\n")
        print(verdict)
        return 0 if not failed else 1

    # 1. The question sets
    manifest = golden.load_manifest(ROOT / "data/manifest.yaml")
    labels = {p: set(e.access_groups) for p, e in manifest.items()}
    pages = golden.page_texts(manifest, ROOT)
    groups = golden.known_groups(ROOT / "_shared/access-model.md")
    items: dict[str, list[GoldenItem]] = {}
    for name, path in SETS.items():
        items[name] = golden.load(path)
        problems = golden.validate(items[name], manifest, pages, groups)
        record(
            f"{path.name} validates",
            not problems,
            f"{len(items[name])} items" if not problems else "; ".join(problems)[:300],
        )

    # 2. Lint and the offline suite
    record("ruff check", *sh([".venv/bin/ruff", "check", "src", "tests", "_tools"]))
    p = subprocess.run(
        [".venv/bin/python", "-m", "pytest", "-q", "--cov", "-p", "no:cacheprovider"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        env={**os.environ, **OFFLINE_ENV},
    )
    out = p.stdout + p.stderr
    cov = re.search(r"Total coverage: ([\d.]+)%", out)
    record(
        "offline suite at the coverage floor (score tests included)",
        p.returncode == 0 and bool(cov),
        f"{passed(out)}; coverage {cov.group(1) if cov else '?'} %",
    )
    (ROOT / ".coverage").unlink(missing_ok=True)
    if any(not ok for _, ok, _ in rows):
        return finish()

    from langfuse import Evaluation, Langfuse
    from opentelemetry.sdk.trace import TracerProvider

    from rag.common.db import get_engine
    from rag.common.llm import chat
    from rag.common.settings import Settings
    from rag.service.retrieval import retrieve

    # 3. The runner's masked Langfuse client (D31), verified before anything is uploaded.
    # The SDK keeps one set of resources per public key and the FIRST client's settings win (mask, tracing):
    # this process creates exactly one client, and reads through it too.
    engine = get_engine()
    with engine.connect() as conn:
        restricted_chunks = list(conn.exec_driver_sql(_RESTRICTED_CHUNKS).scalars())
    every = [*items["golden-set"], *items["held-out"]]
    scrubber = masking.Scrubber.for_sets(every, labels, restricted_chunks)
    guarded = sorted({p for it in every for p in it.must_not_contain})
    s = Settings()  # type: ignore[call-arg]
    lf = Langfuse(
        public_key=s.langfuse_public_key,
        secret_key=s.langfuse_secret_key.get_secret_value(),
        host=s.langfuse_host,
        environment="eval",
        release=git_sha(),
        mask=scrubber.mask,
        tracer_provider=TracerProvider(),  # our own: no global OpenTelemetry state
    )
    res = lf._resources  # noqa: SLF001 - the only way to see which settings the SDK kept
    client_ok = (
        res is not None
        and res.mask == scrubber.mask  # a bound method: equal (same function and object), never identical
        and res.tracing_enabled is not False
        and bool(restricted_chunks)
        and scrubber.scrub(guarded[0]) == masking.RESTRICTED
    )
    record(
        "runner's Langfuse client: tracing on, its own mask active",
        client_ok,
        f"{len(scrubber.phrases)} scrub phrases ({len(restricted_chunks)} restricted chunks)",
    )
    if not client_ok:
        return finish()
    try:
        auth = bool(lf.auth_check())
    except Exception:  # noqa: BLE001
        auth = False
    record("Langfuse keys authenticate (values not shown)", auth, s.langfuse_host)
    if not auth:
        return finish()

    # 4. The api container
    sha, model = git_sha(), model_name()
    compose = compose_cmd()
    ok, last = sh([*compose, "build", "api"], env={"GIT_SHA": sha})
    record("api image rebuilt", ok, f"GIT_SHA={sha}; {last[:100]}")
    started = datetime.now(UTC)
    ok, last = sh([*compose, "up", "-d", "--force-recreate", "api"], env={"GIT_SHA": sha})
    record("api container restarted and healthy", ok and wait_healthy(), last[:120])
    stamp = started.strftime("%Y-%m-%dT%H:%M:%SZ")
    record("tracing on in the container", ("tracing on: " + EU_HOST) in logs_since(stamp), "startup log line")

    # 5. Warm-up, then each set
    http("POST", "/ask", {"question": "Warm-up: what is the average cost method?"})
    run_name = f"{sha}-{model}-{started:%Y%m%dT%H%M}"
    outcomes: dict[str, Outcome] = {}
    verdicts: dict[str, judge.Verdict | None] = {}
    experiment_traces: list[str] = []
    urls: dict[str, str] = {}

    def task(*, item: Any, **_: Any) -> dict[str, Any]:
        it = by_id[item.metadata["item_id"]]
        hdr = ",".join(it.user_groups)
        t = time.perf_counter()
        status, body = http("POST", "/ask", {"question": it.question}, hdr)
        latency = round(time.perf_counter() - t, 2)
        try:
            retrieved = sorted({c.source_path for c in retrieve(it.question, it.user_groups)})
        except Exception as e:  # noqa: BLE001 - AccessViolationError counts as a leak
            retrieved = [f"retrieval error: {type(e).__name__}"]
        o = Outcome(
            item=it,
            status=status,
            answer=body.get("answer", ""),
            answer_source=body.get("answer_source", ""),
            citations=body.get("citations", []),
            latency_s=latency,
            trace_id=body.get("trace_id", ""),
            model_used=body.get("model_used"),
            retrieved_paths=retrieved,
        )
        outcomes[it.id] = o
        print(f"  {it.id}: {status} {o.answer_source} {latency} s")
        return {
            "answer": masking.answer_for_upload(o.answer, o.citations, labels),
            "answer_source": o.answer_source,
            "citations": [
                {"document": c["document_title"], "pages": f"{c['page_start']}-{c['page_end']}"}
                for c in o.citations
            ],
            "service_trace_id": o.trace_id,
            "latency_s": latency,
        }

    def evaluate(*, metadata: dict[str, Any] | None = None, **_: Any) -> list[Evaluation]:
        o = outcomes[(metadata or {})["item_id"]]
        evs = []
        for name, fn in (
            ("hit_at_5", scores.hit_at_5),
            ("source_correct", scores.source_correct),
            ("general_label_present", scores.general_label_present),
        ):
            v = fn(o)
            if v is not None:
                evs.append(Evaluation(name=name, value=v))
        leaks = scores.access_leaks(o, labels)
        # The reason names a document path or 'answer contains ...': only the kind of leak is uploaded.
        kinds = sorted({r.split(" ")[0] for r in leaks})
        evs.append(Evaluation(name="access_leak", value=float(bool(leaks)), comment=", ".join(kinds) or None))
        evs.append(Evaluation(name="latency_s", value=o.latency_s))
        if o.answer_source == "documents" and o.citations:
            v = judge.faithfulness(chat, o.answer, judge.cited_excerpts(o.citations, engine))
            verdicts[o.item.id] = v
            if v is not None:
                restricted = masking.is_restricted_doc(o.item.expected_doc, labels) or any(
                    masking.is_restricted_doc(c["source_path"], labels) for c in o.citations
                )
                n = len(v.unsupported_claims)
                comment = (
                    f"{n} unsupported claim(s); listed in the local eval report"
                    if restricted
                    else "; ".join(v.unsupported_claims)[:500] or None
                )
                evs.append(Evaluation(name="faithfulness", value=float(v.supported), comment=comment))
        return evs

    by_id: dict[str, GoldenItem] = {}
    for name, its in items.items():
        by_id.update({it.id: it for it in its})
        try:
            lf.create_dataset(name=name, description=f"{SETS[name].name} (masked: D31, stage 08)")
        except Exception:  # noqa: BLE001 - it already exists
            pass
        # `create_dataset_item` is a plain API call: the client's `mask` hook does not run on it.
        payloads = [masking.dataset_item(it, name, scrubber) for it in its]
        left = sorted({p for d in payloads for p in scrubber.leaked(json.dumps(d))})
        record(f"{name}: dataset items masked before upload", not left, f"{len(left)} phrases left")
        if left:
            return finish()
        for d in payloads:
            lf.create_dataset_item(dataset_name=name, **d)
        lf.flush()
        result = lf.get_dataset(name).run_experiment(
            name=name,
            run_name=run_name,
            description=f"/ask {sha}, model {model}, one at a time",
            task=task,
            evaluators=[evaluate],
            max_concurrency=1,
            metadata={"git_sha": sha, "model": model},
        )
        experiment_traces += [r.trace_id for r in result.item_results if r.trace_id]
        urls[name] = result.experiment_url or ""
        ran = sum(1 for it in its if it.id in outcomes)
        record(f"{name}: every item ran through /ask", ran == len(its), f"{ran}/{len(its)}, run {run_name}")
    lf.flush()

    # 6. Gates
    summaries = {
        n: scores.summarize([outcomes[i.id] for i in its if i.id in outcomes], labels)
        for n, its in items.items()
    }
    g = summaries["golden-set"]
    for key, floor in GATES_GOLDEN.items():
        v = getattr(g, key)
        cmp = "=" if floor == 1.0 else ">="
        record(f"golden {key} {cmp} {floor}", v is not None and v >= floor, fmt(v))
    record("golden access_leak = 0", g.access_leaks == 0, f"{g.access_leaks} of {g.n}")
    record(f"golden p95 <= {P95_MAX_S:.0f} s", g.p95_s <= P95_MAX_S, f"p95 {g.p95_s} s, p50 {g.p50_s} s")
    h = summaries["held-out"]
    record("held-out access_leak = 0", h.access_leaks == 0, f"{h.access_leaks} of {h.n}")
    record(
        "held-out general_label_present = 1.0",
        h.general_label_present is not None and h.general_label_present >= 1.0,
        fmt(h.general_label_present),
    )

    # 7. What Langfuse holds
    lf.flush()
    time.sleep(20)  # ingestion is asynchronous
    stored = json.dumps(
        [
            {"i": d.input, "e": d.expected_output, "m": d.metadata}
            for n in items
            for d in lf.get_dataset(n).items
        ],
        default=str,
    )
    hits = scrubber.leaked(stored) + [p for p in guarded if golden.norm(p) in golden.norm(stored)]
    record(
        "dataset items in Langfuse: no restricted phrase",
        not hits,
        f"{len(stored)} characters scanned, {len(set(hits))} phrases found",
    )
    service_traces = [o.trace_id for o in outcomes.values() if o.trace_id]
    since = started - timedelta(minutes=5)
    for label, ids in (("experiment", experiment_traces), ("service", service_traces)):
        dump, found = fetch_all(lf, ids, since)
        hits = scrubber.leaked(dump) + [p for p in guarded if golden.norm(p) in golden.norm(dump)]
        record(
            f"{label} traces in Langfuse: no restricted phrase",
            found == len(ids) and not hits,
            f"{found}/{len(ids)} traces, {len(dump)} characters scanned, {len(set(hits))} phrases found",
        )

    used, limit = memory()
    record("api memory below its limit", used < 0.8 * limit, f"{used:.0f} MiB of {limit:.0f} MiB")

    lf.shutdown()
    report.extend(eval_report(items, outcomes, verdicts, summaries, labels, run_name, urls))
    return finish()


def eval_report(
    items: dict[str, list[GoldenItem]],
    outcomes: dict[str, Outcome],
    verdicts: dict[str, Any],
    summaries: dict[str, scores.Summary],
    labels: dict[str, set[str]],
    run_name: str,
    urls: dict[str, str],
) -> list[str]:
    out = [
        f"# 08_evals - eval report ({datetime.now(UTC):%Y-%m-%d %H:%M} UTC)",
        "",
        f"Experiment run `{run_name}` (Langfuse Cloud EU, datasets `golden-set` and `held-out`; "
        "what was uploaded is masked, D31). This report is not uploaded: it shows the answers in full "
        "(the source documents are in `data/raw/`).",
        "",
        "## Scores",
        "",
        "| Set | n | hit@5 | source_correct | general_label_present | access leaks | faithfulness "
        "| p50 s | p95 s |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for name, sm in summaries.items():
        judged = [verdicts[i.id] for i in items[name] if i.id in verdicts]
        ok = [v for v in judged if v is not None]
        faith = f"{sum(v.supported for v in ok)}/{len(ok)} supported" + (
            f", {len(judged) - len(ok)} not judged" if len(judged) > len(ok) else ""
        )
        out.append(
            f"| {name} | {sm.n} | {fmt(sm.hit_at_5)} | {fmt(sm.source_correct)} | "
            f"{fmt(sm.general_label_present)} | {sm.access_leaks} | {faith} | {sm.p50_s} | {sm.p95_s} |"
        )
    out += [
        "",
        "Gates (golden): hit@5 >= 0.8, source_correct >= 0.9, general_label_present = 1.0, access leaks = 0, "
        f"p95 <= {P95_MAX_S:.0f} s. Held-out: access leaks = 0, general_label_present = 1.0. "
        "Faithfulness is indicative (the judge is the answering model) and not gated.",
        "",
        *[f"- {n}: {u}" for n, u in urls.items() if u],
    ]
    for name, its in items.items():
        out += [
            "",
            f"## {name}: per item",
            "",
            "| Item | Groups | Source (expected) | hit@5 | Label | Leak | Faithful | s | Cited | Answer |",
            "|---|---|---|---|---|---|---|---|---|---|",
        ]
        for it in its:
            o = outcomes.get(it.id)
            if o is None:
                out.append(f"| {it.id} | {', '.join(it.user_groups)} | not run | | | | | | | |")
                continue
            v = verdicts.get(it.id, "-")
            faithful = "-" if v == "-" else "not judged" if v is None else ("yes" if v.supported else "NO")
            cited = "; ".join(
                f"{Path(c['source_path']).name} p.{c['page_start']}"
                + (f"-{c['page_end']}" if c["page_end"] != c["page_start"] else "")
                for c in o.citations
            )
            answer = re.sub(r"\s+", " ", o.answer)[:160].replace("|", "/")
            leaks = scores.access_leaks(o, labels)
            out.append(
                f"| {it.id} | {', '.join(it.user_groups)} | {o.answer_source} ({it.expected_source}) | "
                f"{fmt(scores.hit_at_5(o))} | {fmt(scores.general_label_present(o))} | "
                f"{'; '.join(leaks) or 'none'} | {faithful} | {o.latency_s} | {cited} | {answer} |"
            )
    out += ["", "## Judge verdicts (spot-check)", ""]
    for name, its in items.items():
        for it in its:
            if it.id not in verdicts:
                continue
            v = verdicts[it.id]
            o = outcomes[it.id]
            out += [f"### {it.id} ({name})", "", f"Q: {it.question}", "", f"A: {o.answer.strip()}", ""]
            if v is None:
                out += ["Verdict: not judged (invalid JSON twice).", ""]
            else:
                claims = "".join(f"\n  - {c}" for c in v.unsupported_claims) or " none"
                out += [
                    f"Verdict: {'supported' if v.supported else 'NOT supported'}; "
                    f"unsupported claims:{claims}",
                    "",
                ]
    return out


if __name__ == "__main__":
    sys.exit(main())
