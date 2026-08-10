"""Recoverable archives and coordinated, explicitly confirmed permanent deletion."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
from typing import Any, Mapping
import uuid

from agent.business.task_runtime_repository import (
    TaskOwner, TaskRuntimeError, canonical_json, now_utc,
)
from session.conversation import ConversationError


class ArchiveService:
    def __init__(self, conversation_service, task_service, owner: TaskOwner):
        self.conversations = conversation_service
        self.task_service = task_service
        self.repository = task_service.repository
        self.owner = owner

    @staticmethod
    def _conversation_etag(item) -> str:
        return f'"conversation-{item.conversation_id}-{item.version}"'

    @staticmethod
    def _require_conversation_etag(item, expected: str | None) -> None:
        if not expected:
            raise ConversationError("archive_precondition_required", 428)
        if expected != ArchiveService._conversation_etag(item):
            raise ConversationError("archive_version_conflict", 412)

    def list_archive(self, *, kind: str | None = None, search: str = "", offset: int = 0,
                     limit: int = 50) -> dict[str, Any]:
        if kind not in {None, "conversation", "task"}:
            raise TaskRuntimeError("archive_kind_invalid", 422)
        result: dict[str, Any] = {"offset": offset, "limit": limit}
        if kind in {None, "conversation"}:
            items, total = self.conversations.list_archived(search=search, offset=offset, limit=limit)
            conversations = []
            for item in items:
                tasks = self.repository.tasks_for_conversation(item.conversation_id, self.owner)
                conversations.append({
                    "kind": "conversation", "id": item.conversation_id, "title": item.title,
                    "status": "archived", "archived_at": item.deleted_at,
                    "related_task_count": len(tasks), "can_purge": not tasks,
                    "etag": self._conversation_etag(item),
                })
            result["conversations"] = {"items": conversations, "total": total}
        if kind in {None, "task"}:
            items, total = self.repository.list_archived_tasks(
                self.owner, search=search, offset=offset, limit=limit)
            tasks = []
            for item in items:
                impact = self.repository.task_archive_impact(item["task_id"], self.owner)
                tasks.append({
                    "kind": "task", "id": item["task_id"], "title": item["title"],
                    "status": item["status"], "archived_at": item["archived_at"],
                    "related_task_count": len(impact["monitor_references"]),
                    "can_purge": impact["can_purge"], "etag": impact["etag"],
                })
            result["tasks"] = {"items": tasks, "total": total}
        return result

    def archive_conversation(self, conversation_id: str, expected_etag: str | None,
                             actor_id: str) -> dict[str, Any]:
        del actor_id
        item = self.conversations.get(conversation_id, include_deleted=True)
        self._require_conversation_etag(item, expected_etag)
        active = [task for task in self.repository.tasks_for_conversation(conversation_id, self.owner)
                  if task["status"] not in {"completed", "failed", "cancelled"}]
        if active:
            exc = ConversationError("conversation_active_tasks_exist", 409)
            exc.tasks = active
            raise exc
        item = self.conversations.delete(conversation_id)
        return {"conversation_id": item.conversation_id, "title": item.title,
                "archived_at": item.deleted_at, "etag": self._conversation_etag(item)}

    def restore_conversation(self, conversation_id: str, expected_etag: str | None,
                             actor_id: str) -> dict[str, Any]:
        del actor_id
        item = self.conversations.get(conversation_id, include_deleted=True)
        self._require_conversation_etag(item, expected_etag)
        item = self.conversations.restore(conversation_id)
        return {"conversation_id": item.conversation_id, "title": item.title,
                "archived_at": None, "etag": self._conversation_etag(item)}

    def archive_task(self, task_id: str, expected_etag: str | None,
                     actor_id: str) -> dict[str, Any]:
        task = self.repository.archive_task(task_id, self.owner, expected_etag, actor_id)
        return self.task_service.workspace_projection(task)

    def restore_task(self, task_id: str, expected_etag: str | None,
                     actor_id: str) -> dict[str, Any]:
        task = self.repository.restore_archived_task(task_id, self.owner, expected_etag, actor_id)
        return self.task_service.workspace_projection(task)

    def conversation_impact(self, conversation_id: str) -> dict[str, Any]:
        item = self.conversations.get(conversation_id, include_deleted=True)
        tasks = self.repository.tasks_for_conversation(conversation_id, self.owner)
        path = self.conversations.message_path(conversation_id)
        archive = self.conversations.sessions_dir / "archive" / f"{path.stem}.jsonl"
        messages = 0
        for candidate in (path, archive):
            if candidate.is_file():
                with candidate.open("r", encoding="utf-8", errors="replace") as handle:
                    messages += sum(1 for line in handle if line.strip())
        return {"kind": "conversation", "id": conversation_id, "title": item.title,
                "message_count": messages, "related_task_count": len(tasks),
                "file_count": sum(1 for p in (path, archive) if p.is_file()),
                "can_purge": item.deleted_at is not None and not tasks,
                "etag": self._conversation_etag(item)}

    def task_impact(self, task_id: str) -> dict[str, Any]:
        impact = self.repository.task_archive_impact(task_id, self.owner)
        target = (self.task_service.artifact_root / task_id).resolve()
        self._assert_under(target, self.task_service.artifact_root.resolve())
        files = sum(1 for item in target.rglob("*") if item.is_file()) if target.is_dir() else 0
        return {**impact, "kind": "task", "id": task_id, "file_count": files}

    @staticmethod
    def _assert_under(path: Path, root: Path) -> None:
        if path == root or root not in path.parents:
            raise TaskRuntimeError("archive_path_outside_root", 500)

    def _job(self, object_type: str, object_id: str, actor_id: str, staging: Path | None) -> str:
        job_id, now = str(uuid.uuid4()), now_utc()
        with self.repository.tx(immediate=True) as db:
            db.execute("INSERT INTO archive_purge_job(job_id,object_type,object_id,object_id_hash,actor_id,"
                       "staging_path,status,deleted_counts_json,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
                       (job_id, object_type, object_id, hashlib.sha256(object_id.encode()).hexdigest(),
                        actor_id, str(staging) if staging else None, "running", "{}", now, now))
        return job_id

    def _finish_job(self, job_id: str, object_type: str, object_id: str, actor_id: str,
                    counts: Mapping[str, int], status: str = "completed", error: str | None = None) -> None:
        now = now_utc()
        with self.repository.tx(immediate=True) as db:
            db.execute("UPDATE archive_purge_job SET object_id=NULL,status=?,deleted_counts_json=?,"
                       "error_code=?,updated_at=?,completed_at=? WHERE job_id=?",
                       (status, canonical_json(dict(counts)), error, now,
                        now if status == "completed" else None, job_id))
            if status == "completed":
                db.execute("INSERT INTO archive_purge_audit(audit_id,object_type,object_id_hash,actor_id,"
                           "deleted_counts_json,purged_at) VALUES(?,?,?,?,?,?)",
                           (str(uuid.uuid4()), object_type, hashlib.sha256(object_id.encode()).hexdigest(),
                            actor_id, canonical_json(dict(counts)), now))

    @staticmethod
    def _confirm(confirmed: bool) -> None:
        if confirmed is not True:
            raise TaskRuntimeError("archive_confirmation_required", 422)

    def purge_task(self, task_id: str, *, confirmed: bool,
                   expected_etag: str | None, actor_id: str) -> dict[str, Any]:
        impact = self.task_impact(task_id)
        self._confirm(confirmed)
        if impact["monitor_references"]:
            exc = TaskRuntimeError("task_monitor_references_exist", 409)
            exc.references = impact["monitor_references"]
            raise exc
        root = self.task_service.artifact_root.resolve()
        source = (root / task_id).resolve()
        self._assert_under(source, root)
        staging_root = (root / ".purge").resolve()
        staging_root.mkdir(parents=True, exist_ok=True)
        staging = staging_root / str(uuid.uuid4()) / task_id
        job_id = self._job("task", task_id, actor_id, staging)
        moved = False
        try:
            if source.exists():
                staging.parent.mkdir(parents=True, exist_ok=True)
                os.replace(source, staging)
                moved = True
            counts = self.repository.purge_task_records(task_id, self.owner, expected_etag, actor_id)
        except Exception:
            if moved and staging.exists() and not source.exists():
                source.parent.mkdir(parents=True, exist_ok=True)
                os.replace(staging, source)
            self._finish_job(job_id, "task", task_id, actor_id, {}, "failed", "database_delete_failed")
            raise
        try:
            if staging.parent.exists():
                shutil.rmtree(staging.parent)
        except OSError:
            self._finish_job(job_id, "task", task_id, actor_id, counts, "cleanup_failed", "staging_cleanup_failed")
            raise TaskRuntimeError("archive_purge_cleanup_failed", 500) from None
        counts["files"] = int(impact["file_count"])
        self._finish_job(job_id, "task", task_id, actor_id, counts)
        return {"purged": True, "kind": "task", "id_hash": hashlib.sha256(task_id.encode()).hexdigest(),
                "deleted_counts": counts}

    def purge_conversation(self, conversation_id: str, *, confirmed: bool,
                           expected_etag: str | None, actor_id: str) -> dict[str, Any]:
        impact = self.conversation_impact(conversation_id)
        self._confirm(confirmed)
        if impact["related_task_count"]:
            raise ConversationError("conversation_tasks_exist", 409)
        item = self.conversations.get(conversation_id, include_deleted=True)
        if item.deleted_at is None:
            raise ConversationError("conversation_not_archived", 409)
        self._require_conversation_etag(item, expected_etag)
        root = self.conversations.sessions_dir.resolve()
        active = self.conversations.message_path(conversation_id)
        cold = (root / "archive" / f"{active.stem}.jsonl").resolve()
        for path in (active, cold):
            self._assert_under(path, root)
        staging_root = (root / ".purge").resolve()
        staging = staging_root / str(uuid.uuid4())
        job_id = self._job("conversation", conversation_id, actor_id, staging)
        moved: list[tuple[Path, Path]] = []
        metadata_removed = False
        try:
            staging.mkdir(parents=True, exist_ok=True)
            for source in (active, cold):
                if source.is_file():
                    target = staging / source.name
                    os.replace(source, target)
                    moved.append((source, target))
            self.conversations.purge_metadata(conversation_id, expected_etag)
            metadata_removed = True
            self._remove_compaction_audit(conversation_id)
        except Exception:
            if metadata_removed:
                try:
                    self.conversations.restore_metadata(item)
                except Exception:
                    pass
            for source, target in reversed(moved):
                if target.exists() and not source.exists():
                    source.parent.mkdir(parents=True, exist_ok=True)
                    os.replace(target, source)
            self._finish_job(job_id, "conversation", conversation_id, actor_id, {}, "failed", "purge_failed")
            raise
        counts = {"messages": int(impact["message_count"]), "files": len(moved), "metadata": 1}
        try:
            shutil.rmtree(staging)
        except OSError:
            self._finish_job(job_id, "conversation", conversation_id, actor_id, counts,
                             "cleanup_failed", "staging_cleanup_failed")
            raise TaskRuntimeError("archive_purge_cleanup_failed", 500) from None
        self._finish_job(job_id, "conversation", conversation_id, actor_id, counts)
        return {"purged": True, "kind": "conversation",
                "id_hash": hashlib.sha256(conversation_id.encode()).hexdigest(),
                "deleted_counts": counts}

    def _remove_compaction_audit(self, conversation_id: str) -> None:
        audit = self.conversations.sessions_dir / "compaction_audit" / "events.jsonl"
        if not audit.is_file():
            return
        session_key = f"web:local:{conversation_id}"
        digest = hashlib.sha256(session_key.encode()).hexdigest()
        retained = []
        for line in audit.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                retained.append(line)
                continue
            if row.get("session_key_hash") != digest:
                retained.append(line)
        temporary = audit.with_suffix(f".tmp-{uuid.uuid4().hex}")
        temporary.write_text("".join(f"{line}\n" for line in retained), encoding="utf-8")
        os.replace(temporary, audit)
