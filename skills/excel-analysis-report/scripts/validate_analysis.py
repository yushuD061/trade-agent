"""Validate analysis.json gates before the offline report is rendered."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ALLOWED_PRESENTATION = {"sections", "visible", "chart_overrides", "colors"}
METRIC_FIELDS = {
    "comparison_label", "comparison_value", "change_abs", "change_rate", "change_display",
    "business_meaning", "primary_driver", "decision_signal", "confidence", "source",
}
CHART_FIELDS = {"title", "subtitle_conclusion", "type", "reference_lines", "annotations", "layout"}
HEX_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")


def validate_analysis_data(data: dict) -> dict:
    """Return the complete hard-gate result for one analysis package."""
    if not isinstance(data, dict):
        return {"valid": False, "errors": ["analysis package must be a JSON object"], "open_questions_count": 0, "open_questions": []}
    errors = []
    for key in ("meta", "questions", "facts", "metrics", "conclusions", "diagnoses", "details", "notes", "open_questions"):
        if key not in data:
            errors.append(f"missing {key}")
    metrics = {m.get("id") for m in data.get("metrics", [])}
    diagnoses = {d.get("id") for d in data.get("diagnoses", [])}
    open_questions = data.get("open_questions", [])
    if not isinstance(open_questions, list):
        errors.append("open_questions must be an array")
        open_questions = []
    if open_questions:
        for index, question in enumerate(open_questions, 1):
            identity = question.get("id") or f"#{index}"
            text = question.get("text") or "未提供问题文本"
            errors.append(f"unresolved open question {identity}: {text}")
    metric_list = data.get("metrics", [])
    if not 4 <= len(metric_list) <= 6:
        errors.append("metrics must contain 4 to 6 business-relevant cards")
    for metric in metric_list:
        missing = [key for key in METRIC_FIELDS if key not in metric]
        if missing:
            errors.append(f"metric {metric.get('id')} lacks fields: {', '.join(sorted(missing))}")
        if not metric.get("business_meaning") or not metric.get("primary_driver") or not metric.get("decision_signal"):
            errors.append(f"metric {metric.get('id')} lacks business meaning, driver, or decision signal")
        if not metric.get("source"):
            errors.append(f"metric {metric.get('id')} lacks source")
    question_count = len(data.get("questions", []))
    covered = sum(q.get("status") == "covered" for q in data.get("questions", []))
    if question_count and covered / question_count < 0.8:
        errors.append("key-question coverage below 80%")
    for fact in data.get("facts", []):
        if not fact.get("source"):
            errors.append(f"fact {fact.get('id')} lacks source")
    for c in data.get("conclusions", []):
        if not c.get("metric_ids") or not set(c.get("metric_ids", [])) <= metrics:
            errors.append(f"conclusion {c.get('id')} lacks valid metrics")
        if not c.get("counter_signal"):
            errors.append(f"conclusion {c.get('id')} lacks counter_signal")
        if not set(c.get("diagnosis_ids", [])) <= diagnoses:
            errors.append(f"conclusion {c.get('id')} references unknown diagnosis")
        if len([item for item in c.get("diagnosis_ids", []) if item in diagnoses]) < 2:
            errors.append(f"conclusion {c.get('id')} must reference at least two diagnoses")
    for d in data.get("diagnoses", []):
        if not d.get("direction") or not d.get("reason"):
            errors.append(f"diagnosis {d.get('id')} is incomplete")
        if d.get("conclusion_id") not in {item.get("id") for item in data.get("conclusions", [])}:
            errors.append(f"diagnosis {d.get('id')} references unknown conclusion")
    for detail in data.get("details", []):
        chart = detail.get("chart", {})
        missing = [key for key in CHART_FIELDS if key not in chart]
        if missing:
            errors.append(f"detail {detail.get('id')} chart lacks fields: {', '.join(sorted(missing))}")
            continue
        if not chart.get("title") or not chart.get("subtitle_conclusion"):
            errors.append(f"detail {detail.get('id')} chart lacks title or subtitle conclusion")
        if not chart.get("reference_lines"):
            errors.append(f"detail {detail.get('id')} chart lacks reference lines")
        if not chart.get("annotations"):
            errors.append(f"detail {detail.get('id')} chart lacks annotations")
        if not detail.get("source"):
            errors.append(f"detail {detail.get('id')} lacks source")
        if not detail.get("metric_ids") or not set(detail.get("metric_ids", [])) <= metrics:
            errors.append(f"detail {detail.get('id')} lacks valid metrics")
        for series in chart.get("series", []):
            color = series.get("color")
            if color and not HEX_COLOR.fullmatch(str(color)):
                errors.append(f"detail {detail.get('id')} chart contains invalid series color")
        layout = chart.get("layout", {})
        if layout.get("desktop") != "chart-left-analysis-right":
            errors.append(f"detail {detail.get('id')} chart must use desktop left-chart/right-analysis layout")
        if layout.get("chart_ratio") != 58 or layout.get("analysis_ratio") != 42:
            errors.append(f"detail {detail.get('id')} chart layout must be 58/42")
        if not 260 <= layout.get("height", 0) <= 320:
            errors.append(f"detail {detail.get('id')} chart height must be 260 to 320")
    if any("所以" in str(c.get("text", "")) for c in data.get("conclusions", [])):
        errors.append("conclusions must not use the banned connective '所以'")
    presentation = data.get("presentation", {})
    if not set(presentation) <= ALLOWED_PRESENTATION:
        errors.append("presentation contains unsupported fields")
    for name, color in presentation.get("colors", {}).items():
        if not HEX_COLOR.fullmatch(str(color)):
            errors.append(f"presentation color {name} must be a six-digit hex color")
    return {
        "valid": not errors,
        "errors": errors,
        "open_questions_count": len(open_questions),
        "open_questions": [
            {"id": item.get("id"), "text": item.get("text")} for item in open_questions
        ],
    }


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: validate_analysis.py ANALYSIS.json", file=sys.stderr)
        return 2
    path = Path(sys.argv[1])
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        print(json.dumps({"valid": False, "errors": [f"invalid JSON: {exc}"]}, ensure_ascii=False))
        return 1
    result = validate_analysis_data(data)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
