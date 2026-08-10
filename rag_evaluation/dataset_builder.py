from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .settings import PROJECT_ROOT, load_ragas_settings


@dataclass(frozen=True)
class SourceChunk:
    child_id: str
    parent_id: str
    document_id: str
    title: str
    child_text: str
    parent_text: str
    content_hash: str
    business_unit_id: str
    roles: tuple[str, ...]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate a traceable synthetic RAG evaluation dataset from the active SQLite index"
    )
    parser.add_argument("--size", type=int, default=1000)
    parser.add_argument(
        "--output", type=Path,
        default=Path("rag_evaluation/datasets/ragas_1000.jsonl"),
    )
    parser.add_argument("--max-retries-per-chunk", type=int, default=5)
    parser.add_argument("--overwrite", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.size <= 0:
        raise SystemExit("--size must be greater than 0")
    if args.max_retries_per_chunk <= 0:
        raise SystemExit("--max-retries-per-chunk must be greater than 0")
    output = args.output.resolve()
    partial = output.with_suffix(output.suffix + ".partial")
    audit_path = output.with_suffix(".audit.json")
    if output.exists() and not args.overwrite:
        raise SystemExit(f"output already exists: {output}; use --overwrite to replace it")
    if args.overwrite:
        partial.unlink(missing_ok=True)

    settings = load_ragas_settings()
    settings.validate_remote(require_embedding=False)
    settings.dataset_generator.validate("RAGAS dataset generator")
    sources, database_path = load_source_chunks()
    if not sources:
        raise SystemExit("the active SQLite index contains no source chunks")
    quotas = distribute(args.size, sources)
    existing = load_partial(partial)
    _validate_partial(existing, sources)
    questions = {_normalize_question(str(row["question"])) for row in existing}
    by_child: dict[str, list[dict[str, Any]]] = {}
    for row in existing:
        by_child.setdefault(str(row["source_child_id"]), []).append(row)

    from openai import OpenAI

    client = OpenAI(
        api_key=settings.dataset_generator.api_key,
        base_url=settings.dataset_generator.base_url,
        timeout=settings.timeout_seconds,
        max_retries=1,
    )
    for source_index, source in enumerate(sources, start=1):
        target = quotas[source.child_id]
        rows = by_child.setdefault(source.child_id, [])
        attempts = 0
        while len(rows) < target and attempts < args.max_retries_per_chunk:
            attempts += 1
            needed = target - len(rows)
            requested = min(needed, settings.dataset_batch_size)
            try:
                raw = _generate(
                    client,
                    model=settings.dataset_generator.model,
                    source=source,
                    count=requested,
                    max_tokens=settings.dataset_max_tokens,
                )
                candidates = _parse_candidates(raw)
            except Exception as exc:
                print(
                    f"[{source_index}/{len(sources)}] {source.child_id} attempt "
                    f"{attempts} failed: {type(exc).__name__}:{exc}",
                    flush=True,
                )
                if attempts >= args.max_retries_per_chunk:
                    raise
                continue
            for candidate in candidates:
                row = _candidate_row(candidate, source)
                if row is None:
                    continue
                normalized = _normalize_question(str(row["question"]))
                if normalized in questions:
                    continue
                questions.add(normalized)
                rows.append(row)
                existing.append(row)
                if len(rows) >= target:
                    break
            _write_jsonl_atomic(partial, existing)
        if len(rows) != target:
            raise RuntimeError(
                f"{source.child_id} produced {len(rows)}/{target} valid unique samples; "
                "the partial checkpoint is preserved for resume"
            )
        print(f"[{source_index}/{len(sources)}] {source.child_id}: {len(rows)}/{target}", flush=True)

    ordered = []
    sequence = 1
    for source in sources:
        for row in by_child[source.child_id][: quotas[source.child_id]]:
            row = dict(row)
            digest = hashlib.sha256(str(row["question"]).encode("utf-8")).hexdigest()[:10]
            row["id"] = f"ragas-{sequence:04d}-{digest}"
            ordered.append(row)
            sequence += 1
    if len(ordered) != args.size:
        raise RuntimeError(f"dataset size mismatch: {len(ordered)} != {args.size}")
    output.parent.mkdir(parents=True, exist_ok=True)
    _write_jsonl_atomic(output, ordered)
    audit = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset": str(output),
        "rows": len(ordered),
        "unique_questions": len({_normalize_question(str(row["question"])) for row in ordered}),
        "source_chunks": len(sources),
        "source_documents": len({source.document_id for source in sources}),
        "source_database": str(database_path),
        "source_database_sha256": _sha256_file(database_path),
        "generator_model": settings.dataset_generator.model,
        "review_status": "synthetic_pending_human_review",
        "quota_min": min(quotas.values()),
        "quota_max": max(quotas.values()),
    }
    audit_path.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    partial.unlink(missing_ok=True)
    print(json.dumps(audit, ensure_ascii=False, indent=2))
    return 0


def load_source_chunks() -> tuple[list[SourceChunk], Path]:
    settings = load_ragas_settings()  # also loads the project root .env
    del settings
    configured = os.environ.get("RAG_SQLITE_INDEX_PATH", "workspace/knowledge_base/rag_index.db")
    path = Path(configured)
    if not path.is_absolute():
        path = (PROJECT_ROOT / path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"SQLite RAG index not found: {path}")
    connection = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute(
            """SELECT c.child_id,c.parent_id,c.document_id,c.child_text,
                      c.child_content_hash,p.parent_text,d.source_title,d.business_unit_id,
                      COALESCE((SELECT json_group_array(role) FROM (
                        SELECT role FROM rag_document_role rr
                         WHERE rr.document_id=d.document_id
                           AND rr.document_version=d.document_version ORDER BY role
                      )), '[]') AS roles_json
                 FROM rag_child c
                 JOIN rag_parent p ON p.parent_id=c.parent_id
                 JOIN rag_document d ON d.document_id=c.document_id
                  AND d.document_version=c.document_version
                WHERE d.document_status IN ('approved','published')
                ORDER BY c.document_id,c.child_id"""
        ).fetchall()
    finally:
        connection.close()
    return [
        SourceChunk(
            child_id=row["child_id"], parent_id=row["parent_id"],
            document_id=row["document_id"], title=row["source_title"],
            child_text=row["child_text"], parent_text=row["parent_text"],
            content_hash=row["child_content_hash"],
            business_unit_id=row["business_unit_id"],
            roles=tuple(json.loads(row["roles_json"])),
        )
        for row in rows
    ], path


def distribute(size: int, sources: list[SourceChunk]) -> dict[str, int]:
    base, remainder = divmod(size, len(sources))
    return {
        source.child_id: base + int(index < remainder)
        for index, source in enumerate(sources)
    }


def _generate(
    client, *, model: str, source: SourceChunk, count: int, max_tokens: int
) -> str:
    context = source.parent_text[:6000]
    anchor = source.child_text[:2000]
    prompt = f"""基于给定知识块生成 {count} 条互不重复的中文 RAG 测试样本。
返回严格 JSON：{{"samples":[{{"question":"...","reference_answer":"...","difficulty":"easy|medium|hard","type":"fact|condition|comparison|scenario|boundary"}}]}}。

要求：
1. 问题必须仅凭上下文可回答，参考答案不得使用外部知识或编造数字。
2. 问题不得出现文档名、chunk、context、根据上文等泄漏词，也不要复制完整原句。
3. 覆盖事实、条件/例外、比较、业务场景和合规边界；至少一半为 medium 或 hard。
4. 不生成需要实时价格、库存、汇率或具体报价的问题。
5. 参考答案简洁但要覆盖问题所需的全部事实。
6. 只输出 JSON，不要 Markdown。

文档标题：{source.title}
重点子块：
{anchor}

父块上下文：
{context}"""
    response = client.chat.completions.create(
        model=model,
        temperature=0.7,
        max_tokens=max_tokens,
        messages=[
            {"role": "system", "content": "你是严格的 RAG 测试集工程师，只生成上下文可验证的问题。"},
            {"role": "user", "content": prompt},
        ],
    )
    return response.choices[0].message.content or ""


def _parse_candidates(raw: str) -> list[dict[str, Any]]:
    text = raw.strip()
    fence = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, re.DOTALL | re.IGNORECASE)
    if fence:
        text = fence.group(1)
    payload = json.loads(text)
    values = payload.get("samples") if isinstance(payload, dict) else None
    if not isinstance(values, list):
        raise ValueError("dataset generator response must contain a samples list")
    return [item for item in values if isinstance(item, dict)]


def _candidate_row(candidate: dict[str, Any], source: SourceChunk) -> dict[str, Any] | None:
    question = candidate.get("question")
    reference = candidate.get("reference_answer")
    difficulty = candidate.get("difficulty", "medium")
    sample_type = candidate.get("type", "fact")
    if not isinstance(question, str) or len(question.strip()) < 6:
        return None
    if not isinstance(reference, str) or len(reference.strip()) < 8:
        return None
    if difficulty not in {"easy", "medium", "hard"}:
        difficulty = "medium"
    if sample_type not in {"fact", "condition", "comparison", "scenario", "boundary"}:
        sample_type = "fact"
    forbidden = ("chunk", "context", "根据上文", "根据文档")
    if any(term in question.casefold() for term in forbidden):
        return None
    return {
        "id": "pending",
        "question": question.strip(),
        "reference_answer": reference.strip(),
        "relevant_document_ids": [source.document_id],
        "relevant_parent_ids": [source.parent_id],
        "relevant_child_ids": [source.child_id],
        "actor": {
            "actor_id": "ragas-evaluation",
            "roles": list(source.roles),
            "business_unit_id": source.business_unit_id,
        },
        "source_document_id": source.document_id,
        "source_parent_id": source.parent_id,
        "source_child_id": source.child_id,
        "source_content_hash": source.content_hash,
        "difficulty": difficulty,
        "question_type": sample_type,
        "review_status": "synthetic_pending_human_review",
    }


def load_partial(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def _validate_partial(rows: list[dict[str, Any]], sources: list[SourceChunk]) -> None:
    hashes = {source.child_id: source.content_hash for source in sources}
    for row in rows:
        child_id = str(row.get("source_child_id", ""))
        if child_id not in hashes or row.get("source_content_hash") != hashes[child_id]:
            raise ValueError("partial dataset no longer matches the active source index; remove it and restart")


def _normalize_question(value: str) -> str:
    return re.sub(r"\W+", "", value.casefold())


def _write_jsonl_atomic(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
        encoding="utf-8",
    )
    temporary.replace(path)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())
