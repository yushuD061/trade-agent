"""
记忆压缩器模块

MemoryConsolidator 负责压缩对话历史，防止 Token 超限：
- 估算消息列表的 Token 数量
- 当超过预算时，保留关键消息，压缩旧消息为摘要
- 摘要追加写入 HISTORY.md 文件，记录压缩历史

使用示例：
    consolidator = MemoryConsolidator(
        provider=llm_provider,
        workspace="/path/to/project",
        token_budget=6000
    )

    # 在添加新消息前检查是否需要压缩
    compressed_messages = await consolidator.maybe_consolidate(messages)
"""

import json
import os
import inspect
from datetime import datetime
from typing import Any
from privacy import sanitize_text, safe_print as print

from providers.base import LLMProvider
from agent.context_budget import (
    ConservativeTokenEstimator,
    TokenEstimator,
    truncate_text_to_tokens,
)
from agent.memory_runtime.compaction import plan_complete_turns


class MemoryConsolidator:
    """
    记忆压缩器

    当对话历史过长时，自动压缩旧消息为摘要，保留关键信息。
    """

    def __init__(
        self,
        provider: LLMProvider,
        workspace: str,
        token_budget: int = 6000,
        estimator: TokenEstimator | None = None,
        summary_max_tokens: int = 8192,
    ) -> None:
        """
        Args:
            provider: LLM 提供方实例，用于生成摘要
            workspace: 工作区路径，用于写入 HISTORY.md
            token_budget: Token 预算，超过时触发压缩
        """
        self.provider = provider
        self.workspace = workspace
        self.token_budget = token_budget
        self.estimator = estimator or ConservativeTokenEstimator()
        self.summary_max_tokens = summary_max_tokens

    def estimate_tokens(self, messages: list[dict[str, Any]]) -> int:
        """
        估算消息列表的 Token 数量

        遍历所有消息，累加 len(json.dumps(msg, ensure_ascii=False)) // 2。
        这是一个粗略估算，假设平均每个 Token 约占 2 个字符。

        Args:
            messages: 消息列表

        Returns:
            int: 估算的 Token 数量
        """
        return self.estimator.estimate_messages(messages)

    async def maybe_consolidate(
        self, messages: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        """
        检查并压缩对话历史

        如果 estimate_tokens(messages) <= token_budget，直接返回原 messages。
        否则：
        a. 保留第一条（system prompt）和最后 6 条消息不动
        b. 取中间的旧消息（要被压缩的部分）
        c. 调用 _summarize(old_messages) 生成摘要
        d. 用一条 {"role": "system", "content": "[历史摘要]: {摘要内容}"} 替换旧消息
        e. 把摘要追加写入 workspace/memory/HISTORY.md（带时间戳）
        f. 返回压缩后的 messages 列表

        Args:
            messages: 当前消息列表

        Returns:
            list[dict]: 压缩后的消息列表（或原列表）
        """
        # 估算 Token 数量
        estimated_tokens = self.estimate_tokens(messages)

        # 如果未超预算，直接返回
        if estimated_tokens <= self.token_budget:
            return messages
        
        print(f"\n  🗜️ Token 预算超出（{estimated_tokens}/{self.token_budget}），正在压缩...")

        if len(messages) < 2:
            return messages
        first_msg = messages[0]
        history_budget = max(1, self.token_budget - self.estimate_tokens([first_msg]))
        plan = plan_complete_turns(
            messages[1:], max_turns=3, token_budget=history_budget,
            estimator=self.estimator,
        )
        if not plan.needed:
            return messages
        old_messages = list(plan.evicted)

        print(f"压缩对话历史: Token {estimated_tokens} > {self.token_budget}, 压缩 {len(old_messages)} 条旧消息...")

        # 调用 _summarize 生成摘要
        try:
            summary = await self._summarize(old_messages)
        except Exception:
            return messages

        # 用一条系统消息替换旧消息
        summary_msg = {
            "role": "system",
            "content": f"[历史摘要]: {summary}",
        }

        # 构造压缩后的消息列表
        compressed_messages = [first_msg, summary_msg, *plan.retained]

        # 写入 HISTORY.md
        self._save_to_history(summary, len(old_messages))

        print(f"压缩完成: Token 从 {estimated_tokens} 降至约 {self.estimate_tokens(compressed_messages)}")

        return compressed_messages

    async def _summarize(self, messages: list[dict[str, Any]]) -> str:
        """
        生成旧消息的摘要

        把旧消息拼接成文本，构造摘要请求发给 provider.chat()。
        如果调用失败，返回默认文本。

        Args:
            messages: 要压缩的旧消息列表

        Returns:
            str: 摘要文本
        """
        # 拼接旧消息为文本
        conversation_text = []
        for msg in messages:
            role = msg.get("role", "unknown")
            content = msg.get("content", "")

            # 跳过工具调用消息（太长且不重要）
            if msg.get("tool_calls") or msg.get("tool_call_id"):
                continue

            conversation_text.append(f"{role}: {content}")

        conversation_str = "\n".join(conversation_text)

        # 构造摘要请求
        summary_request = [
            {
                "role": "user",
                "content": f"""请用 3-5 句话概括以下对话的关键信息，保留重要的事实和结论，省略过程细节和寒暄。只输出摘要，不要其他内容。

对话内容：
{conversation_str}"""
            }
        ]

        # 调用 LLM 生成摘要
        try:
            request = {"messages": summary_request, "tools": None}
            if "max_output_tokens" in inspect.signature(self.provider.chat).parameters:
                request["max_output_tokens"] = 2048
            response = await self.provider.chat(**request)

            # 提取摘要内容
            if response.content:
                return truncate_text_to_tokens(
                    response.content.strip(), self.summary_max_tokens, self.estimator,
                )
            raise RuntimeError("history_summary_unavailable")

        except Exception as e:
            print(f"警告: 摘要生成失败 - {e}")
            raise

    def _save_to_history(self, summary: str, original_count: int) -> None:
        """
        追加写入压缩历史到 HISTORY.md

        格式："## {当前时间}\n压缩了 {original_count} 条旧消息\n\n{summary}\n\n---\n"

        Args:
            summary: 摘要内容
            original_count: 压缩的旧消息数量
        """
        # 构建文件路径
        history_dir = os.path.join(self.workspace, "workspace", "memory")
        history_file = os.path.join(history_dir, "HISTORY.md")

        # 确保目录存在
        os.makedirs(history_dir, exist_ok=True)

        # 构建写入内容
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        content = f"""## {current_time}
压缩了 {original_count} 条旧消息

{summary}

---

"""

        # 追加写入
        try:
            with open(history_file, "a", encoding="utf-8") as f:
                f.write(sanitize_text(content))
        except Exception as e:
            print(f"警告: 写入 HISTORY.md 失败 - {e}")
