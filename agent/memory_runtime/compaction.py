"""Complete-turn history compaction planning and safe summaries."""

from __future__ import annotations

import json
import inspect
from dataclasses import dataclass
from typing import Any, Awaitable, Callable

from agent.context_budget import (
    ConservativeTokenEstimator,
    TokenEstimator,
    truncate_text_to_tokens,
)


SummaryFunction = Callable[[list[dict[str, Any]]], Awaitable[str]]


@dataclass(frozen=True)
class CompactionPlan:
    original: tuple[dict[str, Any], ...]
    evicted: tuple[dict[str, Any], ...]
    retained: tuple[dict[str, Any], ...]

    @property
    def needed(self) -> bool:
        return bool(self.evicted)


def plan_complete_turns(
    history: list[dict[str, Any]], max_turns: int,
    token_budget: int | None = None, estimator: TokenEstimator | None = None,
) -> CompactionPlan:
    """Retain complete recent turns within both count and token limits."""
    if max_turns < 1:
        raise ValueError("max_turns must be positive")
    user_indices = [index for index, item in enumerate(history) if item.get("role") == "user"]
    token_estimator = estimator or ConservativeTokenEstimator()
    within_tokens = (
        token_budget is None
        or token_estimator.estimate_messages(history) <= token_budget
    )
    if len(user_indices) <= max_turns and within_tokens:
        return CompactionPlan(tuple(history), (), tuple(history))
    boundary_position = max(0, len(user_indices) - max_turns)
    if token_budget is not None:
        while boundary_position < len(user_indices) - 1:
            candidate = history[user_indices[boundary_position]:]
            if token_estimator.estimate_messages(candidate) <= token_budget:
                break
            boundary_position += 1
    boundary = user_indices[boundary_position]
    evicted, retained = history[:boundary], history[boundary:]
    validate_tool_groups(retained)
    return CompactionPlan(tuple(history), tuple(evicted), tuple(retained))


def validate_tool_groups(messages: list[dict[str, Any]]) -> None:
    """Reject retained histories containing an orphaned tool result or call."""
    call_ids: set[str] = set()
    result_ids: set[str] = set()
    for message in messages:
        for call in message.get("tool_calls") or ():
            call_id = call.get("id")
            if call_id:
                call_ids.add(str(call_id))
        if message.get("role") == "tool" and message.get("tool_call_id"):
            result_ids.add(str(message["tool_call_id"]))
    if call_ids != result_ids:
        raise ValueError("incomplete_tool_group")


class ProviderTurnSummarizer:
    """Bounded summary adapter used only after complete-turn selection."""

    def __init__(self, provider, *, model: str | None = None, max_chars: int = 24_000,
                 max_summary_tokens: int = 8192, estimator: TokenEstimator | None = None):
        self.provider, self.model, self.max_chars = provider, model, max_chars
        self.max_summary_tokens = max_summary_tokens
        self.estimator = estimator or ConservativeTokenEstimator()

    async def __call__(self, messages: list[dict[str, Any]]) -> str:
        safe_messages = []
        for item in messages:
            if (
                item.get("role") in {"user", "assistant"}
                or (item.get("role") == "system" and item.get("memory_compaction_id"))
            ) and isinstance(item.get("content"), str):
                safe_messages.append({"role": item["role"], "content": item["content"]})
        text = json.dumps(safe_messages, ensure_ascii=False)[: self.max_chars]
        request = {
            "messages": [{
                "role": "user",
                "content": (
                    "Summarize the following older complete conversation turns. Preserve decisions, "
                    "confirmed facts, unresolved questions, and source uncertainty. Do not claim any "
                    f"message was deleted. Return only the summary.\n\n{text}"
                ),
            }],
            "tools": None,
            "model": self.model,
        }
        if "max_output_tokens" in inspect.signature(self.provider.chat).parameters:
            request["max_output_tokens"] = 2048
        response = await self.provider.chat(**request)
        summary = (response.content or "").strip()
        if not summary:
            raise RuntimeError("history_summary_unavailable")
        return truncate_text_to_tokens(summary, self.max_summary_tokens, self.estimator)
