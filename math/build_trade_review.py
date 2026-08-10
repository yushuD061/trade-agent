"""Build the WTO example analysis package used by excel-analysis-report."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE_DATA = ROOT / "global-trade-outlook-2023-2026.data.json"
OUTPUT = ROOT / "global-trade-outlook-2023-2026.analysis.json"


def main() -> None:
    raw = json.loads(SOURCE_DATA.read_text(encoding="utf-8"))
    products = sorted(raw["products"], key=lambda item: item["value"], reverse=True)
    data = {
        "meta": {
            "title": "2023–2026 年全球贸易走势与经营机会",
            "period": "2023–2026",
            "audience": "外贸企业负责人",
            "generatedAt": str(date.today()),
            "source": {"name": raw["meta"]["sourceFile"], "publisher": "WTO", "url": raw["meta"]["sourceUrl"]},
        },
        "questions": [
            {"id": "q1", "text": "全球商品与服务贸易在 2025–2026 年如何变化？", "status": "covered"},
            {"id": "q2", "text": "哪些区域、市场和产品方向值得优先验证？", "status": "covered"},
            {"id": "q3", "text": "关税与贸易转移将如何改变需求和市场暴露？", "status": "covered"},
        ],
        "facts": [
            {"id": "f1", "text": "WTO 调整情景下，2025 年商品贸易量增速为 -0.19%。", "source": {"sheet": "Table 1", "range": "F6"}},
            {"id": "f2", "text": "2025 年服务贸易量预计增长 3.95%。", "source": {"sheet": "Table 2", "range": "F6"}},
            {"id": "f3", "text": "2025 年北美对全球商品贸易增长贡献为 -1.71 个百分点。", "source": {"sheet": "Chart 2", "range": "AA13"}},
            {"id": "f4", "text": "办公及通信设备贸易增长 9.83%，电子元件增长 6.28%。", "source": {"sheet": "Chart 4", "range": "M12:O13"}},
        ],
        "metrics": [
            {"id": "m1", "label": "2025 商品贸易增速", "value": -0.19, "unit": "%", "baseline": "WTO 原基线 2.74%", "comparison_label": "WTO 原基线", "comparison_value": 2.74, "change_abs": -2.93, "change_rate": -107.0, "change_display": "较基线低 2.93pp", "business_meaning": "商品订单需求由增长转为近停滞", "primary_driver": "关税冲击与北美需求收缩", "decision_signal": "下调依赖商品增量的销售计划", "confidence": "high", "source": {"sheet": "Table 1", "range": "D6:F6"}},
            {"id": "m2", "label": "2025 服务贸易增速", "value": 3.95, "unit": "%", "baseline": "WTO 原基线 5.09%", "comparison_label": "WTO 原基线", "comparison_value": 5.09, "change_abs": -1.14, "change_rate": -22.4, "change_display": "较基线低 1.14pp", "business_meaning": "服务需求仍显著强于商品贸易", "primary_driver": "数字交付与货物相关服务保持增长", "decision_signal": "评估售后、数字支持与合规服务收入", "confidence": "high", "source": {"sheet": "Table 2", "range": "D6:F6"}},
            {"id": "m3", "label": "北美出口量变化", "value": -12.61, "unit": "%", "baseline": "全球商品贸易 -0.19%", "comparison_label": "全球商品贸易", "comparison_value": -0.19, "change_abs": -12.42, "change_rate": None, "change_display": "较全球低 12.42pp", "business_meaning": "北美构成商品新增订单的主要拖累", "primary_driver": "关税暴露与对美贸易集中", "decision_signal": "压力测试北美客户和报价", "confidence": "high", "source": {"sheet": "Table 1", "range": "F6:F14"}},
            {"id": "m4", "label": "办公及通信设备增速", "value": 9.83, "unit": "%", "baseline": "所列品类中位数 1.37%", "comparison_label": "所列品类中位数", "comparison_value": 1.37, "change_abs": 8.46, "change_rate": 617.5, "change_display": "高出中位数 8.46pp", "business_meaning": "产品机会集中在数字基础设施链条", "primary_driver": "办公通信与电子元件需求领先", "decision_signal": "优先验证相关 SKU 与客户匹配", "confidence": "medium", "source": {"sheet": "Chart 4", "range": "M4:O17"}},
            {"id": "m5", "label": "越南进口增长", "value": 16.35, "unit": "%", "baseline": "美国进口增长 6.03%", "comparison_label": "美国进口增长", "comparison_value": 6.03, "change_abs": 10.32, "change_rate": 171.1, "change_display": "增速高 10.32pp", "business_meaning": "亚洲替代市场增长更快但规模较小", "primary_driver": "区域供应链重组与进口扩张", "decision_signal": "先验证品类适配和回款条件", "confidence": "medium", "source": {"sheet": "Appendix Table 1", "range": "H6:K42"}},
            {"id": "m6", "label": "已实施关税冲击", "value": -2.93, "unit": "pp", "baseline": "政策不确定性冲击 -0.53pp", "comparison_label": "政策不确定性情景", "comparison_value": -0.53, "change_abs": -2.40, "change_rate": None, "change_display": "负向冲击扩大 2.40pp", "business_meaning": "固定关税假设会低估订单与毛利风险", "primary_driver": "关税成本与政策外溢叠加", "decision_signal": "报价和供应链采用多情景管理", "confidence": "high", "source": {"sheet": "Chart 16", "range": "L3:M3"}},
        ],
        "conclusions": [
            {"id": "c1", "title": "2025 年是商品贸易的政策冲击年，服务业务构成缓冲", "text": "商品贸易由 2.74% 基线下修至 -0.19%，而服务贸易仍增长 3.95%。经营计划需要把商品订单承压与服务收入韧性分开管理，不能沿用单一总盘增速。", "metric_ids": ["m1", "m2", "m6"], "diagnosis_ids": ["d1", "d2"], "counter_signal": "2026 年商品贸易预测回升至 2.51%；当前下滑不能直接外推为长期萎缩。", "confidence": "high"},
            {"id": "c2", "title": "北美拖累集中，新增市场应优先验证亚洲和中东需求", "text": "北美出口量预计下降 12.61%，同时越南、阿联酋、马来西亚和中国台北的进口增长较快。市场组合应降低对单一北美增量的依赖，并以品类适配、准入成本和回款条件筛选替代市场。", "metric_ids": ["m3", "m5"], "diagnosis_ids": ["d3", "d4"], "counter_signal": "高增长市场的绝对进口规模普遍低于美国，分散化不能替代大市场客户经营。", "confidence": "medium"},
            {"id": "c3", "title": "产品机会集中在数字基础设施相关品类，不是普遍商品复苏", "text": "办公及通信设备增长 9.83%、电子元件增长 6.28%，明显强于钢铁、燃料矿产和汽车。产品扩张应优先围绕数字基础设施供应链做客户验证，并保持对传统周期品的库存纪律。", "metric_ids": ["m4"], "diagnosis_ids": ["d5", "d6"], "counter_signal": "宏观品类增速不等于企业可获得订单，仍受产品认证、客户结构、价格和产能约束。", "confidence": "medium"},
            {"id": "c4", "title": "关税改变的不只是成本，还会重排贸易流向和竞争位置", "text": "已实施关税使 2025 年商品贸易增速下降 2.93 个百分点；更强情景的降幅扩大至 4.26 个百分点。报价、原产地、供应链和渠道策略需要采用情景管理，而不是使用固定关税假设。", "metric_ids": ["m6"], "diagnosis_ids": ["d7", "d8"], "counter_signal": "贸易转移的方向来自模型情景，不是企业订单预测；实际承接能力取决于产能、合规和客户迁移速度。", "confidence": "high"},
        ],
        "diagnoses": [
            {"id": "d1", "conclusion_id": "c1", "direction": "关税直接压低跨境商品流量", "reason": "已实施关税情景与商品贸易基线的差额达到 -2.93 个百分点。", "status": "supported"},
            {"id": "d2", "conclusion_id": "c1", "direction": "可数字交付和货物相关服务保持需求", "reason": "数字交付服务增长 5.63%，货物相关服务增长 5.87%，高于服务总体。", "status": "supported"},
            {"id": "d3", "conclusion_id": "c2", "direction": "北美政策暴露造成区域性收缩", "reason": "北美对 2025 年全球增量贡献为 -1.71 个百分点，远弱于欧洲、亚洲和其他地区。", "status": "supported"},
            {"id": "d4", "conclusion_id": "c2", "direction": "供应链重组带动替代进口中心", "reason": "越南、马来西亚、中国台北和阿联酋进口增速较高，但需要企业级订单数据验证。", "status": "plausible"},
            {"id": "d5", "conclusion_id": "c3", "direction": "数字基础设施投资支撑设备需求", "reason": "办公通信设备和电子元件的贸易增速领先多数商品类别。", "status": "plausible"},
            {"id": "d6", "conclusion_id": "c3", "direction": "传统周期品仍受价格和工业周期约束", "reason": "钢铁下降 5.79%、燃料矿产下降 5.27%、汽车下降 0.99%。", "status": "supported"},
            {"id": "d7", "conclusion_id": "c4", "direction": "关税抬升到岸成本并压缩需求", "reason": "四种政策情景均对贸易和 GDP 增速产生负向影响。", "status": "supported"},
            {"id": "d8", "conclusion_id": "c4", "direction": "采购来源与转口路径重排", "reason": "模型显示亚洲（不含中国）、最不发达国家等地区对美出口变化方向不同。", "status": "plausible"},
        ],
        "details": [
            {"id": "a1", "title": "商品与服务贸易走势", "text": "2025 年商品与服务出现明显分化，2026 年两者均恢复增长，但商品恢复仍低于无政策冲击基线。", "business_takeaway": "经营计划应把商品订单承压与服务收入韧性分开管理。", "attribution": "关税冲击主要作用于跨境商品流量；数字交付和货物相关服务保持较高增速。", "limitation": "2025–2026 年为预测值，不能直接作为企业订单预算。", "metric_ids": ["m1", "m2"], "source": raw["outlook"]["source"], "chart": {"type": "line", "orientation": "vertical", "title": "全球商品与服务贸易量增速｜2023–2026｜%", "subtitle_conclusion": "商品贸易在 2025 年近停滞，服务贸易仍保持约 4% 增长", "labels": raw["outlook"]["years"], "series": [{"name": "商品", "values": raw["outlook"]["adjusted"]["goods"], "color": "#216e66"}, {"name": "服务", "values": raw["outlook"]["adjusted"]["services"], "color": "#3568a8"}], "reference_lines": [{"value": 0, "label": "零增长"}], "annotations": [{"series": "商品", "label": "2025 近停滞", "index": 2}, {"series": "服务", "label": "服务保持韧性", "index": 2}], "forecast_range": "2025–2026", "layout": {"desktop": "chart-left-analysis-right", "chart_ratio": 58, "analysis_ratio": 42, "height": 300}}},
            {"id": "a2", "title": "产品结构分化", "text": "设备和数字相关品类领先，钢铁、燃料矿产和汽车承压。产品决策需要区分结构性需求与价格周期。", "business_takeaway": "新增产品验证应集中在数字基础设施相关供应链，而不是普遍扩充商品线。", "attribution": "办公通信设备和电子元件领先；传统周期品受工业周期、价格和贸易政策共同影响。", "limitation": "宏观品类名称需要映射到企业 SKU、认证和客户结构。", "metric_ids": ["m4"], "source": "Chart 4 M4:O17", "chart": {"type": "bar", "orientation": "horizontal", "title": "主要产品类别贸易增速｜最新可得期｜%", "subtitle_conclusion": "办公通信设备领先，钢铁和燃料矿产明显承压", "labels": [{"Office and telecommunications equipment": "办公通信", "of which: electronic components": "电子元件", "Agricultural products": "农产品", "Clothing": "服装", "Chemicals": "化工", "Textiles": "纺织", "Other machinery  a": "其他机械", "Automotive products": "汽车", "Fuels and mining products": "燃料矿产", "Iron and steel": "钢铁"}[x["label"]] for x in products], "series": [{"name": "增速", "values": [x["value"] for x in products], "color": "#216e66"}], "reference_lines": [{"value": 0, "label": "零增长"}, {"value": 1.37, "label": "品类中位数"}], "annotations": [{"series": "增速", "label": "增速最高", "index": 0}, {"series": "增速", "label": "降幅最大", "index": 9}], "forecast_range": "", "layout": {"desktop": "chart-left-analysis-right", "chart_ratio": 58, "analysis_ratio": 42, "height": 300}}},
            {"id": "a3", "title": "关税情景压力测试", "text": "随着政策不确定性和外溢效应增强，贸易增速损失从 0.53 个百分点扩大至 4.26 个百分点。企业应为报价有效期、关税承担和替代供应预设情景。", "business_takeaway": "报价有效期、关税承担和替代供应不能采用单一固定假设。", "attribution": "关税直接抬升到岸成本，政策不确定性进一步延迟采购和投资。", "limitation": "该结果来自 WTO 模型情景，不是企业销量预测。", "metric_ids": ["m6"], "source": "Chart 16 K2:O4", "chart": {"type": "bar", "orientation": "horizontal", "title": "关税情景对 2025 年增速的影响｜百分点", "subtitle_conclusion": "已实施关税冲击显著高于单纯政策不确定性，更强外溢情景继续扩大下行风险", "labels": [x["name"] for x in raw["tariffScenarios"]], "series": [{"name": "贸易", "values": [x["trade"] for x in raw["tariffScenarios"]], "color": "#b84c4c"}, {"name": "GDP", "values": [x["gdp"] for x in raw["tariffScenarios"]], "color": "#b7791f"}], "reference_lines": [{"value": 0, "label": "无冲击"}], "annotations": [{"series": "贸易", "label": "贸易冲击最大", "index": 3}], "forecast_range": "2025 情景", "layout": {"desktop": "chart-left-analysis-right", "chart_ratio": 58, "analysis_ratio": 42, "height": 300}}},
        ],
        "notes": [
            {"type": "scope", "text": "历史数据截至 2024 年；2025–2026 年为 WTO 预测或政策情景。"},
            {"type": "assumption", "text": "关税冲击和贸易转移来自 WTO Global Trade Model，不等同于企业销量预测。"},
            {"type": "risk", "text": "本报告没有企业订单、毛利、客户、HS 编码、认证和现金流数据，不能直接确定企业级市场进入优先级。"},
            {"type": "limitation", "text": "市场增长率与绝对规模需要同时判断；宏观品类名称不能替代企业 SKU 映射。"},
        ],
        "open_questions": [],
        "analysis_process": {
            "phases": [
                {"phase": "objective", "attempt": 1, "status": "passed"},
                {"phase": "data_understanding", "attempt": 1, "status": "passed"},
                {"phase": "independent_analysis", "attempt": 1, "status": "passed"},
                {"phase": "business_attribution", "attempt": 1, "status": "passed"},
                {"phase": "challenge", "attempt": 2, "status": "passed", "issues": ["企业级数据缺失"]},
                {"phase": "kpi_design", "attempt": 1, "status": "passed"},
                {"phase": "chart_design", "attempt": 1, "status": "passed"},
                {"phase": "synthesis", "attempt": 1, "status": "passed"},
            ],
            "question_coverage": 1.0,
        },
        "presentation": {"sections": ["conclusions", "diagnosis", "kpis", "details", "notes"], "visible": {}, "chart_overrides": {}, "colors": {"primary": "#216e66", "accent": "#b7791f"}},
    }
    OUTPUT.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
