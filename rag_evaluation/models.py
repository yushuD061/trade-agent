from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from trade_rag.contracts import Actor


@dataclass(frozen=True)
class EvaluationSample:
    sample_id: str
    question: str
    reference_answer: str
    relevant_document_ids: frozenset[str]
    relevant_parent_ids: frozenset[str]
    relevant_child_ids: frozenset[str]
    actor: Actor

    @classmethod
    def from_dict(cls, payload: dict[str, Any], *, line_number: int) -> "EvaluationSample":
        sample_id = _required_text(payload, "id", line_number)
        question = _required_text(payload, "question", line_number)
        reference = _required_text(payload, "reference_answer", line_number)
        document_ids = _string_set(payload.get("relevant_document_ids", []), "relevant_document_ids", line_number)
        parent_ids = _string_set(payload.get("relevant_parent_ids", []), "relevant_parent_ids", line_number)
        child_ids = _string_set(payload.get("relevant_child_ids", []), "relevant_child_ids", line_number)
        if not document_ids and not parent_ids and not child_ids:
            raise ValueError(
                f"line {line_number}: at least one relevant document, parent or child ID is required"
            )

        actor_payload = payload.get("actor", {})
        if not isinstance(actor_payload, dict):
            raise ValueError(f"line {line_number}: actor must be an object")
        actor_id = actor_payload.get("actor_id", "rag-evaluation")
        business_unit_id = actor_payload.get("business_unit_id", "default")
        roles = _string_set(actor_payload.get("roles", []), "actor.roles", line_number)
        if not isinstance(actor_id, str) or not actor_id.strip():
            raise ValueError(f"line {line_number}: actor.actor_id must be a non-empty string")
        if not isinstance(business_unit_id, str) or not business_unit_id.strip():
            raise ValueError(f"line {line_number}: actor.business_unit_id must be a non-empty string")
        return cls(
            sample_id=sample_id,
            question=question,
            reference_answer=reference,
            relevant_document_ids=document_ids,
            relevant_parent_ids=parent_ids,
            relevant_child_ids=child_ids,
            actor=Actor(actor_id.strip(), roles, business_unit_id.strip()),
        )


def _required_text(payload: dict[str, Any], name: str, line_number: int) -> str:
    value = payload.get(name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"line {line_number}: {name} must be a non-empty string")
    return value.strip()


def _string_set(value: Any, name: str, line_number: int) -> frozenset[str]:
    if not isinstance(value, list) or any(not isinstance(item, str) or not item.strip() for item in value):
        raise ValueError(f"line {line_number}: {name} must be a list of non-empty strings")
    return frozenset(item.strip() for item in value)


def load_dataset(path: str | Path) -> list[EvaluationSample]:
    source = Path(path)
    samples: list[EvaluationSample] = []
    seen: set[str] = set()
    for line_number, raw in enumerate(source.read_text(encoding="utf-8-sig").splitlines(), start=1):
        if not raw.strip():
            continue
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"line {line_number}: invalid JSON: {exc.msg}") from exc
        if not isinstance(payload, dict):
            raise ValueError(f"line {line_number}: each JSONL row must be an object")
        sample = EvaluationSample.from_dict(payload, line_number=line_number)
        if sample.sample_id in seen:
            raise ValueError(f"line {line_number}: duplicate id {sample.sample_id!r}")
        seen.add(sample.sample_id)
        samples.append(sample)
    if not samples:
        raise ValueError("evaluation dataset is empty")
    return samples
