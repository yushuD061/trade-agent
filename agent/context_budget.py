"""Shared context budgeting, conservative token estimates, and safe reductions."""

from __future__ import annotations

import copy
import json
import math
from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable


class ContextBudgetError(RuntimeError):
    """Raised when protected request content cannot fit the configured window."""

    code = "context_required_content_exceeds_budget"

    def __init__(self) -> None:
        super().__init__(self.code)


@dataclass(frozen=True)
class ContextBudget:
    context_window_tokens: int
    max_output_tokens: int
    safety_margin_tokens: int
    working_memory_max_tokens: int = 8192
    long_term_memory_max_tokens: int = 12288
    history_summary_max_tokens: int = 8192
    tool_result_max_tokens: int = 16384
    tool_results_total_max_tokens: int = 24576

    def __post_init__(self) -> None:
        values = (
            self.context_window_tokens, self.max_output_tokens,
            self.safety_margin_tokens, self.working_memory_max_tokens,
            self.long_term_memory_max_tokens, self.history_summary_max_tokens,
            self.tool_result_max_tokens, self.tool_results_total_max_tokens,
        )
        if min(values) < 1:
            raise ValueError("context budget values must be positive")
        if self.max_output_tokens + self.safety_margin_tokens >= self.context_window_tokens:
            raise ValueError("context output reserve and safety margin exceed the window")

    @property
    def max_input_tokens(self) -> int:
        return (
            self.context_window_tokens
            - self.max_output_tokens
            - self.safety_margin_tokens
        )


@dataclass(frozen=True)
class ContextUsage:
    input_tokens: int
    tool_definition_tokens: int
    working_memory_tokens: int = 0
    long_term_memory_tokens: int = 0
    history_summary_tokens: int = 0
    tool_result_tokens: int = 0
    trimmed_tokens: int = 0


@runtime_checkable
class TokenEstimator(Protocol):
    def estimate_text(self, text: str) -> int: ...
    def estimate_value(self, value: Any) -> int: ...
    def estimate_messages(self, messages: list[dict[str, Any]]) -> int: ...


class ConservativeTokenEstimator:
    """Dependency-free upper-leaning estimate for mixed Chinese/English JSON."""

    message_overhead = 12

    def estimate_text(self, text: str) -> int:
        if not text:
            return 0
        char_estimate = math.ceil(len(text) / 4)
        byte_estimate = math.ceil(len(text.encode("utf-8")) / 3)
        return max(1, char_estimate, byte_estimate)

    def estimate_value(self, value: Any) -> int:
        serialized = json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)
        return self.estimate_text(serialized)

    def estimate_messages(self, messages: list[dict[str, Any]]) -> int:
        return sum(
            self.message_overhead + self.estimate_value(message)
            for message in messages
        )


def truncate_text_to_tokens(
    text: str, max_tokens: int, estimator: TokenEstimator,
) -> str:
    if estimator.estimate_text(text) <= max_tokens:
        return text
    marker = "\n...[content omitted to fit context budget]...\n"
    if estimator.estimate_text(marker) > max_tokens:
        marker = "[omitted]"
    if estimator.estimate_text(marker) > max_tokens:
        return ""
    low, high = 0, len(text) // 2
    best = marker
    while low <= high:
        keep = (low + high) // 2
        candidate = text[:keep] + marker + (text[-keep:] if keep else "")
        if estimator.estimate_text(candidate) <= max_tokens:
            best, low = candidate, keep + 1
        else:
            high = keep - 1
    return best


def _reduce_json(value: Any, string_chars: int, array_items: int) -> Any:
    if isinstance(value, dict):
        return {str(key): _reduce_json(item, string_chars, array_items)
                for key, item in value.items()}
    if isinstance(value, list):
        kept = [_reduce_json(item, string_chars, array_items)
                for item in value[:array_items]]
        if len(value) > array_items:
            kept.append({"_omitted_items": len(value) - array_items})
        return kept
    if isinstance(value, str) and len(value) > string_chars:
        half = max(1, string_chars // 2)
        return value[:half] + "...[omitted]..." + value[-half:]
    return value


def reduce_tool_result(
    content: str, max_tokens: int, estimator: TokenEstimator,
) -> str:
    if estimator.estimate_text(content) <= max_tokens:
        return content
    try:
        parsed = json.loads(content)
    except (TypeError, ValueError):
        return truncate_text_to_tokens(content, max_tokens, estimator)
    for string_chars, array_items in ((2048, 50), (1024, 20), (512, 10), (256, 5)):
        reduced = _reduce_json(parsed, string_chars, array_items)
        rendered = json.dumps(reduced, ensure_ascii=False, sort_keys=True)
        if estimator.estimate_text(rendered) <= max_tokens:
            return rendered
    rendered = json.dumps(_reduce_json(parsed, 128, 2), ensure_ascii=False, sort_keys=True)
    return truncate_text_to_tokens(rendered, max_tokens, estimator)


class ContextBudgetManager:
    WORKING_PREFIX = "Trusted scoped working memory."
    LONG_TERM_PREFIX = "Trusted scoped long-term memory."
    SUMMARY_PREFIXES = ("[Bounded history summary]", "[历史摘要]")

    def __init__(self, budget: ContextBudget, estimator: TokenEstimator | None = None):
        self.budget = budget
        self.estimator = estimator or ConservativeTokenEstimator()

    def fit(
        self, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None,
    ) -> tuple[list[dict[str, Any]], ContextUsage]:
        fitted = copy.deepcopy(messages)
        tools_tokens = self.estimator.estimate_value(tools or [])
        before = self.estimator.estimate_messages(fitted) + tools_tokens
        self._reduce_tool_results(fitted)
        if self._total(fitted, tools_tokens) > self.budget.max_input_tokens:
            self._drop_long_term_memory(fitted, tools_tokens)
        if self._total(fitted, tools_tokens) > self.budget.max_input_tokens:
            self._drop_old_turns(fitted, tools_tokens)
        if self._total(fitted, tools_tokens) > self.budget.max_input_tokens:
            self._drop_history_summaries(fitted, tools_tokens)
        total = self._total(fitted, tools_tokens)
        if total > self.budget.max_input_tokens:
            raise ContextBudgetError()
        return fitted, self._usage(fitted, tools_tokens, max(0, before - total))

    def _total(self, messages: list[dict[str, Any]], tools_tokens: int) -> int:
        return self.estimator.estimate_messages(messages) + tools_tokens

    @staticmethod
    def _content(message: dict[str, Any]) -> str:
        return message.get("content") if isinstance(message.get("content"), str) else ""

    def _reduce_tool_results(self, messages: list[dict[str, Any]]) -> None:
        indexes = [index for index, message in enumerate(messages)
                   if message.get("role") == "tool"]
        remaining = self.budget.tool_results_total_max_tokens
        for index in reversed(indexes):
            content = self._content(messages[index])
            allowance = min(self.budget.tool_result_max_tokens, max(0, remaining))
            if allowance <= 0:
                reduced = ""
            else:
                reduced = reduce_tool_result(content, allowance, self.estimator)
                if self.estimator.estimate_text(reduced) > allowance:
                    reduced = ""
            messages[index]["content"] = reduced
            remaining -= self.estimator.estimate_text(reduced)
            remaining = max(0, remaining)

    def _drop_long_term_memory(
        self, messages: list[dict[str, Any]], tools_tokens: int,
    ) -> None:
        for message in list(messages):
            content = self._content(message)
            if not content.startswith(self.LONG_TERM_PREFIX):
                continue
            header, separator, payload = content.partition("\n")
            try:
                recalled = json.loads(payload)
            except (TypeError, ValueError):
                recalled = None
            if isinstance(recalled, list):
                while recalled and self._total(messages, tools_tokens) > self.budget.max_input_tokens:
                    recalled.pop()  # Context providers order highest score first.
                    message["content"] = header + separator + json.dumps(
                        recalled, ensure_ascii=False, sort_keys=True,
                    )
            if self._total(messages, tools_tokens) > self.budget.max_input_tokens:
                messages.remove(message)

    def _drop_old_turns(self, messages: list[dict[str, Any]], tools_tokens: int) -> None:
        while self._total(messages, tools_tokens) > self.budget.max_input_tokens:
            user_indexes = [index for index, item in enumerate(messages)
                            if item.get("role") == "user"]
            if len(user_indexes) <= 1:
                return
            start = user_indexes[0]
            end = user_indexes[1]
            del messages[start:end]

    def _drop_history_summaries(
        self, messages: list[dict[str, Any]], tools_tokens: int,
    ) -> None:
        if self._total(messages, tools_tokens) <= self.budget.max_input_tokens:
            return
        messages[:] = [message for message in messages if not self._content(message).startswith(
            self.SUMMARY_PREFIXES
        )]

    def _usage(
        self, messages: list[dict[str, Any]], tools_tokens: int, trimmed: int,
    ) -> ContextUsage:
        categories = {"working": 0, "long": 0, "summary": 0, "tool": 0}
        for message in messages:
            content = self._content(message)
            tokens = self.estimator.estimate_value(message) + self.estimator.message_overhead
            if content.startswith(self.WORKING_PREFIX):
                categories["working"] += tokens
            elif content.startswith(self.LONG_TERM_PREFIX):
                categories["long"] += tokens
            elif content.startswith(self.SUMMARY_PREFIXES):
                categories["summary"] += tokens
            elif message.get("role") == "tool":
                categories["tool"] += tokens
        return ContextUsage(
            self._total(messages, tools_tokens), tools_tokens,
            categories["working"], categories["long"], categories["summary"],
            categories["tool"], trimmed,
        )
