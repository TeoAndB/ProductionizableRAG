"""Observability stage 03: the Langfuse dashboard "Assistant operations", built from `WIDGETS` (idempotent).

Run from knowledge-assistant/:
  .venv/bin/python _tools/dashboard.py            create or update the dashboard; print its link
  .venv/bin/python _tools/dashboard.py --dry-run  list the widgets, change nothing

What each widget means and how to read it: `_shared/dashboard.md` (one home). This file is its machine form;
`_tools/check_dashboard.py` fails if the two disagree on the widget names.

Uses Langfuse's dashboards API (`unstable` in SDK 5.3: it may change). Re-running updates the widgets in
place (matched by name) and resets the layout; it never deletes anything. Keys: `.env`, never printed.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rag.common.settings import Settings  # noqa: E402

DASHBOARD = "Assistant operations"
DESCRIPTION = (
    "How the knowledge assistant behaves: volume, latency, answer sources, models, errors, tokens, evals. "
    "Spec: knowledge-assistant/_shared/dashboard.md. Built by _tools/dashboard.py; edits in the UI are "
    "overwritten on the next build."
)
STEPS = [
    "ask",
    "guardrail",
    "retrieve",
    "grade",
    "rewrite",
    "generate",
    "validate_citations",
    "answer_general",
]
ANSWER_MODELS = ["generate.model", "answer_general.model"]  # the generations that write the answer
SCORES = ["hit_at_5", "source_correct", "access_leak", "faithfulness", "general_label_present"]
LIVE_ENVS = ["dev", "hosted"]  # not `eval` / `sdk-experiment` (stage 08 runs)
P95_TARGET_MS = 20_000  # core stage 08 / plan: p95 <= 20 s


def primary_model() -> str:
    """The deployment behind `chat-primary` (what `providedModelName` shows when no fallback happened)."""
    cfg = yaml.safe_load((ROOT / "infra/litellm/config.yaml").read_text())
    return next(m["litellm_params"]["model"] for m in cfg["model_list"] if m["model_name"] == "chat-primary")


def f_eq(column: str, value: str) -> dict[str, Any]:
    return {"column": column, "operator": "=", "value": value, "type": "string"}


def f_any(column: str, values: list[str], op: str = "any of") -> dict[str, Any]:
    return {"column": column, "operator": op, "value": values, "type": "stringOptions"}


ROOTS = [f_eq("name", "ask"), f_any("environment", LIVE_ENVS)]  # one per question
ANSWER_EVENTS = [
    f_eq("type", "EVENT"),
    {"column": "name", "operator": "starts with", "value": "answer.", "type": "string"},
]
TIME_SERIES = {"LINE_TIME_SERIES", "AREA_TIME_SERIES", "BAR_TIME_SERIES"}


@dataclass(frozen=True)
class Widget:
    name: str
    description: str
    chart: str  # DashboardWidgetChartType
    metrics: list[tuple[str, str]]  # (measure, aggregation)
    filters: list[dict[str, Any]]
    dims: list[str] = field(default_factory=list)
    view: str = "observations"
    place: tuple[int, int, int, int] = (0, 0, 6, 6)  # x, y, width, height on the 12-column grid
    row_limit: int | None = None


def widgets() -> list[Widget]:
    primary = primary_model()
    return [
        # Row 1: four numbers for the selected time range
        Widget(
            "Questions",
            "Questions asked (dev and hosted), one trace each.",
            "NUMBER",
            [("count", "count")],
            ROOTS,
            place=(0, 0, 3, 4),
        ),
        Widget(
            "p95 request latency (ms)",
            f"95th percentile of the whole /ask, in ms. Target <= {P95_TARGET_MS}.",
            "NUMBER",
            [("latency", "p95")],
            ROOTS,
            place=(3, 0, 3, 4),
        ),
        Widget(
            "Fallback answers",
            f"Answers written by a model other than the primary ({primary}).",
            "NUMBER",
            [("count", "count")],
            [
                f_any("name", ANSWER_MODELS),
                f_any("providedModelName", [primary], "none of"),
                f_any("environment", LIVE_ENVS),
            ],
            place=(6, 0, 3, 4),
        ),
        Widget(
            "Errors (503)",
            "Questions that failed: busy, models or knowledge base unavailable.",
            "NUMBER",
            [("count", "count")],
            [*ANSWER_EVENTS, f_eq("level", "ERROR"), f_any("environment", LIVE_ENVS)],
            place=(9, 0, 3, 4),
        ),
        # Row 2: volume and outcomes
        Widget(
            "Questions over time, by environment",
            "Questions per time bucket (pick 7 or 30 days: per day).",
            "BAR_TIME_SERIES",
            [("count", "count")],
            ROOTS,
            dims=["environment"],
            place=(0, 4, 6, 6),
        ),
        Widget(
            "Answer outcomes",
            "documents / general_knowledge / refused (D27), and the 503 errors.",
            "PIE",
            [("count", "count")],
            [*ANSWER_EVENTS, f_any("environment", LIVE_ENVS)],
            dims=["name"],
            place=(6, 4, 6, 6),
        ),
        # Row 3: latency
        Widget(
            "p95 request latency over time (ms)",
            f"Whole /ask, 95th percentile. Target <= {P95_TARGET_MS}.",
            "LINE_TIME_SERIES",
            [("latency", "p95")],
            ROOTS,
            place=(0, 10, 6, 6),
        ),
        Widget(
            "Latency per step (ms)",
            "p50 and p95 of each graph step; `ask` is the whole request.",
            "PIVOT_TABLE",
            [("latency", "p50"), ("latency", "p95"), ("count", "count")],
            [f_any("name", STEPS), f_eq("type", "SPAN"), f_any("environment", LIVE_ENVS)],
            dims=["name"],
            place=(6, 10, 6, 6),
            row_limit=20,
        ),
        # Row 4: models and problems
        Widget(
            "Model that wrote the answer",
            "A growing share that is not the primary model means it is failing.",
            "PIE",
            [("count", "count")],
            [f_any("name", ANSWER_MODELS), f_any("environment", LIVE_ENVS)],
            dims=["providedModelName"],
            place=(0, 16, 6, 6),
        ),
        Widget(
            "Problems over time",
            "503 errors (answer.busy / models_unavailable / kb_unavailable / error) and "
            "failed citation checks (validate_citations, then retried).",
            "BAR_TIME_SERIES",
            [("count", "count")],
            [
                f_any("level", ["WARNING", "ERROR"]),
                f_any("name", ["ask"], "none of"),
                f_any("environment", LIVE_ENVS),
            ],
            dims=["name"],
            place=(6, 16, 6, 6),
        ),
        # Row 5: cost and quality
        Widget(
            "Tokens over time, by environment",
            "Input + output tokens of every model call (evals included).",
            "BAR_TIME_SERIES",
            [("totalTokens", "sum")],
            [f_eq("type", "GENERATION")],
            dims=["environment"],
            place=(0, 22, 6, 6),
        ),
        Widget(
            "Eval scores per release",
            "Mean of each stage 08 score per release (hit@5, source_correct, "
            "access_leak must be 0, faithfulness).",
            "PIVOT_TABLE",
            [("value", "avg"), ("count", "count")],
            [f_any("name", SCORES)],
            dims=["traceRelease", "name"],
            view="scores-numeric",
            place=(6, 22, 6, 6),
            row_limit=50,
        ),
    ]


def query(
    w: Widget, start: datetime, end: datetime, extra: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    """The widget as a metrics-API query: the same numbers the dashboard shows for that time range."""
    q: dict[str, Any] = {
        "view": w.view,
        "dimensions": [{"field": d} for d in w.dims],
        "metrics": [{"measure": m, "aggregation": a} for m, a in w.metrics],
        "filters": [*w.filters, *(extra or [])],
        "fromTimestamp": start.isoformat(),
        "toTimestamp": end.isoformat(),
    }
    if w.chart in TIME_SERIES:
        q["timeDimension"] = {"granularity": "auto"}
    return q


def run_query(lf: Any, q: dict[str, Any]) -> list[dict[str, Any]]:
    return list(lf.api.metrics.metrics(query=json.dumps(q)).data)


def client() -> Any:
    from langfuse import Langfuse

    s = Settings()  # type: ignore[call-arg]
    if not (s.langfuse_public_key and s.langfuse_secret_key.get_secret_value()):
        raise SystemExit("LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY are not set in .env")
    return Langfuse(
        public_key=s.langfuse_public_key,
        secret_key=s.langfuse_secret_key.get_secret_value(),
        host=s.langfuse_host,
        tracing_enabled=False,  # this client only reads and configures
    )


def _all(list_fn: Any) -> list[Any]:
    items, page = [], 1
    while True:
        res = list_fn(page=page, limit=100)
        items += list(res.data)
        if page >= (getattr(res.meta, "total_pages", 1) or 1):
            return items
        page += 1


def build(lf: Any) -> tuple[str, dict[str, str]]:
    """Create or update every widget and the dashboard. Returns (dashboard id, widget name -> id)."""
    from langfuse.api.unstable.dashboard_widgets import (
        DashboardWidgetChartConfigInput,
        DashboardWidgetChartType,
        DashboardWidgetDimension,
        DashboardWidgetFilter,
        DashboardWidgetMetric,
        DashboardWidgetMetricAggregation,
        DashboardWidgetView,
    )
    from langfuse.api.unstable.dashboards import DashboardDefinition, DashboardPlacement_Widget

    api = lf.api.unstable
    existing = {w.name: w.id for w in _all(api.dashboard_widgets.list)}
    ids: dict[str, str] = {}
    for w in widgets():
        body: dict[str, Any] = {
            "name": w.name,
            "description": w.description,
            "view": DashboardWidgetView(w.view),
            "dimensions": [DashboardWidgetDimension(field=d) for d in w.dims],
            "metrics": [
                DashboardWidgetMetric(measure=m, agg=DashboardWidgetMetricAggregation(a))
                for m, a in w.metrics
            ],
            "filters": [DashboardWidgetFilter(**f) for f in w.filters],
            "chart_type": DashboardWidgetChartType(w.chart),
        }
        if w.row_limit:
            body["chart_config"] = DashboardWidgetChartConfigInput(row_limit=w.row_limit)
        if w.name in existing:
            ids[w.name] = api.dashboard_widgets.update(existing[w.name], **body).id
        else:
            ids[w.name] = api.dashboard_widgets.create(**body).id
    boards = [d for d in _all(api.dashboards.list) if d.name == DASHBOARD]
    board_id = boards[0].id if boards else api.dashboards.create(name=DASHBOARD, description=DESCRIPTION).id
    placements = [
        DashboardPlacement_Widget(
            id=f"tile-{i}",
            widget_id=ids[w.name],
            x=w.place[0],
            y=w.place[1],
            width=w.place[2],
            height=w.place[3],
        )
        for i, w in enumerate(widgets(), 1)
    ]
    api.dashboards.update(
        board_id, description=DESCRIPTION, definition=DashboardDefinition(widgets=placements)
    )
    return board_id, ids


def project_url(lf: Any, board_id: str) -> str:
    s = Settings()  # type: ignore[call-arg]
    project = lf.api.projects.get().data[0].id
    return f"{s.langfuse_host.rstrip('/')}/project/{project}/dashboards/{board_id}"


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--dry-run", action="store_true", help="list the widgets, change nothing")
    args = p.parse_args()
    if args.dry_run:
        for w in widgets():
            print(f"{w.name:40} {w.chart:17} {w.view}")
        return 0
    lf = client()
    board_id, ids = build(lf)
    print(f"{DASHBOARD}: {len(ids)} widgets -> {project_url(lf, board_id)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
