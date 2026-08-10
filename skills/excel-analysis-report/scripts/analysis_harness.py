"""面向 NanoClaw Provider 的分阶段分析控制器。"""
from __future__ import annotations

import hashlib
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from prompt_manager import build_messages, load_registry, phase_map, validate_registry

DEFAULT_REGISTRY = SCRIPT_DIR.parent / "references" / "workflow-prompts.json"


def digest(value: Any) -> str:
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def parse_json(text: str | None) -> dict:
    if not text:
        raise ValueError("阶段响应为空")
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = stripped.split("\n", 1)[1].rsplit("```", 1)[0]
    value = json.loads(stripped)
    if not isinstance(value, dict):
        raise ValueError("阶段响应必须是 JSON 对象")
    return value


def synthesis_issues(data: dict) -> list[str]:
    issues = []
    metric_ids = {m.get("id") for m in data.get("metrics", [])}
    diagnosis_ids = {d.get("id") for d in data.get("diagnoses", [])}
    questions = data.get("questions", [])
    if "open_questions" not in data:
        issues.append("合成结果缺少 open_questions 字段；无未决问题时必须返回空数组")
    for index, question in enumerate(data.get("open_questions", []), 1):
        identity = question.get("id") or f"第{index}项"
        text = question.get("text") or "未提供问题文本"
        issues.append(f"{identity}：仍有未决问题“{text}”，必须先返回用户确认，不能生成报告")
    if not 4 <= len(data.get("metrics", [])) <= 6:
        issues.append("指标卡数量必须为四至六个")
    for metric in data.get("metrics", []):
        required = ("comparison_label", "change_abs", "change_display", "business_meaning", "primary_driver", "decision_signal")
        if any(key not in metric or metric.get(key) in (None, "") for key in required):
            issues.append(f"{metric.get('id', 'unknown')}：指标卡缺少比较、业务含义、驱动或决策信号")
    if questions and sum(q.get("status") == "covered" for q in questions) / len(questions) < 0.8:
        issues.append("关键问题覆盖率低于百分之八十")
    for conclusion in data.get("conclusions", []):
        cid = conclusion.get("id", "unknown")
        if not conclusion.get("metric_ids") or not set(conclusion["metric_ids"]) <= metric_ids:
            issues.append(f"{cid}：缺少有效指标")
        linked = [x for x in conclusion.get("diagnosis_ids", []) if x in diagnosis_ids]
        if len(linked) < 2:
            issues.append(f"{cid}：可能性诊断少于两个")
        if not conclusion.get("counter_signal"):
            issues.append(f"{cid}：缺少反向信号")
    return issues


@dataclass
class AnalysisHarness:
    provider: Any
    model: str | None = None
    max_calls: int = 10
    state_path: Path | None = None
    prompt_registry_path: Path = DEFAULT_REGISTRY
    allow_pending_prompts: bool = False
    calls: int = 0
    artifacts: dict[str, dict] = field(default_factory=dict)
    events: list[dict] = field(default_factory=list)
    registry: dict = field(init=False)

    def __post_init__(self) -> None:
        self.registry = load_registry(self.prompt_registry_path)
        review = validate_registry(self.registry)
        if not review["通过"]:
            raise ValueError("提示词审查失败：" + "；".join(review["错误"]))

    def _context_for(self, phase: str, inputs: dict) -> dict:
        allowed = phase_map(self.registry)[phase]["输入"]
        merged = {**inputs, **self.artifacts}
        return {key: merged[key] for key in allowed if key in merged}

    async def _call(self, phase: str, context: dict, issues: list[str] | None = None) -> dict:
        if self.calls >= self.max_calls:
            raise RuntimeError("分析调用次数已达到上限")
        messages = build_messages(self.registry, phase, context, issues, self.allow_pending_prompts)
        response = await self.provider.chat(messages=messages, tools=None, model=self.model)
        self.calls += 1
        result = parse_json(response.content)
        self.events.append({"phase": phase, "attempt": 1 + sum(x["phase"] == phase for x in self.events), "input_hash": digest(messages), "output_hash": digest(result), "status": "completed", "prompt_version": self.registry["版本"]})
        self._save()
        return result

    def _save(self) -> None:
        if self.state_path:
            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            self.state_path.write_text(json.dumps({"calls": self.calls, "artifacts": self.artifacts, "events": self.events}, ensure_ascii=False, indent=2), encoding="utf-8")

    async def run(self, inputs: dict) -> dict:
        phase_ids = [item["编号"] for item in self.registry["阶段"]]
        for phase in phase_ids:
            result = await self._call(phase, self._context_for(phase, inputs))
            self.artifacts[phase] = result
        issues = synthesis_issues(self.artifacts["synthesis"])
        if issues and self.calls < self.max_calls:
            self.artifacts["synthesis"] = await self._call("synthesis", self._context_for("synthesis", inputs), issues)
            issues = synthesis_issues(self.artifacts["synthesis"])
        if issues:
            raise ValueError("质量门禁未通过：" + "；".join(issues))
        self._save()
        return self.artifacts["synthesis"]
