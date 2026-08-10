from __future__ import annotations

import math
from statistics import fmean
from typing import Any, Iterable


THRESHOLDS = {
    "hit_at_5": (">=", 0.8),
    "faithfulness": (">", 0.8),
    "answer_relevancy": (">", 0.8),
    "context_recall": (">", 0.7),
}


def summarize(
    retrieval_rows: Iterable[dict[str, Any]],
    ragas_rows: Iterable[dict[str, Any]] = (),
    *,
    judge_model: str | None = None,
) -> dict[str, Any]:
    retrieval = list(retrieval_rows)
    ragas = list(ragas_rows)
    generation = {
        name: _metric_summary(ragas, name)
        for name in ("faithfulness", "answer_relevancy", "context_recall")
    }
    metrics = {
        "hit_at_3": _mean(retrieval, "hit_at_3"),
        "hit_at_5": _mean(retrieval, "hit_at_5"),
        "mrr_at_5": _mean(retrieval, "reciprocal_rank_at_5"),
    }
    gate_values = {
        "hit_at_5": metrics["hit_at_5"],
        **{name: details["mean"] for name, details in generation.items()},
    }
    gates = {
        name: _gate(gate_values[name], operator, threshold)
        for name, (operator, threshold) in THRESHOLDS.items()
    }
    generation_complete = bool(ragas) and all(
        details["valid_count"] == len(retrieval) for details in generation.values()
    )
    return {
        "samples": len(retrieval),
        "pipeline_errors": sum(bool(row.get("error")) for row in retrieval),
        "retrieval": metrics,
        "generation": {
            "framework": "ragas",
            "judge_model": judge_model,
            "evaluated_rows": len(ragas),
            **generation,
        },
        "quality_gates": gates,
        "generation_complete": generation_complete,
        "overall_pass": (
            all(bool(gate["passed"]) for gate in gates.values())
            if generation_complete else None
        ),
    }


def _metric_summary(rows: list[dict[str, Any]], name: str) -> dict[str, Any]:
    values = [
        float(row[name]) for row in rows
        if _is_number(row.get(name))
    ]
    return {
        "mean": round(fmean(values), 6) if values else None,
        "valid_count": len(values),
        "failure_count": len(rows) - len(values),
    }


def _mean(rows: list[dict[str, Any]], name: str) -> float | None:
    values = [float(row[name]) for row in rows if _is_number(row.get(name))]
    return round(fmean(values), 6) if values else None


def _is_number(value: object) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _gate(value: float | None, operator: str, threshold: float) -> dict[str, Any]:
    if value is None:
        passed = None
    elif operator == ">=":
        passed = value >= threshold
    else:
        passed = value > threshold
    return {"value": value, "operator": operator, "threshold": threshold, "passed": passed}
