"""Versioned internal trade workflow templates.

Templates describe durable server-side work.  The browser may select a mode,
but it never invents steps or progress locally.
"""
from __future__ import annotations

from copy import deepcopy
from typing import Any

from agent.business.task_field_review import public_field_contract


TEMPLATE_ID = "trade_business_processing"
TEMPLATE_VERSION = 1
RUN_MODES = frozenset({"full", "organize", "monitor"})


def _step(key: str, *, dependencies: list[str] | None = None,
          risk: str = "safe") -> dict[str, Any]:
    return {
        "step_key": key,
        "label_key": f"task.step.{key}",
        "executor": key,
        "risk_level": risk,
        "audience": "workspace",
        "dependencies": list(dependencies or []),
    }


FULL_PLAN = [
    _step("business_preflight"),
    _step("source_ingestion", dependencies=["business_preflight"]),
    _step("content_parsing", dependencies=["source_ingestion"]),
    _step("data_normalization", dependencies=["content_parsing"]),
    _step("entity_resolution", dependencies=["data_normalization"]),
    _step("fact_extraction", dependencies=["entity_resolution"]),
    _step("authority_validation", dependencies=["fact_extraction"]),
    _step("uncertainty_triage", dependencies=["authority_validation"]),
    _step("human_resolution", dependencies=["uncertainty_triage"], risk="human_gate"),
    _step("business_record_building", dependencies=["human_resolution"]),
    _step("recommendation_or_draft", dependencies=["business_record_building"]),
    _step("workspace_review", dependencies=["recommendation_or_draft"], risk="human_gate"),
    _step("controlled_execution", dependencies=["workspace_review"], risk="external_effect"),
    _step("monitor_schedule", dependencies=["controlled_execution"]),
    _step("outcome_review", dependencies=["monitor_schedule"]),
]

ORGANIZE_PLAN = FULL_PLAN[:10]
MONITOR_PLAN = [
    _step("business_preflight"),
    _step("monitor_schedule", dependencies=["business_preflight"]),
    _step("outcome_review", dependencies=["monitor_schedule"]),
]


def plan_for_mode(mode: str) -> list[dict[str, Any]]:
    if mode == "full":
        return deepcopy(FULL_PLAN)
    if mode == "organize":
        return deepcopy(ORGANIZE_PLAN)
    if mode == "monitor":
        return deepcopy(MONITOR_PLAN)
    raise ValueError("task_mode_invalid")


def public_templates() -> dict[str, Any]:
    return {
        "template_id": TEMPLATE_ID,
        "template_version": TEMPLATE_VERSION,
        "inquiry_field_contract": public_field_contract(),
        "modes": [
            {"mode": mode, "steps": [item["step_key"] for item in plan_for_mode(mode)],
             "requires_sources": mode in {"full", "organize"},
             "requires_monitor_targets": mode == "monitor",
             "can_execute_external_actions": mode == "full"}
            for mode in ("full", "organize", "monitor")
        ],
    }
