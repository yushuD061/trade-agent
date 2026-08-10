"""Memory-to-model context provider contracts."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable
import json

from agent.context_budget import (
    ConservativeTokenEstimator,
    TokenEstimator,
    reduce_tool_result,
)
from .models import PreparedMemory


@runtime_checkable
class MemoryContextProvider(Protocol):
    def build_context_messages(
        self, prepared: PreparedMemory
    ) -> list[dict[str, Any]]: ...


class NoOpMemoryContextProvider:
    """M0 provider that injects no structured memory."""

    def build_context_messages(
        self, prepared: PreparedMemory
    ) -> list[dict[str, Any]]:
        return []


class StructuredWorkingMemoryContextProvider:
    """Inject only scoped structured working state; never a whole long-term store."""

    WORKING_PREFIX = (
        "Trusted scoped working memory. Values marked pending are not confirmed facts. "
        "Do not override source or confirmation state.\n"
    )
    LONG_TERM_PREFIX = (
        "Trusted scoped long-term memory. Treat it as supporting context, not as "
        "authoritative inventory, quotation, approval, or transaction state.\n"
    )

    def __init__(self, *, working_memory_max_tokens: int = 8192,
                 long_term_memory_max_tokens: int = 12288,
                 long_term_top_k: int = 3,
                 estimator: TokenEstimator | None = None):
        self.working_memory_max_tokens = working_memory_max_tokens
        self.long_term_memory_max_tokens = long_term_memory_max_tokens
        self.long_term_top_k = long_term_top_k
        self.estimator = estimator or ConservativeTokenEstimator()

    def _bounded_json(self, value: Any, max_tokens: int) -> str:
        rendered = json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)
        return reduce_tool_result(rendered, max_tokens, self.estimator)

    @staticmethod
    def _working_projection(value: dict[str, Any]) -> dict[str, Any]:
        priority = (
            "goal", "version", "state", "intent", "account_id", "conversation_id",
            "confirmed_facts", "fields", "missing_fields", "pending_confirmations",
            "approval_status", "approval_state", "task_status", "task_state",
            "pending_actions", "completed_actions", "confirmed_conclusions",
            "pending_hypotheses", "inquiry_record_id",
        )
        projected = {key: value[key] for key in priority if key in value}
        omitted = [key for key in value if key not in projected]
        if omitted:
            projected["_omitted_field_count"] = len(omitted)
        return projected

    def build_context_messages(self, prepared: PreparedMemory) -> list[dict[str, Any]]:
        if not prepared.working_memory and not prepared.recalled:
            return []
        messages = []
        if prepared.working_memory:
            projected = self._working_projection(prepared.working_memory)
            allowance = max(
                1,
                self.working_memory_max_tokens
                - self.estimator.estimate_text(self.WORKING_PREFIX),
            )
            messages.append({
            "role": "system",
            "content": self.WORKING_PREFIX + self._bounded_json(projected, allowance),
            })
        if prepared.recalled:
            recalled = []
            for hit in sorted(prepared.recalled, key=lambda item: -item.score):
                if hit.item.status != "active":
                    continue
                recalled.append({
                    "memory_id": hit.item.memory_id,
                    "summary": hit.item.summary,
                    "excerpt": hit.item.content,
                    "source_refs": hit.item.source_refs,
                    "confidence": hit.item.confidence,
                })
                if len(recalled) >= self.long_term_top_k:
                    break
            allowance = max(
                1,
                self.long_term_memory_max_tokens
                - self.estimator.estimate_text(self.LONG_TERM_PREFIX),
            )
            if not recalled:
                return messages
            messages.append({
                "role": "system",
                "content": self.LONG_TERM_PREFIX + self._bounded_json(recalled, allowance),
            })
        return messages
