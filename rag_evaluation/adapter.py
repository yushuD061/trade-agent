from __future__ import annotations

from typing import Any

from trade_rag.contracts import QueryRequest, SearchResult
from trade_rag.generation import answer_with_citations
from trade_rag.pipeline import RagPipeline

from .models import EvaluationSample


def collect_sample(
    pipeline: RagPipeline,
    sample: EvaluationSample,
    *,
    top_k: int = 5,
    rerank: bool = True,
) -> dict[str, Any]:
    if top_k < 5:
        raise ValueError("top_k must be at least 5")
    request = QueryRequest(
        query=sample.question,
        actor=sample.actor,
        top_n=max(30, top_k),
        top_k=top_k,
        rerank=rerank,
    )
    trace = pipeline.retrieve(request)
    results = list(trace.results)
    rank = first_relevant_rank(sample, results[:5])
    if trace.route == "mysql":
        answer = {
            "status": "BUSINESS_DATA_REQUIRED",
            "answer": "该问题必须回查 MySQL 业务权威库。",
            "citations": [],
        }
    else:
        primary = trace.queries[0] if trace.queries else sample.question
        answer = answer_with_citations(primary, results, trace.status)
    generation_results = results[:3] if answer["status"] == "ANSWERED" else []
    return {
        "id": sample.sample_id,
        "user_input": sample.question,
        "response": str(answer["answer"]),
        "reference": sample.reference_answer,
        "retrieved_contexts": [_context(result) for result in generation_results],
        "retrieved": [
            {
                "rank": index,
                "document_id": result.source.document_id,
                "child_id": result.child.child_id,
                "parent_id": result.child.parent_id,
            }
            for index, result in enumerate(results[:5], start=1)
        ],
        "reference_document_ids": sorted(sample.relevant_document_ids),
        "reference_parent_ids": sorted(sample.relevant_parent_ids),
        "reference_child_ids": sorted(sample.relevant_child_ids),
        "first_relevant_rank": rank,
        "hit_at_3": int(rank is not None and rank <= 3),
        "hit_at_5": int(rank is not None and rank <= 5),
        "reciprocal_rank_at_5": 1.0 / rank if rank is not None and rank <= 5 else 0.0,
        "route": trace.route,
        "retrieval_status": trace.status,
        "retrieval_mode": trace.retrieval_mode,
        "query_count": len(trace.queries),
        "rerank_status": trace.rerank_status,
        "answer_status": answer["status"],
        "error": None,
    }


def first_relevant_rank(
    sample: EvaluationSample, results: list[SearchResult]
) -> int | None:
    for rank, result in enumerate(results, start=1):
        if sample.relevant_parent_ids and result.child.parent_id in sample.relevant_parent_ids:
            return rank
        if not sample.relevant_parent_ids:
            if sample.relevant_child_ids and result.child.child_id in sample.relevant_child_ids:
                return rank
            if not sample.relevant_child_ids and result.source.document_id in sample.relevant_document_ids:
                return rank
    return None


def to_ragas_sample(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "user_input": row["user_input"],
        "response": row["response"],
        "retrieved_contexts": row["retrieved_contexts"],
        "reference": row["reference"],
    }


def _context(result: SearchResult) -> str:
    return result.parent.text if result.parent is not None else result.child.text
