"""生成并审查 excel-analysis-report 的中文阶段提示词。"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

REQUIRED_PHASE_KEYS = {"编号", "名称", "目标", "输入", "提示词", "输出要求", "审查点"}
ALLOWED_TERMS = {"Excel", "HTML", "JSON", "ReAct", "WTO", "KPI", "LLM", "Sheet"}


def load_registry(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def validate_registry(registry: dict) -> dict:
    errors: list[str] = []
    warnings: list[str] = []
    if registry.get("语言") != "中文":
        errors.append("语言必须设置为中文")
    if registry.get("状态") not in {"待确认", "已批准", "已停用"}:
        errors.append("状态必须为待确认、已批准或已停用")
    phases = registry.get("阶段", [])
    ids = [item.get("编号") for item in phases]
    if len(ids) != len(set(ids)):
        errors.append("阶段编号重复")
    for item in phases:
        missing = REQUIRED_PHASE_KEYS - set(item)
        if missing:
            errors.append(f"阶段 {item.get('编号')} 缺少字段：{sorted(missing)}")
        for key in ("目标", "提示词"):
            text = str(item.get(key, ""))
            words = set(re.findall(r"[A-Za-z]{3,}", text)) - ALLOWED_TERMS
            if words:
                warnings.append(f"阶段 {item.get('编号')} 的{key}含未登记英文词：{sorted(words)}")
        if len(item.get("审查点", [])) < 3:
            errors.append(f"阶段 {item.get('编号')} 至少需要三个审查点")
    required_ids = {"objective", "data_understanding", "independent_analysis", "business_attribution", "challenge", "kpi_design", "chart_design", "synthesis"}
    if set(ids) != required_ids:
        errors.append("阶段集合与当前工作流不一致")
    return {"通过": not errors, "错误": errors, "警告": warnings, "版本": registry.get("版本"), "状态": registry.get("状态"), "阶段数": len(phases)}


def phase_map(registry: dict) -> dict[str, dict]:
    return {item["编号"]: item for item in registry["阶段"]}


def build_messages(registry: dict, phase_id: str, context: dict, issues: list[str] | None = None, allow_pending: bool = False) -> list[dict]:
    if registry.get("状态") != "已批准" and not allow_pending:
        raise ValueError("提示词尚未批准")
    phase = phase_map(registry).get(phase_id)
    if phase is None:
        raise KeyError(f"未知阶段：{phase_id}")
    payload = {
        "当前阶段": phase["名称"],
        "阶段目标": phase["目标"],
        "执行要求": phase["提示词"],
        "输出要求": phase["输出要求"],
        "审查点": phase["审查点"],
        "输入上下文": context,
        "需要修复的问题": issues or [],
    }
    return [
        {"role": "system", "content": registry["系统提示词"]},
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description="生成或审查阶段提示词")
    parser.add_argument("command", choices=["validate", "render"])
    parser.add_argument("registry", type=Path)
    parser.add_argument("phase", nargs="?")
    parser.add_argument("--context", type=Path)
    parser.add_argument("--allow-pending", action="store_true")
    args = parser.parse_args()
    registry = load_registry(args.registry)
    if args.command == "validate":
        result = validate_registry(registry)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["通过"] else 1
    if not args.phase or not args.context:
        parser.error("render 需要 phase 和 --context")
    context = json.loads(args.context.read_text(encoding="utf-8"))
    print(json.dumps(build_messages(registry, args.phase, context, allow_pending=args.allow_pending), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
