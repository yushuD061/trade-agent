---
name: excel-analysis-report
description: 从单个多 Sheet .xlsx 和用户指定的业务分析目标生成面向业务负责人的单一、完全离线 HTML 数据分析报告。先完成数据体检、子数据集整理、八阶段 ReAct 深度分析和质量门禁；任何未决问题都会阻断报告生成并要求先在对话中确认。用户要求 Excel 分析、区域或产品机会、趋势、风险、管理报告或离线 HTML 时使用。
---

# Excel 分析管理报告

执行“确定性数据处理 + 八阶段 ReAct 分析 + 质量门禁 + 单次正式渲染”的单阶段交付流程。输入只能是一个 `.xlsx`，允许多个 Sheet；原始工作簿只读，输出文件写入独立目录。

## 工作流

1. 读取用户分析目标，不擅自扩大范围；记录时间、地区、产品、比较基准和受众。
2. 运行 `scripts/inspect_workbook.py <input.xlsx> <inspection.json>`。解析器失败时使用只读 `openpyxl` 兼容回退，并在 inspection 中标记。
3. 将原始表整理为只包含分析所需字段的子数据集，并保留来源 Sheet、单元格范围、单位和过滤条件。
4. 读取 [references/workflow-prompts.json](references/workflow-prompts.json)，仅使用状态为“已批准”的提示词版本。使用 `scripts/analysis_harness.py` 按 [references/analysis-loop.md](references/analysis-loop.md) 分阶段调用 NanoClaw Provider。每一阶段只接收必要上下文并输出结构化 JSON；不要输出或保存隐藏思维链。
5. 将阶段产物合并为 `analysis.json`，运行 `scripts/validate_analysis.py analysis.json`。指标、归因、图表、来源或其他质量门禁未通过时回到指定阶段，不生成报告。
6. 检查 `open_questions`。只要存在任何未决问题，就停止工作流并在对话中逐项向用户确认；问题解决后重新执行受影响阶段，报告内不得展示未决问题。
7. 运行 `scripts/render_report.py analysis.json output.html`。渲染器再次执行完整门禁，只生成一个静态、完全离线的正式 HTML。

## ReAct 使用规则

NanoClaw 的 ReAct 是 Agent 的思考/行动循环，不是前端框架。不要为本 Skill 引入 React、Vue、构建工具或网络依赖。阶段控制、重试次数和阈值由工作流状态控制；模型只负责阶段内分析。

报告固定结构为：结论、可能性诊断、主要指标卡、具体分析、口径与注释。不要生成“管理层摘要”“证据图”或带“所以”的结论句；已知风险、假设和限制统一进入“口径与注释”。未决问题只在对话中处理，不进入报告。

`presentation` 仅是 Agent 在生成时确定的展示配置，可控制区块顺序、显隐、图表标题覆盖和颜色。报告打开后不提供编辑、排序、改色、显隐、审批或状态导出功能。

## 提示词管理

1. 只在 `references/workflow-prompts.json` 维护工作流提示词，不在 Harness 中复制提示词正文。
2. 修改提示词时递增版本并将状态设为“待确认”，运行 `scripts/prompt_manager.py validate references/workflow-prompts.json`。
3. 人工确认分析思路、指标卡和图表方向后，将状态改为“已批准”；未批准版本不得用于正式分析。
4. 将硬性字段、数量、未决问题和离线要求放入代码门禁；提示词只管理分析方法、业务语义和表达方式。

## 参考与脚本

- 阶段输入输出和停止条件：阅读 [references/analysis-loop.md](references/analysis-loop.md)。
- 工作流提示词、版本、状态和审查记录：阅读 [references/workflow-prompts.json](references/workflow-prompts.json)。
- 分析 JSON 和正式报告门禁：阅读 [references/report-contract.md](references/report-contract.md)。
- 检查工作簿：`scripts/inspect_workbook.py`。
- 控制多轮 LLM 调用、重试和状态恢复：`scripts/analysis_harness.py`。
- 生成并自动审查阶段提示词：`scripts/prompt_manager.py`。
- 校验分析包：`scripts/validate_analysis.py`。
- 渲染唯一正式页：`scripts/render_report.py`。
