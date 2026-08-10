from __future__ import annotations

import hashlib
import json
import math
from datetime import date
from pathlib import Path

from openpyxl import load_workbook


ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "trade_outlook25_data_e.xlsx"
OUTPUT = ROOT / "global-trade-outlook-2023-2026.html"
DATA_OUTPUT = ROOT / "global-trade-outlook-2023-2026.data.json"
VALIDATION_OUTPUT = ROOT / "global-trade-outlook-2023-2026.validation.json"


def rounded(value: float, digits: int = 2) -> float:
    return round(float(value), digits)


def main() -> None:
    workbook = load_workbook(SOURCE, read_only=True, data_only=True)

    def value(sheet: str, address: str):
        return workbook[sheet][address].value

    def series(sheet: str, label_cells: list[str], value_cells: list[str]):
        return [
            {"label": str(value(sheet, label)).strip(), "value": rounded(value(sheet, metric))}
            for label, metric in zip(label_cells, value_cells, strict=True)
        ]

    data = {
        "meta": {
            "title": "全球贸易走势与外贸经营机会",
            "period": "2023-2026",
            "audience": "外贸企业负责人",
            "publisher": "World Trade Organization (WTO)",
            "sourceFile": SOURCE.name,
            "sourceUrl": "https://www.wto.org/english/res_e/booksp_e/trade_outlook25_data_e.xlsx",
            "generatedAt": str(date.today()),
            "forecastYears": [2025, 2026],
        },
        "headline": {
            "goods2024": rounded(value("Table 1", "C6")),
            "goods2025Adjusted": rounded(value("Table 1", "F6")),
            "goods2026Adjusted": rounded(value("Table 1", "G6")),
            "services2025Adjusted": rounded(value("Table 2", "F6")),
            "tariffTradeImpact": rounded(value("Chart 16", "M3")),
            "tariffGdpImpact": rounded(value("Chart 16", "M4")),
        },
        "outlook": {
            "years": [2023, 2024, 2025, 2026],
            "adjusted": {
                "goods": [
                    rounded(value("Table 1", "B6")), rounded(value("Table 1", "C6")),
                    rounded(value("Table 1", "F6")), rounded(value("Table 1", "G6")),
                ],
                "services": [
                    rounded(value("Table 2", "B6")), rounded(value("Table 2", "C6")),
                    rounded(value("Table 2", "F6")), rounded(value("Table 2", "G6")),
                ],
            },
            "baseline": {
                "goods": [
                    rounded(value("Table 1", "B6")), rounded(value("Table 1", "C6")),
                    rounded(value("Table 1", "D6")), rounded(value("Table 1", "E6")),
                ],
                "services": [
                    rounded(value("Table 2", "B6")), rounded(value("Table 2", "C6")),
                    rounded(value("Table 2", "D6")), rounded(value("Table 2", "E6")),
                ],
            },
            "source": "Table 1 B5:I6; Table 2 B5:I6",
        },
        "regionContributions": {
            "2025": series(
                "Chart 2", ["W13", "W14", "W15", "W16"], ["AA13", "AA14", "AA15", "AA16"]
            ),
            "2026": series(
                "Chart 2", ["W13", "W14", "W15", "W16"], ["AB13", "AB14", "AB15", "AB16"]
            ),
            "totals": {
                "2025": rounded(value("Chart 2", "AA12")),
                "2026": rounded(value("Chart 2", "AB12")),
            },
            "source": "Chart 2 W12:AB16",
        },
        "regionalExports": series(
            "Table 1",
            ["A8", "A9", "A10", "A11", "A12", "A13", "A14"],
            ["F8", "F9", "F10", "F11", "F12", "F13", "F14"],
        ),
        "products": series(
            "Chart 4",
            ["M5", "M7", "M10", "M11", "M12", "M13", "M14", "M15", "M16", "M17"],
            ["N5", "N7", "N10", "N11", "N12", "N13", "N14", "N15", "N16", "N17"],
        ),
        "services": series(
            "Table 2", ["A16", "A17", "A18", "A19", "A20"], ["F16", "F17", "F18", "F19", "F20"]
        ),
        "markets": [
            {
                "name": str(value("Appendix Table 1", f"H{row}")).strip(),
                "value": rounded(value("Appendix Table 1", f"I{row}"), 1),
                "share": rounded(value("Appendix Table 1", f"J{row}"), 2),
                "growth": rounded(value("Appendix Table 1", f"K{row}"), 2),
            }
            for row in [6, 7, 8, 9, 10, 11, 16, 17, 18, 20, 21, 25, 28, 30, 31, 34, 35, 36, 37]
        ],
        "tariffScenarios": [
            {
                "name": "贸易政策不确定性",
                "trade": rounded(value("Chart 16", "L3")),
                "gdp": rounded(value("Chart 16", "L4")),
            },
            {
                "name": "已实施关税",
                "trade": rounded(value("Chart 16", "M3")),
                "gdp": rounded(value("Chart 16", "M4")),
            },
            {
                "name": "对等关税",
                "trade": rounded(value("Chart 16", "N3")),
                "gdp": rounded(value("Chart 16", "N4")),
            },
            {
                "name": "不确定性外溢",
                "trade": rounded(value("Chart 16", "O3")),
                "gdp": rounded(value("Chart 16", "O4")),
            },
        ],
        "usExposure": [
            {
                "code": str(value("Chart 17", f"V{row}")).strip(),
                "share": rounded(value("Chart 17", f"W{row}"), 1),
                "gdp": rounded(value("Chart 17", f"X{row}"), 2),
            }
            for row in range(2, 21)
            if value("Chart 17", f"V{row}") is not None
        ],
        "tradeDiversion": [
            {
                "region": str(value("Chart 18", f"V{row}")).strip(),
                "importsChina": rounded(value("Chart 18", f"W{row}"), 2),
                "exportsUs": rounded(value("Chart 18", f"X{row}"), 2),
                "importShareChina": rounded(value("Chart 18", f"Y{row}"), 2),
                "exportShareUs": rounded(value("Chart 18", f"Z{row}"), 2),
            }
            for row in range(6, 16)
        ],
        "ldc": {
            "exports2024": rounded(value("Chart 5", "W6"), 1),
            "exportsGrowth2025": rounded(value("Table 1", "F36")),
            "importsGrowth2025": rounded(value("Table 1", "F37")),
            "diversionExportsUs": rounded(value("Chart 18", "X11")),
        },
        "evidence": [
            {"topic": "商品贸易量与地区预测", "sheet": "Table 1", "range": "B5:I38"},
            {"topic": "服务贸易量与行业预测", "sheet": "Table 2", "range": "B5:I20"},
            {"topic": "地区增长贡献", "sheet": "Chart 2", "range": "W12:AB16"},
            {"topic": "产品贸易增速", "sheet": "Chart 4", "range": "M4:O17"},
            {"topic": "主要进口市场", "sheet": "Appendix Table 1", "range": "G4:K42"},
            {"topic": "关税情景冲击", "sheet": "Chart 16", "range": "K2:O4"},
            {"topic": "美国市场暴露", "sheet": "Chart 17", "range": "V1:X20"},
            {"topic": "贸易转移情景", "sheet": "Chart 18", "range": "V5:Z15"},
        ],
    }
    workbook.close()

    validations = []

    def check(name: str, condition: bool, detail: str) -> None:
        validations.append({"check": name, "status": "pass" if condition else "fail", "detail": detail})
        if not condition:
            raise ValueError(f"Validation failed: {name}: {detail}")

    check("sheet_count", len(load_workbook(SOURCE, read_only=True).sheetnames) == 28, "Expected 28 sheets")
    check("goods_2025", abs(data["headline"]["goods2025Adjusted"] + 0.19) < 0.01, "Adjusted 2025 goods growth")
    check("services_resilience", data["headline"]["services2025Adjusted"] > 3.9, "Services remain above 3.9%")
    check("contribution_reconciliation_2025", abs(sum(x["value"] for x in data["regionContributions"]["2025"]) - data["regionContributions"]["totals"]["2025"]) < 0.03, "Regional contributions reconcile")
    check("finite_values", not any(math.isnan(x["growth"]) for x in data["markets"]), "All market growth values are finite")

    source_hash = hashlib.sha256(SOURCE.read_bytes()).hexdigest().upper()
    check("source_hash", source_hash == "7434E19EB4163077F4499F4E6E368D2B9614F9ED16F0193A10D20231D21B1622", source_hash)

    json_text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    html = HTML_TEMPLATE.replace("__REPORT_DATA__", json_text)
    OUTPUT.write_text(html, encoding="utf-8")
    DATA_OUTPUT.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    html_text = OUTPUT.read_text(encoding="utf-8")
    check("offline_resources", "<script src=" not in html_text and "<link rel=\"stylesheet\"" not in html_text, "No external runtime resources")
    check("report_sections", all(f'id="{section}"' in html_text for section in ["summary", "outlook", "opportunities", "risks", "actions", "evidence"]), "All required sections present")
    check("chart_containers", html_text.count("data-chart") >= 6, "At least six data visualizations")
    VALIDATION_OUTPUT.write_text(json.dumps({"source": str(SOURCE), "output": str(OUTPUT), "checks": validations}, ensure_ascii=False, indent=2), encoding="utf-8")


HTML_TEMPLATE = r'''<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light">
  <title>全球贸易走势与外贸经营机会 | 2023-2026</title>
  <style>
    :root {
      --ink: #18201f;
      --muted: #5d6966;
      --paper: #f7f8f5;
      --surface: #ffffff;
      --line: #d9ded9;
      --teal: #127369;
      --blue: #3568a8;
      --amber: #b7791f;
      --red: #b84c4c;
      --green: #43865c;
      --soft-teal: #e5f1ef;
      --soft-amber: #f5ecdb;
      --soft-red: #f7e8e6;
      --soft-blue: #e8eef6;
      --shadow: 0 1px 2px rgba(24, 32, 31, .06);
    }
    * { box-sizing: border-box; }
    html { scroll-behavior: smooth; }
    body {
      margin: 0;
      background: var(--paper);
      color: var(--ink);
      font-family: Inter, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
      line-height: 1.58;
      letter-spacing: 0;
    }
    a { color: var(--teal); }
    .report { min-height: 100vh; }
    .topbar {
      position: sticky;
      top: 0;
      z-index: 20;
      background: rgba(247, 248, 245, .96);
      border-bottom: 1px solid var(--line);
      backdrop-filter: blur(10px);
    }
    .topbar-inner, .masthead-inner, .section-inner, .footer-inner {
      width: min(1180px, calc(100% - 40px));
      margin: 0 auto;
    }
    .topbar-inner {
      min-height: 52px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 20px;
    }
    .brand { font-size: 13px; font-weight: 700; white-space: nowrap; }
    .nav { display: flex; gap: 18px; overflow-x: auto; scrollbar-width: none; }
    .nav a { color: var(--muted); text-decoration: none; font-size: 13px; white-space: nowrap; }
    .nav a:hover, .nav a:focus { color: var(--ink); }
    .masthead {
      background: var(--surface);
      border-bottom: 1px solid var(--line);
      padding: 40px 0 34px;
    }
    .masthead-grid { display: grid; grid-template-columns: minmax(0, 1.55fr) minmax(280px, .75fr); gap: 54px; align-items: end; }
    .eyebrow { color: var(--teal); font-size: 13px; font-weight: 700; margin-bottom: 10px; }
    h1 { margin: 0; font-size: 54px; line-height: 1.08; font-weight: 720; max-width: 820px; }
    .deck { max-width: 760px; margin: 18px 0 0; color: var(--muted); font-size: 17px; }
    .masthead-note { border-left: 3px solid var(--amber); padding-left: 18px; color: var(--muted); font-size: 14px; }
    .masthead-note strong { display: block; color: var(--ink); margin-bottom: 5px; }
    .section { padding: 58px 0; border-bottom: 1px solid var(--line); }
    .section.white { background: var(--surface); }
    .section-heading { display: grid; grid-template-columns: minmax(220px, .55fr) minmax(0, 1.45fr); gap: 44px; margin-bottom: 30px; }
    .section-heading h2 { margin: 0; font-size: 25px; line-height: 1.25; }
    .section-heading p { margin: 0; color: var(--muted); max-width: 760px; }
    .kpi-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }
    .kpi { background: var(--surface); border: 1px solid var(--line); border-radius: 6px; padding: 18px; box-shadow: var(--shadow); min-height: 142px; }
    .kpi-label { color: var(--muted); font-size: 13px; }
    .kpi-value { display: block; font-size: 31px; line-height: 1.1; margin: 12px 0 8px; font-weight: 720; font-variant-numeric: tabular-nums; }
    .kpi small { color: var(--muted); }
    .positive { color: var(--green); }
    .negative { color: var(--red); }
    .insight-band { margin-top: 18px; display: grid; grid-template-columns: repeat(3, 1fr); border-top: 1px solid var(--line); border-bottom: 1px solid var(--line); }
    .insight { padding: 20px 22px; }
    .insight + .insight { border-left: 1px solid var(--line); }
    .insight strong { display: block; margin-bottom: 5px; }
    .insight span { color: var(--muted); font-size: 14px; }
    .chart-grid { display: grid; grid-template-columns: 1.35fr .85fr; gap: 28px; align-items: start; }
    .chart-block { min-width: 0; }
    .chart-header { display: flex; justify-content: space-between; gap: 20px; align-items: flex-start; margin-bottom: 12px; }
    .chart-header h3 { margin: 0; font-size: 18px; line-height: 1.3; }
    .chart-header p { margin: 5px 0 0; color: var(--muted); font-size: 13px; }
    .segmented { display: inline-flex; border: 1px solid var(--line); border-radius: 6px; padding: 3px; background: var(--surface); flex: 0 0 auto; }
    .segmented button { border: 0; background: transparent; color: var(--muted); padding: 6px 10px; border-radius: 4px; font: inherit; font-size: 12px; cursor: pointer; }
    .segmented button[aria-pressed="true"] { background: var(--ink); color: #fff; }
    .chart { width: 100%; min-height: 330px; position: relative; }
    .chart.compact { min-height: 300px; }
    .chart svg { width: 100%; height: auto; display: block; overflow: visible; }
    .axis text, .chart-label { fill: var(--muted); font-size: 12px; }
    .axis line, .grid-line { stroke: var(--line); stroke-width: 1; }
    .source-note { color: var(--muted); font-size: 12px; margin-top: 10px; }
    .legend { display: flex; gap: 16px; flex-wrap: wrap; color: var(--muted); font-size: 12px; margin-top: 8px; }
    .legend span { display: inline-flex; align-items: center; gap: 6px; }
    .swatch { width: 10px; height: 10px; border-radius: 2px; display: inline-block; }
    .decision-list { margin: 0; padding: 0; list-style: none; border-top: 1px solid var(--line); }
    .decision-list li { display: grid; grid-template-columns: 104px 1fr; gap: 18px; padding: 18px 0; border-bottom: 1px solid var(--line); }
    .decision-label { color: var(--teal); font-size: 13px; font-weight: 700; }
    .decision-list strong { display: block; margin-bottom: 4px; }
    .decision-list p { margin: 0; color: var(--muted); font-size: 14px; }
    .opportunity-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 32px; }
    .table-wrap { overflow-x: auto; }
    table { width: 100%; border-collapse: collapse; font-size: 13px; }
    th { text-align: left; color: var(--muted); font-weight: 650; border-bottom: 1px solid var(--ink); padding: 10px 8px; white-space: nowrap; }
    td { border-bottom: 1px solid var(--line); padding: 10px 8px; vertical-align: top; }
    td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; }
    .tag { display: inline-block; border-radius: 999px; padding: 2px 8px; font-size: 11px; font-weight: 700; white-space: nowrap; }
    .tag.watch { color: #855714; background: var(--soft-amber); }
    .tag.grow { color: #245f3a; background: #e4f1e8; }
    .tag.risk { color: #8f3636; background: var(--soft-red); }
    .risk-strip { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; margin-bottom: 34px; }
    .risk-item { border-top: 4px solid var(--red); background: var(--surface); padding: 18px; min-height: 164px; }
    .risk-item:nth-child(2) { border-color: var(--amber); }
    .risk-item:nth-child(3) { border-color: var(--blue); }
    .risk-item strong { display: block; font-size: 17px; margin-bottom: 8px; }
    .risk-item p { margin: 0; color: var(--muted); font-size: 14px; }
    .risk-value { font-size: 26px; line-height: 1.1; font-weight: 720; margin-bottom: 8px; font-variant-numeric: tabular-nums; }
    .action-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 20px; counter-reset: action; }
    .action { counter-increment: action; padding: 22px 0 0; border-top: 1px solid var(--ink); }
    .action::before { content: "0" counter(action); color: var(--teal); font-size: 12px; font-weight: 700; }
    .action h3 { margin: 8px 0; font-size: 18px; }
    .action p { margin: 0; color: var(--muted); font-size: 14px; }
    .action dl { margin: 16px 0 0; display: grid; grid-template-columns: 72px 1fr; gap: 7px 10px; font-size: 12px; }
    .action dt { color: var(--muted); }
    .action dd { margin: 0; }
    .method-grid { display: grid; grid-template-columns: .75fr 1.25fr; gap: 36px; }
    .method-note { color: var(--muted); font-size: 14px; }
    .footer { padding: 28px 0 44px; color: var(--muted); font-size: 12px; }
    .tooltip {
      position: absolute;
      pointer-events: none;
      background: var(--ink);
      color: #fff;
      padding: 7px 9px;
      border-radius: 4px;
      font-size: 12px;
      line-height: 1.35;
      opacity: 0;
      z-index: 5;
      max-width: 220px;
      box-shadow: 0 4px 18px rgba(0,0,0,.15);
    }
    .tooltip.show { opacity: 1; }
    .sr-only { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0,0,0,0); white-space: nowrap; border: 0; }
    @media (max-width: 900px) {
      .masthead-grid, .section-heading, .chart-grid, .opportunity-grid, .method-grid { grid-template-columns: 1fr; gap: 24px; }
      .kpi-grid { grid-template-columns: repeat(2, 1fr); }
      .risk-strip, .action-grid { grid-template-columns: 1fr; }
      .insight-band { grid-template-columns: 1fr; }
      .insight + .insight { border-left: 0; border-top: 1px solid var(--line); }
    }
    @media (max-width: 620px) {
      .topbar-inner, .masthead-inner, .section-inner, .footer-inner { width: min(100% - 24px, 1180px); }
      .topbar-inner { align-items: flex-start; padding: 10px 0; flex-direction: column; gap: 5px; }
      .nav { width: 100%; gap: 14px; }
      .masthead { padding: 28px 0; }
      h1 { font-size: 34px; }
      .deck { font-size: 15px; }
      .section { padding: 40px 0; }
      .kpi-grid { grid-template-columns: 1fr; }
      .chart-header { flex-direction: column; }
      .decision-list li { grid-template-columns: 1fr; gap: 5px; }
      .chart { min-height: 280px; }
    }
    @media print {
      .topbar { display: none; }
      body { background: #fff; }
      .section { break-inside: avoid; padding: 32px 0; }
      .kpi, .risk-item { box-shadow: none; }
      a { color: inherit; text-decoration: none; }
    }
  </style>
</head>
<body>
<main class="report">
  <nav class="topbar" aria-label="报告导航">
    <div class="topbar-inner">
      <div class="brand">WTO DATA / 管理报告</div>
      <div class="nav">
        <a href="#summary">摘要</a><a href="#outlook">走势</a><a href="#opportunities">机会</a><a href="#risks">风险</a><a href="#actions">行动</a><a href="#evidence">证据</a>
      </div>
    </div>
  </nav>

  <header class="masthead">
    <div class="masthead-inner masthead-grid">
      <div>
        <div class="eyebrow">2023–2026 · 全球贸易观察</div>
        <h1>商品贸易承压，服务与亚洲市场提供缓冲</h1>
        <p class="deck">面向外贸企业负责人的经营判断：2025 年关税冲击改变节奏，但没有改变结构性机会。资源应从单一美国市场和周期性商品，转向亚洲增量市场、电子与数字服务，并强化供应链和报价机制。</p>
      </div>
      <div class="masthead-note">
        <strong>阅读口径</strong>
        2023–2024 为历史数据；2025–2026 为 WTO 预测或模型情景。情景结果用于压力测试，不等同于确定性预测。
      </div>
    </div>
  </header>

  <section class="section" id="summary">
    <div class="section-inner">
      <div class="section-heading">
        <h2>管理层摘要</h2>
        <p>增长主线从“商品总量修复”切换为“服务韧性、区域分化和关税再配置”。2025 年更适合守住现金流和客户组合，2026 年再扩大增长投入。</p>
      </div>
      <div class="kpi-grid">
        <article class="kpi"><span class="kpi-label">2025 商品贸易量</span><span class="kpi-value negative" id="kpi-goods-2025">−0.2%</span><small>调整情景；基准预测为 +2.7%</small></article>
        <article class="kpi"><span class="kpi-label">2026 商品贸易量</span><span class="kpi-value positive" id="kpi-goods-2026">+2.5%</span><small>恢复增长，但仍低于原基准</small></article>
        <article class="kpi"><span class="kpi-label">2025 服务出口量</span><span class="kpi-value positive" id="kpi-services-2025">+4.0%</span><small>服务贸易明显强于商品贸易</small></article>
        <article class="kpi"><span class="kpi-label">已实施关税冲击</span><span class="kpi-value negative" id="kpi-tariff">−2.9pp</span><small>对 2025 世界贸易增长率的模拟影响</small></article>
      </div>
      <div class="insight-band">
        <div class="insight"><strong>节奏：先防守，后恢复</strong><span>2025 商品贸易量近零增长，2026 回升至 2.5%；库存和现金流应按两阶段管理。</span></div>
        <div class="insight"><strong>结构：服务比商品更稳</strong><span>数字交付与货物相关服务在调整情景下仍有约 5% 增长空间。</span></div>
        <div class="insight"><strong>地理：亚洲与欧洲接棒</strong><span>2026 两者合计贡献约 2.24 个百分点，是全球商品贸易恢复的主要来源。</span></div>
      </div>
    </div>
  </section>

  <section class="section white" id="outlook">
    <div class="section-inner">
      <div class="section-heading">
        <h2>全球走势</h2>
        <p>关税使 2025 年商品贸易从基准增长转为轻微收缩；服务贸易也放缓，但仍保持正增长。2026 年商品恢复，服务继续提供缓冲。</p>
      </div>
      <div class="chart-grid">
        <div class="chart-block">
          <div class="chart-header">
            <div><h3>服务贸易穿越 2025 年冲击</h3><p>全球贸易量同比，%</p></div>
            <div class="segmented" aria-label="情景选择"><button type="button" data-outlook-mode="adjusted" aria-pressed="true">调整情景</button><button type="button" data-outlook-mode="baseline" aria-pressed="false">基准情景</button></div>
          </div>
          <div id="outlook-chart" class="chart" data-chart role="img" aria-label="2023至2026商品和服务贸易量增长折线图"></div>
          <div class="legend"><span><i class="swatch" style="background:var(--teal)"></i>商品贸易</span><span><i class="swatch" style="background:var(--blue)"></i>服务出口</span><span>虚线区间为预测</span></div>
          <div class="source-note">证据：Table 1 B5:I6；Table 2 B5:I6。2025–2026 为预测。</div>
        </div>
        <div class="chart-block">
          <div class="chart-header"><div><h3>2026 恢复主要依赖亚洲与欧洲</h3><p>对世界商品贸易量增长的贡献，百分点</p></div><div class="segmented" aria-label="年份选择"><button type="button" data-region-year="2025" aria-pressed="true">2025</button><button type="button" data-region-year="2026" aria-pressed="false">2026</button></div></div>
          <div id="region-chart" class="chart compact" data-chart role="img" aria-label="地区对世界商品贸易增长贡献条形图"></div>
          <div class="source-note">证据：Chart 2 W12:AB16。WTO 调整情景。</div>
        </div>
      </div>
      <ul class="decision-list" style="margin-top:34px">
        <li><span class="decision-label">库存与现金</span><div><strong>2025 不宜按原基准扩库存</strong><p>商品贸易预测从 +2.7% 下修至 −0.2%。将采购承诺、库存周转和回款周期纳入同一滚动计划。</p></div></li>
        <li><span class="decision-label">区域预算</span><div><strong>2026 增量预算优先亚洲和欧洲</strong><p>亚洲与欧洲的贡献从 2025 年约 1.08 个百分点升至 2026 年约 2.24 个百分点；北美仍为负贡献。</p></div></li>
        <li><span class="decision-label">业务组合</span><div><strong>用服务收入降低商品周期暴露</strong><p>服务出口在调整情景下 2025、2026 年分别增长约 4.0% 和 4.1%，明显强于商品贸易。</p></div></li>
      </ul>
    </div>
  </section>

  <section class="section" id="opportunities">
    <div class="section-inner">
      <div class="section-heading"><h2>区域与产品机会</h2><p>机会不是“增速最高”这么简单，而是市场规模、增速和结构性韧性的组合。以下优先级用于销售资源配置，不替代企业自身的品类适配和客户验证。</p></div>
      <div class="opportunity-grid">
        <div class="chart-block">
          <div class="chart-header"><div><h3>电子与轻工优于资源和重工业</h3><p>2024 年全球商品贸易额同比，%</p></div></div>
          <div id="product-chart" class="chart" data-chart role="img" aria-label="2024年产品贸易增速横向条形图"></div>
          <div class="source-note">证据：Chart 4 M4:O17。产品值为 WTO 秘书处估计。</div>
        </div>
        <div class="chart-block">
          <div class="chart-header"><div><h3>服务机会集中在数字化与货物配套</h3><p>2025 年调整情景，出口量同比，%</p></div></div>
          <div id="service-chart" class="chart" data-chart role="img" aria-label="2025年服务行业出口量增长条形图"></div>
          <div class="source-note">证据：Table 2 A15:I20。2025 为预测。</div>
        </div>
      </div>
      <div class="chart-block" style="margin-top:44px">
        <div class="chart-header"><div><h3>进口市场机会矩阵</h3><p>2024 年进口额（十亿美元，对数轴）与同比增速；圆点大小反映全球进口份额</p></div></div>
        <div id="market-chart" class="chart" data-chart role="img" aria-label="主要进口市场规模与增长散点图"></div>
        <div class="source-note">证据：Appendix Table 1 G4:K42。增长只反映 2024 年，不代表长期趋势。</div>
      </div>
      <div class="table-wrap" style="margin-top:28px">
        <table aria-label="重点市场观察表"><thead><tr><th>市场</th><th class="num">进口额</th><th class="num">2024 增速</th><th>管理判断</th></tr></thead><tbody id="market-table"></tbody></table>
      </div>
    </div>
  </section>

  <section class="section white" id="risks">
    <div class="section-inner">
      <div class="section-heading"><h2>关税与贸易转移风险</h2><p>关税不是单一成本项，而是同时改变全球增速、市场准入、采购来源和竞争格局。以下均为 WTO 模型情景，应作为压力测试边界。</p></div>
      <div class="risk-strip">
        <article class="risk-item"><div class="risk-value negative">−2.93pp</div><strong>已实施关税冲击贸易增长</strong><p>WTO 模拟显示，2025 年世界贸易增长率较基准减少 2.93 个百分点，GDP 增长减少 0.61 个百分点。</p></article>
        <article class="risk-item"><div class="risk-value negative">−12.6%</div><strong>北美出口量显著承压</strong><p>2025 年北美出口量在调整情景下降 12.6%，是全球商品贸易转弱的最大地区拖累。</p></article>
        <article class="risk-item"><div class="risk-value positive">+22.5%</div><strong>最不发达国家出现转移机会</strong><p>情景模拟中，最不发达国家对美出口增加 22.5%；绝对规模较小，机会需要结合产能和合规验证。</p></article>
      </div>
      <div class="chart-grid">
        <div class="chart-block">
          <div class="chart-header"><div><h3>政策外溢情景的下行幅度最大</h3><p>对 2025 年增长率的影响，百分点</p></div></div>
          <div id="tariff-chart" class="chart" data-chart role="img" aria-label="四种关税情景对贸易和GDP增长影响条形图"></div>
          <div class="source-note">证据：Chart 16 K2:O4。结果来自 WTO Global Trade Model。</div>
        </div>
        <div class="chart-block">
          <div class="chart-header"><div><h3>对美出口集中度放大 GDP 风险</h3><p>横轴：对美出口占比；纵轴：GDP 增长率变化，百分点</p></div></div>
          <div id="exposure-chart" class="chart" data-chart role="img" aria-label="对美出口占比与GDP冲击散点图"></div>
          <div class="source-note">证据：Chart 17 V1:X20。重点标注加拿大、墨西哥和中国。</div>
        </div>
      </div>
      <div class="table-wrap" style="margin-top:34px">
        <table aria-label="贸易转移情景表"><thead><tr><th>地区</th><th class="num">从中国进口变化</th><th class="num">对美出口变化</th><th class="num">中国进口份额变化</th><th class="num">美国出口份额变化</th></tr></thead><tbody id="diversion-table"></tbody></table>
        <div class="source-note">证据：Chart 18 V5:Z15。均为 2025 模型情景，不能作为销售预测直接使用。</div>
      </div>
    </div>
  </section>

  <section class="section" id="actions">
    <div class="section-inner">
      <div class="section-heading"><h2>未来 90 天行动</h2><p>把宏观判断转成可执行的客户、产品与供应链动作。优先完成低成本验证，再决定规模化投入。</p></div>
      <div class="action-grid">
        <article class="action"><h3>重排市场开发清单</h3><p>保留美国大客户，但新增亚洲、中东和高增长进口市场线索；每个市场先用 10–20 个目标客户验证需求和价格。</p><dl><dt>负责人</dt><dd>销售负责人</dd><dt>时点</dt><dd>30 天</dd><dt>指标</dt><dd>有效商机数、报价转化率</dd></dl></article>
        <article class="action"><h3>建立关税情景报价</h3><p>对高美国暴露订单设置基准、关税上调和转口受限三档毛利测算，明确报价有效期和关税承担条款。</p><dl><dt>负责人</dt><dd>财务 + 供应链</dd><dt>时点</dt><dd>45 天</dd><dt>指标</dt><dd>订单毛利敏感度、替代供应占比</dd></dl></article>
        <article class="action"><h3>增加服务化收入</h3><p>围绕设备、电子和跨境交付增加安装、维护、数字支持、合规和售后包，降低对一次性商品销售的依赖。</p><dl><dt>负责人</dt><dd>产品 + 交付</dd><dt>时点</dt><dd>90 天</dd><dt>指标</dt><dd>服务收入占比、续约率</dd></dl></article>
      </div>
    </div>
  </section>

  <section class="section white" id="evidence">
    <div class="section-inner">
      <div class="section-heading"><h2>证据与限制</h2><p>本报告只使用工作簿内数据。关键结论均可定位到原 Sheet 和范围；企业级决策仍需叠加自身订单、客户、成本和现金流数据。</p></div>
      <div class="method-grid">
        <div class="method-note">
          <strong style="color:var(--ink)">分析边界</strong>
          <p>历史数据截至 2024 年。2025–2026 数值来自 WTO 预测；Chart 16–18 为政策情景模拟。报告没有推断单个企业的收入、毛利或订单结果。</p>
          <p>来源文件：<a href="https://www.wto.org/english/res_e/booksp_e/trade_outlook25_data_e.xlsx">WTO Global Trade Outlook and Statistics 2025 数据工作簿</a>。</p>
        </div>
        <div class="table-wrap"><table aria-label="证据索引"><thead><tr><th>主题</th><th>Sheet</th><th>范围</th></tr></thead><tbody id="evidence-table"></tbody></table></div>
      </div>
    </div>
  </section>

  <footer class="footer"><div class="footer-inner">生成日期：<span id="generated-at"></span> · 单文件离线报告 · 预测与情景结果须结合企业实际数据复核</div></footer>
</main>

<script id="report-data" type="application/json">__REPORT_DATA__</script>
<script>
(() => {
  'use strict';
  const data = JSON.parse(document.getElementById('report-data').textContent);
  const $ = (selector) => document.querySelector(selector);
  const $$ = (selector) => [...document.querySelectorAll(selector)];
  const NS = 'http://www.w3.org/2000/svg';
  const colors = { teal:'#127369', blue:'#3568a8', amber:'#b7791f', red:'#b84c4c', green:'#43865c', line:'#d9ded9', muted:'#5d6966', ink:'#18201f' };
  const fmt = (v, digits=1) => `${v >= 0 ? '+' : '−'}${Math.abs(v).toFixed(digits)}%`;
  const pp = (v, digits=1) => `${v >= 0 ? '+' : '−'}${Math.abs(v).toFixed(digits)}pp`;
  const svgEl = (name, attrs={}) => { const n=document.createElementNS(NS,name); Object.entries(attrs).forEach(([k,v])=>n.setAttribute(k,v)); return n; };
  const clear = (el) => { while (el.firstChild) el.removeChild(el.firstChild); };
  const tooltip = (container) => { let t=container.querySelector('.tooltip'); if(!t){t=document.createElement('div');t.className='tooltip';container.appendChild(t);} return t; };
  function showTip(container, text, x, y) { const t=tooltip(container); t.textContent=text; t.classList.add('show'); const w=t.offsetWidth; const h=t.offsetHeight; t.style.left=`${Math.max(4,Math.min(container.clientWidth-w-4,x-w/2))}px`; t.style.top=`${Math.max(4,y-h-12)}px`; }
  function hideTip(container){ const t=container.querySelector('.tooltip'); if(t)t.classList.remove('show'); }
  function svgBase(container, height=320){ clear(container); const width=Math.max(320,container.clientWidth); const svg=svgEl('svg',{viewBox:`0 0 ${width} ${height}`,'aria-hidden':'true'}); container.appendChild(svg); return {svg,width,height}; }
  function text(svg,x,y,content,attrs={}){ const n=svgEl('text',{x,y,...attrs}); n.textContent=content; svg.appendChild(n); return n; }
  function linePath(points){ return points.map((p,i)=>`${i?'L':'M'}${p[0]},${p[1]}`).join(' '); }

  function renderOutlook(mode='adjusted'){
    const el=$('#outlook-chart'); const {svg,width,height}=svgBase(el,330); const m={l:48,r:20,t:18,b:42}; const w=width-m.l-m.r,h=height-m.t-m.b;
    const ys=[-2,0,2,4,6,8]; const y=v=>m.t+h-(v+2)/10*h; const x=i=>m.l+i*w/3;
    const forecast=svgEl('rect',{x:x(1)+w/6,y:m.t,width:w/2,height:h,fill:'#f5ecdb',opacity:.48}); svg.appendChild(forecast);
    ys.forEach(v=>{svg.appendChild(svgEl('line',{x1:m.l,x2:width-m.r,y1:y(v),y2:y(v),stroke:colors.line}));text(svg,m.l-9,y(v)+4,String(v),{'text-anchor':'end',fill:colors.muted,'font-size':12});});
    data.outlook.years.forEach((yr,i)=>text(svg,x(i),height-14,String(yr),{'text-anchor':'middle',fill:colors.muted,'font-size':12,'font-weight':yr>=2025?700:400}));
    [['goods',colors.teal],['services',colors.blue]].forEach(([key,color])=>{
      const vals=data.outlook[mode][key]; const pts=vals.map((v,i)=>[x(i),y(v)]); svg.appendChild(svgEl('path',{d:linePath(pts),fill:'none',stroke:color,'stroke-width':3}));
      pts.forEach((p,i)=>{ const c=svgEl('circle',{cx:p[0],cy:p[1],r:5,fill:'#fff',stroke:color,'stroke-width':3,tabindex:0}); svg.appendChild(c); const label=`${key==='goods'?'商品':'服务'} ${data.outlook.years[i]}：${fmt(vals[i])}`; c.addEventListener('mouseenter',()=>showTip(el,label,p[0],p[1])); c.addEventListener('mouseleave',()=>hideTip(el)); c.addEventListener('focus',()=>showTip(el,label,p[0],p[1])); c.addEventListener('blur',()=>hideTip(el)); if(i===3) text(svg,p[0]-4,p[1]-11,`${vals[i].toFixed(1)}%`,{'text-anchor':'end',fill:color,'font-size':12,'font-weight':700}); });
    });
    text(svg,x(2.5),m.t+16,'预测',{'text-anchor':'middle',fill:colors.amber,'font-size':11,'font-weight':700});
  }

  function renderRegion(year='2025'){
    const el=$('#region-chart'); const {svg,width,height}=svgBase(el,300); const items=data.regionContributions[year]; const m={l:118,r:38,t:15,b:28}; const w=width-m.l-m.r; const max=2; const x=v=>m.l+(v+2)/4*w; const rowH=(height-m.t-m.b)/items.length;
    svg.appendChild(svgEl('line',{x1:x(0),x2:x(0),y1:m.t,y2:height-m.b,stroke:colors.ink,'stroke-width':1}));
    items.forEach((d,i)=>{const y=m.t+i*rowH+rowH*.22; const x0=x(0),xv=x(d.value); text(svg,m.l-10,y+14,d.label,{'text-anchor':'end',fill:colors.muted,'font-size':12}); const r=svgEl('rect',{x:Math.min(x0,xv),y,width:Math.max(2,Math.abs(xv-x0)),height:rowH*.45,fill:d.value>=0?colors.teal:colors.red,rx:2});svg.appendChild(r);text(svg,d.value>=0?xv+7:xv-7,y+14,pp(d.value,2),{'text-anchor':d.value>=0?'start':'end',fill:d.value>=0?colors.teal:colors.red,'font-size':12,'font-weight':700});});
    text(svg,width-m.r,height-7,`全球合计 ${fmt(data.regionContributions.totals[year],2)}`,{'text-anchor':'end',fill:colors.ink,'font-size':12,'font-weight':700});
  }

  const productNames={'Agricultural products':'农产品','Fuels and mining products':'燃料与矿业','Iron and steel':'钢铁','Chemicals':'化工','Office and telecommunications equipment':'办公与通信设备','of which: electronic components':'电子元件','Automotive products':'汽车','Other machinery  a':'其他机械','Textiles':'纺织品','Clothing':'服装'};
  const serviceNames={'Transport':'运输','Travel':'旅行','Other commercial services':'其他商业服务','of which: Digitally delivered services':'数字交付服务','Goods related services':'货物相关服务'};
  function renderBars(id,items,nameMap,maxAbs=10){
    const el=$(id); const {svg,width,height}=svgBase(el,Math.max(300,items.length*31+45)); const m={l:150,r:40,t:15,b:28}; const w=width-m.l-m.r; const x=v=>m.l+(v+maxAbs)/(maxAbs*2)*w; const rh=(height-m.t-m.b)/items.length; svg.appendChild(svgEl('line',{x1:x(0),x2:x(0),y1:m.t,y2:height-m.b,stroke:colors.ink}));
    items.forEach((d,i)=>{const y=m.t+i*rh+rh*.2,xv=x(d.value),x0=x(0);text(svg,m.l-10,y+13,nameMap[d.label]||d.label,{'text-anchor':'end',fill:colors.muted,'font-size':11});const rect=svgEl('rect',{x:Math.min(x0,xv),y,width:Math.max(2,Math.abs(xv-x0)),height:rh*.48,fill:d.value>=0?colors.teal:colors.red,rx:2});svg.appendChild(rect);text(svg,d.value>=0?xv+6:xv-6,y+13,fmt(d.value,1),{'text-anchor':d.value>=0?'start':'end',fill:d.value>=0?colors.teal:colors.red,'font-size':11,'font-weight':700});});
  }

  const marketNames={'United States of America':'美国','China':'中国','Germany':'德国','United Kingdom':'英国','Netherlands':'荷兰','France':'法国','India':'印度','Mexico':'墨西哥','United Arab Emirates  1':'阿联酋','Canada':'加拿大','Singapore':'新加坡','Chinese Taipei':'中国台北','Viet Nam':'越南','Malaysia':'马来西亚','Brazil':'巴西','Saudi Arabia, Kingdom of':'沙特阿拉伯','Thailand':'泰国'};
  function renderMarket(){
    const el=$('#market-chart'); const {svg,width,height}=svgBase(el,390); const m={l:58,r:30,t:24,b:50}; const w=width-m.l-m.r,h=height-m.t-m.b; const x=v=>m.l+Math.max(-5,Math.min(18,v)+5)/23*w; const logMin=Math.log10(200),logMax=Math.log10(3600); const y=v=>m.t+h-(Math.log10(v)-logMin)/(logMax-logMin)*h;
    [-5,0,5,10,15].forEach(v=>{svg.appendChild(svgEl('line',{x1:x(v),x2:x(v),y1:m.t,y2:m.t+h,stroke:colors.line}));text(svg,x(v),height-25,`${v}%`,{'text-anchor':'middle',fill:colors.muted,'font-size':11});});
    [250,500,1000,2000,3500].forEach(v=>{svg.appendChild(svgEl('line',{x1:m.l,x2:m.l+w,y1:y(v),y2:y(v),stroke:colors.line}));text(svg,m.l-9,y(v)+4,String(v),{'text-anchor':'end',fill:colors.muted,'font-size':11});});
    data.markets.forEach(d=>{const cx=x(d.growth),cy=y(d.value),r=5+Math.sqrt(d.share)*2.2;const focus=d.growth>=8;const c=svgEl('circle',{cx,cy,r,fill:focus?colors.amber:colors.blue,opacity:focus?.82:.58,stroke:'#fff','stroke-width':2,tabindex:0});svg.appendChild(c);const name=marketNames[d.name]||d.name; const label=`${name}：进口额 ${d.value.toFixed(1)} 十亿美元，增速 ${fmt(d.growth,1)}`;c.addEventListener('mouseenter',()=>showTip(el,label,cx,cy));c.addEventListener('mouseleave',()=>hideTip(el));c.addEventListener('focus',()=>showTip(el,label,cx,cy));c.addEventListener('blur',()=>hideTip(el));if(focus||['美国','中国'].includes(name)){const right=d.growth>13;text(svg,right?cx-r-3:cx+r+3,cy+4,name,{'text-anchor':right?'end':'start',fill:colors.ink,'font-size':11,'font-weight':focus?700:400});}});
    text(svg,m.l+w/2,height-6,'2024 年进口增速',{'text-anchor':'middle',fill:colors.muted,'font-size':11}); text(svg,12,m.t+h/2,'进口额',{'text-anchor':'middle',fill:colors.muted,'font-size':11,transform:`rotate(-90 12 ${m.t+h/2})`});
  }

  function renderTariff(){
    const el=$('#tariff-chart'); const {svg,width,height}=svgBase(el,330); const m={l:126,r:42,t:18,b:28}; const w=width-m.l-m.r; const x=v=>m.l+(v+4.6)/4.6*w; const rh=(height-m.t-m.b)/data.tariffScenarios.length; svg.appendChild(svgEl('line',{x1:x(0),x2:x(0),y1:m.t,y2:height-m.b,stroke:colors.ink}));
    data.tariffScenarios.forEach((d,i)=>{const y=m.t+i*rh; text(svg,m.l-10,y+22,d.name,{'text-anchor':'end',fill:colors.muted,'font-size':11}); [[d.trade,colors.red,8,'贸易'],[d.gdp,colors.amber,32,'GDP']].forEach(([v,c,off,label])=>{const xv=x(v);svg.appendChild(svgEl('rect',{x:xv,y:y+off,width:x(0)-xv,height:14,fill:c,rx:2}));text(svg,xv-5,y+off+11,pp(v,2),{'text-anchor':'end',fill:c,'font-size':10,'font-weight':700});});});
    text(svg,width-m.r,height-6,'深色：贸易  浅色：GDP',{'text-anchor':'end',fill:colors.muted,'font-size':11});
  }

  const exposureNames={can:'加拿大',mex:'墨西哥',chn:'中国',jpn:'日本',kor:'韩国',ind:'印度',gbr:'英国',e27:'欧盟27',bra:'巴西',aus:'澳大利亚',sea:'东南亚'};
  function renderExposure(){
    const el=$('#exposure-chart'); const {svg,width,height}=svgBase(el,330); const m={l:45,r:24,t:18,b:42}; const w=width-m.l-m.r,h=height-m.t-m.b; const x=v=>m.l+v/85*w,y=v=>m.t+(0.1-v)/1.9*h;
    [0,20,40,60,80].forEach(v=>{svg.appendChild(svgEl('line',{x1:x(v),x2:x(v),y1:m.t,y2:m.t+h,stroke:colors.line}));text(svg,x(v),height-17,`${v}%`,{'text-anchor':'middle',fill:colors.muted,'font-size':11});});[-1.5,-1,-.5,0].forEach(v=>{svg.appendChild(svgEl('line',{x1:m.l,x2:m.l+w,y1:y(v),y2:y(v),stroke:colors.line}));text(svg,m.l-7,y(v)+4,String(v),{'text-anchor':'end',fill:colors.muted,'font-size':11});});
    data.usExposure.forEach(d=>{const cx=x(d.share),cy=y(d.gdp),focus=['can','mex','chn'].includes(d.code);const c=svgEl('circle',{cx,cy,r:focus?7:4.5,fill:focus?colors.red:colors.blue,opacity:focus?.86:.52,stroke:'#fff','stroke-width':1.5,tabindex:0});svg.appendChild(c);const name=exposureNames[d.code]||d.code.toUpperCase();const label=`${name}：对美出口占比 ${d.share.toFixed(1)}%，GDP 增长变化 ${pp(d.gdp,2)}`;c.addEventListener('mouseenter',()=>showTip(el,label,cx,cy));c.addEventListener('mouseleave',()=>hideTip(el));c.addEventListener('focus',()=>showTip(el,label,cx,cy));c.addEventListener('blur',()=>hideTip(el));if(focus)text(svg,cx+(d.code==='mex'?-8:8),cy-10,name,{'text-anchor':d.code==='mex'?'end':'start',fill:colors.ink,'font-size':11,'font-weight':700});});
  }

  function populateTables(){
    const focusMarkets=data.markets.filter(d=>d.growth>=9).sort((a,b)=>b.growth-a.growth).slice(0,6);
    $('#market-table').innerHTML=focusMarkets.map(d=>{const name=marketNames[d.name]||d.name;const judgment=d.value>=500?'规模与增速兼具':'高增长，先验证品类匹配';return `<tr><td><strong>${name}</strong></td><td class="num">${d.value.toFixed(1)} 十亿美元</td><td class="num positive">${fmt(d.growth,1)}</td><td><span class="tag ${d.value>=500?'grow':'watch'}">${judgment}</span></td></tr>`;}).join('');
    $('#diversion-table').innerHTML=data.tradeDiversion.filter(d=>!['China','United States'].includes(d.region)).map(d=>`<tr><td>${d.region}</td><td class="num ${d.importsChina>=0?'positive':'negative'}">${fmt(d.importsChina,1)}</td><td class="num ${d.exportsUs>=0?'positive':'negative'}">${fmt(d.exportsUs,1)}</td><td class="num">${pp(d.importShareChina,2)}</td><td class="num">${pp(d.exportShareUs,2)}</td></tr>`).join('');
    $('#evidence-table').innerHTML=data.evidence.map(d=>`<tr><td>${d.topic}</td><td>${d.sheet}</td><td><code>${d.range}</code></td></tr>`).join('');
  }

  function renderAll(){ renderOutlook($('.segmented [data-outlook-mode][aria-pressed="true"]').dataset.outlookMode); renderRegion($('.segmented [data-region-year][aria-pressed="true"]').dataset.regionYear); renderBars('#product-chart',data.products,productNames,11); renderBars('#service-chart',data.services,serviceNames,7); renderMarket(); renderTariff(); renderExposure(); }
  $$('[data-outlook-mode]').forEach(btn=>btn.addEventListener('click',()=>{$$('[data-outlook-mode]').forEach(b=>b.setAttribute('aria-pressed',String(b===btn)));renderOutlook(btn.dataset.outlookMode);}));
  $$('[data-region-year]').forEach(btn=>btn.addEventListener('click',()=>{$$('[data-region-year]').forEach(b=>b.setAttribute('aria-pressed',String(b===btn)));renderRegion(btn.dataset.regionYear);}));
  $('#generated-at').textContent=data.meta.generatedAt;
  populateTables(); renderAll();
  let resizeTimer; window.addEventListener('resize',()=>{clearTimeout(resizeTimer);resizeTimer=setTimeout(renderAll,120);});
})();
</script>
</body>
</html>
'''


if __name__ == "__main__":
    main()
