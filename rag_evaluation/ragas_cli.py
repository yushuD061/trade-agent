from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from trade_rag.pipeline import RagPipeline

from .adapter import collect_sample, to_ragas_sample
from .metrics import summarize
from .models import EvaluationSample, load_dataset
from .ragas_runtime import evaluate_with_ragas
from .settings import load_ragas_settings


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run resumable Hit@3/Hit@5/MRR@5 and RAGAS generation evaluation"
    )
    parser.add_argument(
        "--dataset", type=Path, required=True,
        help="1000-row UTF-8 JSONL dataset",
    )
    parser.add_argument("--expected-size", type=int, default=1000)
    parser.add_argument("--allow-size-mismatch", action="store_true")
    parser.add_argument("--limit", type=int, default=None, help="Smoke-test only the first N rows")
    parser.add_argument("--top-k", type=int, default=5, help="Fixed retrieval depth; must be at least 5")
    parser.add_argument("--batch-size", type=int, default=None)
    parser.add_argument(
        "--ragas-limit", type=int, default=None,
        help="Evaluate at most N pending/incomplete RAGAS rows in this invocation",
    )
    parser.add_argument(
        "--ragas-new-only", action="store_true",
        help="Evaluate only rows without any RAGAS checkpoint; defer incomplete-row retries",
    )
    parser.add_argument("--no-rerank", action="store_true")
    parser.add_argument("--retrieval-only", action="store_true")
    parser.add_argument(
        "--run-dir", type=Path, default=None,
        help="Reuse the same directory to resume checkpoints",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.top_k < 5:
        raise SystemExit("--top-k must be at least 5")
    if args.expected_size <= 0:
        raise SystemExit("--expected-size must be greater than 0")
    if args.limit is not None and args.limit <= 0:
        raise SystemExit("--limit must be greater than 0")
    if args.ragas_limit is not None and args.ragas_limit <= 0:
        raise SystemExit("--ragas-limit must be greater than 0")
    dataset_path = args.dataset.resolve()
    try:
        all_samples = load_dataset(dataset_path)
    except (OSError, ValueError) as exc:
        raise SystemExit(f"dataset error: {exc}") from exc
    if len(all_samples) != args.expected_size and not args.allow_size_mismatch:
        raise SystemExit(
            f"dataset must contain exactly {args.expected_size} rows; found {len(all_samples)}"
        )
    samples = all_samples[: args.limit] if args.limit is not None else all_samples
    run_dir = _run_directory(args.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = run_dir / "manifest.json"
    manifest = {
        "schema_version": 1,
        "dataset": str(dataset_path),
        "dataset_sha256": _sha256_file(dataset_path),
        "dataset_rows": len(all_samples),
        "selected_rows": len(samples),
        "top_k": args.top_k,
        "rerank": not args.no_rerank,
    }
    _validate_or_write_manifest(manifest_path, manifest)

    retrieval_path = run_dir / "retrieval_samples.jsonl"
    retrieval_rows = _load_jsonl(retrieval_path)
    _validate_checkpoint_ids(retrieval_rows, samples, "retrieval")
    completed = {str(row["id"]) for row in retrieval_rows}
    pipeline = RagPipeline()
    for index, sample in enumerate(samples, start=1):
        if sample.sample_id in completed:
            continue
        try:
            row = collect_sample(
                pipeline, sample, top_k=args.top_k, rerank=not args.no_rerank,
            )
        except Exception as exc:
            row = _pipeline_error(sample, exc)
        _append_jsonl(retrieval_path, row)
        retrieval_rows.append(row)
        print(f"[retrieve {index}/{len(samples)}] {sample.sample_id}", flush=True)
    retrieval_by_id = {str(row["id"]): row for row in retrieval_rows}
    retrieval_rows = [retrieval_by_id[sample.sample_id] for sample in samples]

    ragas_path = run_dir / "ragas_scores.jsonl"
    ragas_rows = _load_jsonl(ragas_path)
    _validate_checkpoint_ids(ragas_rows, samples, "RAGAS")
    settings = None
    if not args.retrieval_only:
        settings = load_ragas_settings()
        settings.validate_remote(require_embedding=True)
        batch_size = args.batch_size or settings.batch_size
        if batch_size <= 0:
            raise SystemExit("--batch-size must be greater than 0")
        scores_by_id = {str(row["id"]): row for row in ragas_rows}
        pending = [
            row for row in retrieval_rows
            if not row.get("error")
            and (
                str(row["id"]) not in scores_by_id
                if args.ragas_new_only
                else _needs_ragas_retry(scores_by_id.get(str(row["id"])))
            )
        ]
        if args.ragas_limit is not None:
            pending = pending[: args.ragas_limit]
        runtime_record = {
            "started_at": datetime.now(timezone.utc).isoformat(),
            "timeout_seconds": settings.timeout_seconds,
            "max_workers": settings.max_workers,
            "batch_size": batch_size,
            "judge_max_tokens": settings.judge_max_tokens,
            "pending_rows": len(pending),
            "new_rows_only": args.ragas_new_only,
        }
        _append_jsonl(run_dir / "runtime_history.jsonl", runtime_record)
        groups: dict[tuple[str, ...], list[dict[str, Any]]] = {}
        for row in pending:
            groups.setdefault(_missing_metrics(scores_by_id.get(str(row["id"]))), []).append(row)
        processed = 0
        batch_number = 0
        for metric_names, group in groups.items():
            for offset in range(0, len(group), batch_size):
                batch = group[offset : offset + batch_size]
                batch_number += 1
                scores = evaluate_with_ragas(
                    [to_ragas_sample(row) for row in batch],
                    settings,
                    experiment_name=f"nanoclaw-ragas-{run_dir.name}-batch-{batch_number}",
                    metric_names=metric_names,
                )
                if len(scores) != len(batch):
                    raise RuntimeError("RAGAS returned a different number of rows than requested")
                for retrieval, score in zip(batch, scores):
                    sample_id = str(retrieval["id"])
                    previous = scores_by_id.get(sample_id, {"id": sample_id})
                    score_row = {"id": sample_id}
                    for name in ("faithfulness", "answer_relevancy", "context_recall"):
                        score_row[name] = (
                            score.get(name) if score.get(name) is not None else previous.get(name)
                        )
                    scores_by_id[sample_id] = score_row
                ragas_rows = [
                    scores_by_id[sample.sample_id]
                    for sample in samples if sample.sample_id in scores_by_id
                ]
                _write_jsonl_atomic(ragas_path, ragas_rows)
                processed += len(batch)
                print(f"[ragas {processed}/{len(pending)}] checkpointed {metric_names}", flush=True)

    scores_by_id = {str(row["id"]): row for row in ragas_rows}
    selected_scores = [scores_by_id[sample.sample_id] for sample in samples if sample.sample_id in scores_by_id]
    summary = summarize(
        retrieval_rows,
        selected_scores,
        judge_model=settings.judge.model if settings is not None else None,
    )
    summary_payload = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "run_dir": str(run_dir),
        "versions": {
            "ragas": _version("ragas"),
            "langchain_openai": _version("langchain-openai"),
            "openai": _version("openai"),
        },
        "embedding_model": settings.embedding.model if settings is not None else None,
        "ragas_runtime": ({
            "timeout_seconds": settings.timeout_seconds,
            "max_workers": settings.max_workers,
            "batch_size": args.batch_size or settings.batch_size,
            "judge_max_tokens": settings.judge_max_tokens,
        } if settings is not None else None),
        "runtime_history": "runtime_history.jsonl" if settings is not None else None,
        **manifest,
        **summary,
    }
    (run_dir / "summary.json").write_text(
        json.dumps(summary_payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    details = []
    for row in retrieval_rows:
        details.append({**row, "ragas": scores_by_id.get(str(row["id"]))})
    _write_jsonl_atomic(run_dir / "details.jsonl", details)
    print(json.dumps(summary_payload, ensure_ascii=False, indent=2))
    return 0 if not summary["pipeline_errors"] else 1


def _pipeline_error(sample: EvaluationSample, exc: Exception) -> dict[str, Any]:
    return {
        "id": sample.sample_id,
        "user_input": sample.question,
        "response": "",
        "reference": sample.reference_answer,
        "retrieved_contexts": [],
        "retrieved": [],
        "reference_document_ids": sorted(sample.relevant_document_ids),
        "reference_parent_ids": sorted(sample.relevant_parent_ids),
        "reference_child_ids": sorted(sample.relevant_child_ids),
        "first_relevant_rank": None,
        "hit_at_3": 0,
        "hit_at_5": 0,
        "reciprocal_rank_at_5": 0.0,
        "answer_status": "ERROR",
        "error": f"{type(exc).__name__}:{exc}",
    }


def _run_directory(value: Path | None) -> Path:
    if value is not None:
        return value.resolve()
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return (Path("rag_evaluation/results") / f"ragas_{timestamp}").resolve()


def _validate_or_write_manifest(path: Path, expected: dict[str, Any]) -> None:
    if path.is_file():
        current = json.loads(path.read_text(encoding="utf-8"))
        if current != expected:
            raise ValueError("run manifest does not match this dataset/configuration")
        return
    path.write_text(json.dumps(expected, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _validate_checkpoint_ids(
    rows: list[dict[str, Any]], samples: list[EvaluationSample], label: str
) -> None:
    expected = {sample.sample_id for sample in samples}
    ids = [str(row.get("id", "")) for row in rows]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{label} checkpoint contains duplicate IDs")
    unknown = set(ids).difference(expected)
    if unknown:
        raise ValueError(f"{label} checkpoint contains IDs outside the selected dataset")


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines()
        if line.strip()
    ]


def _append_jsonl(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(row, ensure_ascii=False) + "\n")
        stream.flush()


def _write_jsonl_atomic(path: Path, rows: list[dict[str, Any]]) -> None:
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


def _version(package: str) -> str | None:
    try:
        return importlib.metadata.version(package)
    except importlib.metadata.PackageNotFoundError:
        return None


def _needs_ragas_retry(row: dict[str, Any] | None) -> bool:
    return bool(_missing_metrics(row))


def _missing_metrics(row: dict[str, Any] | None) -> tuple[str, ...]:
    if row is None:
        return ("faithfulness", "answer_relevancy", "context_recall")
    return tuple(name for name in (
        "faithfulness", "answer_relevancy", "context_recall",
    ) if row.get(name) is None)


if __name__ == "__main__":
    raise SystemExit(main())
