from __future__ import annotations

import math
import re
import sys
import types
from typing import Any

from .settings import RagasSettings


def evaluate_with_ragas(
    samples: list[dict[str, Any]],
    settings: RagasSettings,
    *,
    experiment_name: str,
    metric_names: tuple[str, ...] = (
        "faithfulness", "answer_relevancy", "context_recall",
    ),
) -> list[dict[str, float | None]]:
    """Evaluate one resumable batch with RAGAS 0.4.3."""
    if not samples:
        return []
    settings.validate_remote(require_embedding=True)
    _install_ragas_compatibility_shim()
    try:
        from langchain_openai import ChatOpenAI, OpenAIEmbeddings
        from ragas import EvaluationDataset, evaluate
        from ragas.embeddings import LangchainEmbeddingsWrapper
        from ragas.llms import LangchainLLMWrapper
        from ragas.metrics import Faithfulness, LLMContextRecall, ResponseRelevancy
        from ragas.run_config import RunConfig
    except ImportError as exc:
        raise RuntimeError(
            "RAGAS dependencies are missing; install rag_evaluation/requirements-ragas.txt "
            "into rag_evaluation/.venv"
        ) from exc

    judge = ChatOpenAI(
        model=settings.judge.model,
        api_key=settings.judge.api_key,
        base_url=_langchain_base_url(settings.judge.base_url),
        temperature=0.0,
        max_tokens=settings.judge_max_tokens,
        max_retries=2,
    )
    evaluator_llm = LangchainLLMWrapper(judge)
    metrics = []
    if "faithfulness" in metric_names:
        metrics.append(Faithfulness())
    if "answer_relevancy" in metric_names:
        embedding = OpenAIEmbeddings(
            model=settings.embedding.model,
            api_key=settings.embedding.api_key,
            base_url=_langchain_base_url(settings.embedding.base_url),
            max_retries=2,
            check_embedding_ctx_length=False,
        )
        evaluator_embeddings = LangchainEmbeddingsWrapper(embedding)
        metrics.append(ResponseRelevancy(
            llm=evaluator_llm,
            embeddings=evaluator_embeddings,
            strictness=1,
        ))
    if "context_recall" in metric_names:
        metrics.append(LLMContextRecall())
    if not metrics:
        raise ValueError("at least one RAGAS metric is required")
    dataset = EvaluationDataset.from_list(samples, name=experiment_name)
    result = evaluate(
        dataset=dataset,
        metrics=metrics,
        llm=evaluator_llm,
        run_config=RunConfig(
            timeout=settings.timeout_seconds,
            max_retries=2,
            max_workers=settings.max_workers,
            seed=settings.random_seed,
        ),
        experiment_name=experiment_name,
        raise_exceptions=False,
        show_progress=True,
    )
    dataframe = result.to_pandas()
    names = {name: _column(dataframe.columns, name) for name in metric_names}
    return [
        {name: _number(row[column]) if column else None for name, column in names.items()}
        for _, row in dataframe.iterrows()
    ]


def _install_ragas_compatibility_shim() -> None:
    module_name = "langchain_community.chat_models.vertexai"
    try:
        __import__(module_name)
    except ModuleNotFoundError:
        module = types.ModuleType(module_name)
        module.ChatVertexAI = type("ChatVertexAI", (), {})
        sys.modules[module_name] = module


def _langchain_base_url(value: str) -> str:
    return re.sub(r"/chat/completions/?$", "", value.rstrip("/"))


def _column(columns, name: str) -> str | None:
    return next(
        (column for column in columns if column == name or column.startswith(f"{name}(")),
        None,
    )


def _number(value: object) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None
