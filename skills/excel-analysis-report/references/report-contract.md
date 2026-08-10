# 单阶段报告契约

## analysis.json 最小结构

```json
{
  "meta": {"title": "", "period": "", "audience": "", "source": {}},
  "questions": [{"id": "q1", "text": "", "status": "covered"}],
  "facts": [{"id": "f1", "text": "", "source": {"sheet": "", "range": ""}}],
  "metrics": [{"id": "m1", "label": "", "value": 0, "unit": "", "baseline": "", "source": {}}],
  "conclusions": [{"id": "c1", "title": "", "text": "", "metric_ids": [], "diagnosis_ids": [], "counter_signal": "", "confidence": "medium"}],
  "diagnoses": [{"id": "d1", "conclusion_id": "c1", "direction": "", "reason": "", "status": "supported"}],
  "details": [{"id": "a1", "title": "", "text": "", "chart": {}, "metric_ids": []}],
  "notes": [{"type": "scope|risk|assumption|limitation", "text": ""}],
  "open_questions": [],
  "presentation": {"sections": ["conclusions", "diagnosis", "kpis", "details", "notes"], "visible": {}, "chart_overrides": {}, "colors": {}}
}
```

`presentation` 只在生成时控制静态页面的顺序、显隐、图表标题覆盖和配色，不是页面打开后的可编辑状态，也不生成独立状态文件。

## 硬门禁

渲染器必须先调用分析包校验。以下任一条件不满足时拒绝生成 HTML：

- `open_questions` 存在任何项目。
- 指标卡不是四至六个，或缺少比较、业务含义、驱动、决策信号、来源和置信度。
- 结论没有关联有效指标或诊断，或者没有反向信号。
- 图表缺少对象、期间和单位明确的标题、标题下结论、参考线、标注或 `58/42` 展示规格。
- 来源字段缺失，关键问题覆盖率低于百分之八十，或存在禁用表达。

未决问题由 Agent 在对话中逐项向用户确认；问题解决并重新执行受影响阶段后，`open_questions` 必须为空。报告内不展示未决问题。

## 0.3.0 已批准扩展

指标卡在基础字段之外包含：

```json
{
  "comparison_label": "比较对象与期间",
  "comparison_value": 0,
  "change_abs": 0,
  "change_rate": 0,
  "change_display": "用于卡片显示的对比变化",
  "business_meaning": "该变化影响哪项经营判断",
  "primary_driver": "主要业务驱动",
  "decision_signal": "负责人需要关注的方向",
  "confidence": "high|medium|low"
}
```

当比较基准为零、跨越正负值或相对增幅没有业务意义时，`change_rate` 可以为 `null`，但必须提供 `change_abs` 和 `change_display`。

详细分析中的图表规格包含：

```json
{
  "title": "对象、期间与单位",
  "subtitle_conclusion": "位于标题下方的结论句",
  "type": "line|bar|waterfall|stacked_bar|scatter",
  "orientation": "vertical|horizontal",
  "reference_lines": [],
  "annotations": [],
  "forecast_range": "",
  "layout": {"desktop": "chart-left-analysis-right", "chart_ratio": 58, "analysis_ratio": 42, "height": 300}
}
```
