"""Render one gated, static, fully offline HTML report."""
from __future__ import annotations

import html
import json
import sys
from pathlib import Path

from validate_analysis import validate_analysis_data

SECTIONS = ["conclusions", "diagnosis", "kpis", "details", "notes"]
LABELS = {"conclusions": "结论", "diagnosis": "可能性诊断", "kpis": "主要指标", "details": "具体分析", "notes": "口径与注释"}

STYLE = r"""
:root{--ink:#17211f;--muted:#61706b;--paper:#f4f6f3;--surface:#fff;--line:#dbe2dc;--primary:__PRIMARY__;--accent:__ACCENT__}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font-family:"Segoe UI","Microsoft YaHei",sans-serif;line-height:1.55}main{max-width:1180px;margin:auto;padding:24px 20px 64px}header{border-bottom:1px solid var(--line);padding:22px 0 20px;margin-bottom:18px}h1{font-size:34px;line-height:1.16;margin:0 0 8px;letter-spacing:0}h2{font-size:22px;margin:0}h3{font-size:17px;margin:0 0 8px}p{margin:6px 0 12px}.eyebrow,.meta-line,.source-note,.muted{color:var(--muted);font-size:13px}.report-section{padding:22px 0;border-bottom:1px solid var(--line)}.section-head{margin-bottom:14px}.item{background:var(--surface);border:1px solid var(--line);border-radius:6px;padding:15px 17px;margin:10px 0}.kpi-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}.kpi{background:var(--surface);border-top:3px solid var(--primary);padding:13px 15px;border-radius:5px;min-height:220px;display:flex;flex-direction:column}.kpi-label{color:var(--muted);font-size:13px}.kpi-value{font-size:28px;font-weight:700;margin:7px 0}.kpi-value small{font-size:13px;font-weight:400;margin-left:5px;color:var(--muted)}.kpi-change{font-weight:600;color:var(--accent);margin:2px 0 4px}.kpi-compare{font-size:12px;color:var(--muted);margin-bottom:9px}.kpi-meaning{font-weight:600;margin:0 0 9px}.kpi-context{display:grid;grid-template-columns:42px 1fr;gap:5px 8px;margin:auto 0 0;font-size:12px}.kpi-context dt{color:var(--muted)}.kpi-context dd{margin:0}.meta-line{margin-top:12px}ul{margin:4px 0 8px;padding-left:20px}li{margin:7px 0}em{font-style:normal;color:var(--muted);font-size:12px;margin-left:5px}.counter{border-left:3px solid var(--accent);padding-left:10px}.detail{padding:17px}.chart-heading{font-weight:600;margin:13px 0 4px}.chart-subtitle{font-weight:600;color:var(--primary);margin:2px 0 12px}.detail-grid{display:grid;grid-template-columns:minmax(0,58fr) minmax(260px,42fr);gap:22px;align-items:start}.chart-side{min-width:0}.chart-wrap{width:100%;overflow:hidden}svg{width:100%;height:auto;display:block;background:#fbfcfa;border:1px solid var(--line);border-radius:4px}.axis{stroke:#8c9b95;stroke-width:1}.grid{stroke:#e7ece8;stroke-width:1}.axis-label{fill:var(--muted);font-size:11px}.legend{display:flex;gap:14px;flex-wrap:wrap;color:var(--muted);font-size:12px;margin-top:5px}.legend i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:4px}.source-note{margin-top:7px}.analysis-side{border-left:1px solid var(--line);padding-left:20px}.analysis-block{padding:0 0 13px;margin-bottom:13px;border-bottom:1px solid var(--line)}.analysis-block:last-child{border-bottom:0;margin-bottom:0}.analysis-label{display:block;color:var(--muted);font-size:12px;margin-bottom:3px}.reference{stroke:#7b8783;stroke-width:1.2;stroke-dasharray:4 3}.reference-label{fill:#66736f;font-size:10px}.value-label{fill:#26312e;font-size:10px;font-weight:600}.annotation-label{fill:#8b5b17;font-size:10px;font-weight:600}.forecast-area{fill:#eef0e9}.category-label{font-size:10px}.notes{display:grid;gap:8px}.note{padding:10px 12px;border-left:3px solid var(--accent);background:var(--surface)}.note strong{margin-right:8px;text-transform:uppercase;font-size:12px;color:var(--accent)}footer{color:var(--muted);font-size:12px;border-top:1px solid var(--line);padding-top:14px;margin-top:25px}
h1{font-size:34px}.kpi-grid{grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}.kpi{min-height:220px;display:flex;flex-direction:column}.kpi-change{font-weight:600;color:var(--accent);margin:2px 0 4px}.kpi-compare{font-size:12px;color:var(--muted);margin-bottom:9px}.kpi-meaning{font-weight:600;margin:0 0 9px}.kpi-context{display:grid;grid-template-columns:42px 1fr;gap:5px 8px;margin:auto 0 0;font-size:12px}.kpi-context dt{color:var(--muted)}.kpi-context dd{margin:0}.detail-grid{display:grid;grid-template-columns:minmax(0,58fr) minmax(260px,42fr);gap:22px;align-items:start}.chart-subtitle{font-weight:600;color:var(--primary);margin:2px 0 12px}.analysis-side{border-left:1px solid var(--line);padding-left:20px}.analysis-block{padding:0 0 13px;margin-bottom:13px;border-bottom:1px solid var(--line)}.analysis-block:last-child{border-bottom:0;margin-bottom:0}.analysis-label{display:block;color:var(--muted);font-size:12px;margin-bottom:3px}.reference{stroke:#7b8783;stroke-width:1.2;stroke-dasharray:4 3}.reference-label{fill:#66736f;font-size:10px}.value-label{fill:#26312e;font-size:10px;font-weight:600}.annotation-label{fill:#8b5b17;font-size:10px;font-weight:600}.forecast-area{fill:#eef0e9}.category-label{font-size:10px}
@media(max-width:900px){.kpi-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.detail-grid{grid-template-columns:1fr}.analysis-side{border-left:0;border-top:1px solid var(--line);padding:16px 0 0}}
@media(max-width:600px){main{padding:14px 12px 42px}h1{font-size:28px}.item{padding:13px}.kpi-grid{grid-template-columns:1fr}.kpi{min-height:0}.kpi-value{font-size:24px}.chart-wrap{overflow-x:auto;overscroll-behavior-inline:contain}.chart-wrap svg{width:680px;max-width:none}}
"""


def esc(value: object) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def chart_svg(chart: dict, title: str, palette: dict) -> str:
    labels, series = chart.get("labels", []), chart.get("series", [])
    if not labels or not series:
        return '<p class="muted">暂无可绘制数据</p>'
    width = 760
    height = int(chart.get("layout", {}).get("height", 300))
    horizontal = chart.get("type") == "bar" and chart.get("orientation") == "horizontal"
    left, right, top, bottom = (126, 70, 18, 28) if horizontal else (58, 26, 24, 42)
    values = [float(v) for s in series for v in s.get("values", []) if isinstance(v, (int, float))]
    reference_values = [float(item["value"]) for item in chart.get("reference_lines", []) if isinstance(item.get("value"), (int, float))]
    low, high = min([0, *values, *reference_values]), max([0, *values, *reference_values])
    if low == high:
        high += 1
    padding = max((high - low) * .1, .25)
    if low >= 0:
        low, high = 0, high + padding
    elif high <= 0:
        low, high = low - padding, 0
    else:
        low, high = low - padding, high + padding
    def fmt(value: object) -> str:
        number = float(value)
        scale = max(abs(low), abs(high))
        if scale >= 1000:
            return f"{number:,.0f}"
        if scale >= 100:
            return f"{number:.1f}".rstrip("0").rstrip(".")
        return f"{number:.2f}".rstrip("0").rstrip(".")
    annotation_map = {(item.get("series"), int(item.get("index", -1))): item.get("label", "") for item in chart.get("annotations", [])}
    default_colors = ["#216e66", "#3568a8", "#b7791f", "#b84c4c"]
    out = [f'<div class="chart-wrap"><svg viewBox="0 0 {width} {height}" role="img" aria-label="{esc(title)}"><title>{esc(title)}</title>']

    if horizontal:
        plot_width = width - left - right
        x_value = lambda value: left + (float(value) - low) * plot_width / (high - low)
        row_height = (height - top - bottom) / max(1, len(labels))
        for tick in range(5):
            value = low + tick * (high - low) / 4
            xx = x_value(value)
            out.append(f'<line x1="{xx:.1f}" y1="{top}" x2="{xx:.1f}" y2="{height-bottom}" class="grid"/>')
            out.append(f'<text x="{xx:.1f}" y="{height-8}" text-anchor="middle" class="axis-label">{fmt(value)}</text>')
        for reference in chart.get("reference_lines", []):
            xx = x_value(reference["value"])
            out.append(f'<line x1="{xx:.1f}" y1="{top}" x2="{xx:.1f}" y2="{height-bottom}" class="reference"/>')
            out.append(f'<text x="{xx+4:.1f}" y="{top+10}" class="reference-label">{esc(reference.get("label"))}</text>')
        bar_height = min(12, row_height * .68 / max(1, len(series)))
        for index, label in enumerate(labels):
            center = top + index * row_height + row_height / 2
            out.append(f'<text x="{left-9}" y="{center+4:.1f}" text-anchor="end" class="axis-label category-label">{esc(label)}</text>')
            for series_index, item in enumerate(series):
                value = float(item.get("values", [])[index])
                color = item.get("color") or palette.get(f"series{series_index+1}", default_colors[series_index % 4])
                y_pos = center - (len(series) * bar_height) / 2 + series_index * bar_height
                x_zero, x_end = x_value(0), x_value(value)
                out.append(f'<rect x="{min(x_zero,x_end):.1f}" y="{y_pos:.1f}" width="{max(1,abs(x_end-x_zero)):.1f}" height="{max(2,bar_height-2):.1f}" fill="{esc(color)}"><title>{esc(item.get("name"))}: {fmt(value)}</title></rect>')
                anchor = "start" if value >= 0 else "end"
                value_x = x_end + (5 if value >= 0 else -5)
                out.append(f'<text x="{value_x:.1f}" y="{y_pos+bar_height-3:.1f}" text-anchor="{anchor}" class="value-label">{fmt(value)}</text>')
                note = annotation_map.get((item.get("name"), index))
                if note:
                    note_x = min(width-right+6, max(left+10, x_end + (40 if value >= 0 else -40)))
                    out.append(f'<text x="{note_x:.1f}" y="{y_pos-2:.1f}" text-anchor="middle" class="annotation-label">{esc(note)}</text>')
    else:
        x = lambda index: left + index * (width-left-right) / max(1, len(labels)-1)
        y = lambda value: top + (high-float(value)) * (height-top-bottom) / (high-low)
        for tick in range(5):
            value = low + tick * (high-low) / 4
            yy = y(value)
            out.append(f'<line x1="{left}" y1="{yy:.1f}" x2="{width-right}" y2="{yy:.1f}" class="grid"/>')
            out.append(f'<text x="{left-8}" y="{yy+4:.1f}" text-anchor="end" class="axis-label">{fmt(value)}</text>')
        if chart.get("forecast_range") and len(labels) >= 3:
            step = (width-left-right) / max(1, len(labels)-1)
            out.append(f'<rect x="{x(2)-step*.42:.1f}" y="{top}" width="{width-right-(x(2)-step*.42):.1f}" height="{height-top-bottom}" class="forecast-area"/>')
            out.append(f'<text x="{width-right-4}" y="{top+12}" text-anchor="end" class="reference-label">预测区间</text>')
        for reference in chart.get("reference_lines", []):
            yy = y(reference["value"])
            out.append(f'<line x1="{left}" y1="{yy:.1f}" x2="{width-right}" y2="{yy:.1f}" class="reference"/>')
            out.append(f'<text x="{width-right}" y="{yy-5:.1f}" text-anchor="end" class="reference-label">{esc(reference.get("label"))}</text>')
        for index, label in enumerate(labels):
            out.append(f'<text x="{x(index):.1f}" y="{height-14}" text-anchor="middle" class="axis-label">{esc(label)}</text>')
    for si, item in enumerate(series):
        color = item.get("color") or palette.get(f"series{si+1}", default_colors[si % 4])
        vals = item.get("values", [])
        if horizontal:
            continue
        if chart.get("type") == "line":
            points = " ".join(f"{x(i):.1f},{y(float(v)):.1f}" for i, v in enumerate(vals))
            out.append(f'<polyline points="{points}" fill="none" stroke="{esc(color)}" stroke-width="3"/>')
            for i, value in enumerate(vals):
                out.append(f'<circle cx="{x(i):.1f}" cy="{y(float(value)):.1f}" r="4" fill="{esc(color)}"><title>{esc(item.get("name"))}: {esc(value)}</title></circle>')
                out.append(f'<text x="{x(i):.1f}" y="{y(float(value))-8:.1f}" text-anchor="middle" class="value-label">{fmt(value)}</text>')
                note = annotation_map.get((item.get("name"), i))
                if note:
                    out.append(f'<text x="{x(i):.1f}" y="{y(float(value))-22:.1f}" text-anchor="middle" class="annotation-label">{esc(note)}</text>')
        else:
            group = (width-left-right) / max(1, len(labels)); bar_width = group * .72 / max(1, len(series))
            for i, value in enumerate(vals):
                xx = left + i*group + group*.14 + si*bar_width; yy = min(y(float(value)), y(0)); hh = abs(y(float(value))-y(0))
                out.append(f'<rect x="{xx:.1f}" y="{yy:.1f}" width="{max(2,bar_width-2):.1f}" height="{max(1,hh):.1f}" fill="{esc(color)}"><title>{esc(item.get("name"))}: {esc(value)}</title></rect>')
                out.append(f'<text x="{xx+(bar_width-2)/2:.1f}" y="{yy-5:.1f}" text-anchor="middle" class="value-label">{fmt(value)}</text>')
    out.append("</svg>")
    if len(series) > 1:
        out.append('<div class="legend">' + "".join(f'<span><i style="background:{esc(s.get("color") or default_colors[i % 4])}"></i>{esc(s.get("name"))}</span>' for i, s in enumerate(series)) + "</div>")
    out.append("</div>")
    return "".join(out)


def section_html(name: str, data: dict) -> str:
    visible = data.get("presentation", {}).get("visible", {}).get(name, True)
    if name == "conclusions":
        chunks = []
        for c in data.get("conclusions", []):
            chunks.append(f'<article class="item"><h3>{esc(c.get("title"))}</h3><p>{esc(c.get("text"))}</p><div class="meta-line">置信度：{esc(c.get("confidence"))} · 指标：{esc(", ".join(c.get("metric_ids", [])))}</div></article>')
        body = "".join(chunks)
    elif name == "diagnosis":
        chunks = []
        for c in data.get("conclusions", []):
            rows = []
            for d in data.get("diagnoses", []):
                if d.get("conclusion_id") == c.get("id"):
                    rows.append(f'<li><strong>{esc(d.get("direction"))}</strong>：{esc(d.get("reason"))} <em>{esc(d.get("status"))}</em></li>')
            chunks.append(f'<article class="item"><h3>{esc(c.get("title"))}</h3><ul>{"".join(rows)}</ul><p class="counter"><strong>反向信号/限制：</strong>{esc(c.get("counter_signal"))}</p></article>')
        body = "".join(chunks)
    elif name == "kpis":
        cards = []
        for metric in data.get("metrics", []):
            comparison_value = f'{metric.get("comparison_value")} {metric.get("unit", "")}'.strip()
            cards.append(f'<article class="kpi"><div class="kpi-label">{esc(metric.get("label"))}</div><div class="kpi-value">{esc(metric.get("value"))}<small>{esc(metric.get("unit"))}</small></div><div class="kpi-change">{esc(metric.get("change_display"))}</div><div class="kpi-compare">对比：{esc(metric.get("comparison_label"))} {esc(comparison_value)}</div><p class="kpi-meaning">{esc(metric.get("business_meaning"))}</p><dl class="kpi-context"><dt>归因</dt><dd>{esc(metric.get("primary_driver"))}</dd><dt>信号</dt><dd>{esc(metric.get("decision_signal"))}</dd></dl></article>')
        body = '<div class="kpi-grid">' + "".join(cards) + "</div>"
    elif name == "details":
        blocks = []
        overrides = data.get("presentation", {}).get("chart_overrides", {})
        for d in data.get("details", []):
            chart_title = overrides.get(d.get("id"), {}).get("title", d.get("chart", {}).get("title", d.get("title")))
            chart = d.get("chart", {})
            subtitle = chart.get("subtitle_conclusion", "")
            blocks.append(f'<article class="item detail"><h3>{esc(d.get("title"))}</h3><div class="chart-heading">{esc(chart_title)}</div><div class="chart-subtitle">{esc(subtitle)}</div><div class="detail-grid"><div class="chart-side">{chart_svg(chart, chart_title, data.get("presentation", {}).get("colors", {}))}<div class="source-note">来源：{esc(d.get("source"))}</div></div><div class="analysis-side"><div class="analysis-block"><span class="analysis-label">数据观察</span><p>{esc(d.get("text"))}</p></div><div class="analysis-block"><span class="analysis-label">业务含义</span><p>{esc(d.get("business_takeaway"))}</p></div><div class="analysis-block"><span class="analysis-label">可能归因</span><p>{esc(d.get("attribution"))}</p></div><div class="analysis-block"><span class="analysis-label">判断边界</span><p>{esc(d.get("limitation"))}</p></div></div></div></article>')
        body = "".join(blocks)
    else:
        notes = []
        for n in data.get("notes", []):
            notes.append(f'<article class="note"><strong>{esc(n.get("type"))}</strong>{esc(n.get("text"))}</article>')
        body = '<div class="notes">' + "".join(notes) + "</div>"
    return f'<section class="report-section" data-section="{name}" style="{"" if visible else "display:none"}"><div class="section-head"><h2>{LABELS[name]}</h2></div>{body}</section>'


def render(data: dict) -> str:
    presentation = data.get("presentation", {})
    order = [s for s in presentation.get("sections", SECTIONS) if s in SECTIONS] + [s for s in SECTIONS if s not in presentation.get("sections", SECTIONS)]
    sections = "".join(section_html(s, data) for s in order)
    colors = presentation.get("colors", {})
    meta = data.get("meta", {}); title = meta.get("title", "数据分析管理报告")
    style = STYLE.replace("__PRIMARY__", esc(colors.get("primary", "#216e66"))).replace("__ACCENT__", esc(colors.get("accent", "#b7791f")))
    return f'<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(title)}</title><style>{style}</style></head><body><main><header><div class="eyebrow">{esc(meta.get("audience", "业务负责人"))} · {esc(meta.get("period"))}</div><h1>{esc(title)}</h1><p class="eyebrow">来源：{esc(meta.get("source", {}).get("name", meta.get("sourceFile", "")))} · 生成：{esc(meta.get("generatedAt"))}</p></header><div id="sections">{sections}</div><footer>完全离线的静态管理报告。</footer></main></body></html>'


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: render_report.py ANALYSIS.json OUTPUT.html", file=sys.stderr)
        return 2
    analysis_path, output_path = sys.argv[1:3]
    try:
        data = json.loads(Path(analysis_path).read_text(encoding="utf-8"))
    except Exception as exc:
        print(json.dumps({"rendered": False, "errors": [f"invalid JSON: {exc}"]}, ensure_ascii=False))
        return 1
    validation = validate_analysis_data(data)
    if not validation["valid"]:
        print(json.dumps({"rendered": False, **validation}, ensure_ascii=False, indent=2))
        return 1
    output = Path(output_path); output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(render(data), encoding="utf-8")
    print(json.dumps({"rendered": True, "output": str(output.resolve())}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
