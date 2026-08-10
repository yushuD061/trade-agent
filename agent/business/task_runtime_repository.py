"""Durable authority for human-intervenable NanoClaw task runs.

The repository owns state transitions, monotonic events, leases and immutable
checkpoints.  Agent prompts and browser state are deliberately not authoritative.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
import threading
from typing import Any, Callable, Iterator, Mapping, Protocol, runtime_checkable
import uuid

from agent.business.config import load_business_config


TASK_STATUSES = frozenset({
    "queued", "running", "pause_requested", "paused", "waiting_input",
    "waiting_review", "replanning", "retry_wait", "failed", "completed", "cancelled",
})
TERMINAL_TASK_STATUSES = frozenset({"completed", "cancelled"})
ARCHIVABLE_TASK_STATUSES = frozenset({"completed", "failed", "cancelled"})
STEP_STATUSES = frozenset({
    "pending", "running", "waiting_input", "waiting_review", "retry_wait",
    "failed", "completed", "cancelled", "superseded",
})

TASK_TRANSITIONS: dict[str, frozenset[str]] = {
    "queued": frozenset({"running", "paused", "replanning", "cancelled"}),
    "running": frozenset({
        "queued", "pause_requested", "paused", "waiting_input", "waiting_review",
        "retry_wait", "failed", "completed", "cancelled", "replanning",
    }),
    "pause_requested": frozenset({"queued", "paused", "cancelled", "replanning"}),
    "paused": frozenset({"queued", "cancelled", "replanning"}),
    "waiting_input": frozenset({"replanning", "cancelled"}),
    "waiting_review": frozenset({"queued", "failed", "replanning", "cancelled"}),
    "replanning": frozenset({"queued", "waiting_input", "waiting_review", "cancelled"}),
    "retry_wait": frozenset({"running", "queued", "paused", "failed", "cancelled", "replanning"}),
    "failed": frozenset({"queued", "cancelled", "replanning"}),
    "completed": frozenset(),
    "cancelled": frozenset(),
}


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def new_id() -> str:
    return str(uuid.uuid4())


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def content_hash(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


class TaskRuntimeError(RuntimeError):
    def __init__(self, code: str, status_code: int = 400):
        super().__init__(code)
        self.code, self.status_code = code, status_code


@dataclass(frozen=True)
class TaskOwner:
    tenant_id: str
    actor_type: str
    actor_id: str
    customer_account_id: str | None = None

    @property
    def is_customer(self) -> bool:
        return self.actor_type == "customer"


@dataclass(frozen=True)
class TaskEvent:
    event_id: str
    task_id: str
    sequence: int
    type: str
    status: str
    step_key: str | None
    safe_data: dict[str, Any]
    internal_data: dict[str, Any]
    occurred_at: str


@dataclass(frozen=True)
class ClaimedStep:
    task_id: str
    step_id: str
    plan_version: int
    step_key: str
    executor: str
    risk_level: str
    audience: str
    context: dict[str, Any]
    attempt_id: str
    attempt_no: int


@runtime_checkable
class TaskRuntimeRepository(Protocol):
    def create_task(self, owner: TaskOwner, conversation_id: str | None, title: str,
                    context: Mapping[str, Any], plan: list[dict[str, Any]], *,
                    template_id: str = "rfq_quote_followup",
                    template_version: int = 1) -> dict[str, Any]: ...
    def get_task(self, task_id: str, owner: TaskOwner | None = None) -> dict[str, Any]: ...
    def list_tasks(self, owner: TaskOwner, conversation_id: str | None = None,
                   limit: int = 100) -> list[dict[str, Any]]: ...
    def events(self, task_id: str, after_sequence: int = 0,
               owner: TaskOwner | None = None) -> list[TaskEvent]: ...
    def claim_step(self, worker_id: str, *, lease_seconds: int = 60,
                   task_id: str | None = None) -> ClaimedStep | None: ...
    def check_source_access(self, source: Mapping[str, Any]) -> bool: ...
    def check_monitor_target(self, target: Mapping[str, Any]) -> bool: ...
    def run_due_monitors(self, *, limit: int = 100) -> list[dict[str, Any]]: ...
    def close(self) -> None: ...


class SQLiteTaskRuntimeRepository:
    """Restart-safe local authority.  SQLite WAL remains the default backend."""

    def __init__(self, database_path: str | Path | None = None):
        configured = database_path or load_business_config().database_path
        self.database_path = str(Path(configured).resolve())
        Path(self.database_path).parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.database_path, check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA journal_mode=WAL")
        self.connection.execute("PRAGMA foreign_keys=ON")
        self.connection.execute("PRAGMA busy_timeout=5000")
        self._lock = threading.RLock()
        self._idempotency_lock = threading.RLock()
        self.migrate()

    def close(self) -> None:
        self.connection.close()

    @contextmanager
    def tx(self, *, immediate: bool = False) -> Iterator[sqlite3.Connection]:
        with self._lock:
            self.connection.execute("BEGIN IMMEDIATE" if immediate else "BEGIN")
            try:
                yield self.connection
                self.connection.commit()
            except Exception:
                self.connection.rollback()
                raise

    def migrate(self) -> None:
        with self._lock:
            root = Path(__file__).with_name("migrations")
            for name in ("007_task_runtime.sqlite.sql", "008_trade_business_workflow.sqlite.sql",
                         "010_archive.sqlite.sql"):
                self.connection.executescript((root / name).read_text(encoding="utf-8"))
            self.connection.commit()

    @staticmethod
    def _owner_clause(owner: TaskOwner) -> tuple[str, list[Any]]:
        if owner.is_customer:
            return ("tenant_id=? AND owner_type='customer' AND customer_account_id=?",
                    [owner.tenant_id, owner.customer_account_id or owner.actor_id])
        return "tenant_id=?", [owner.tenant_id]

    def _require_task(self, db: sqlite3.Connection, task_id: str,
                      owner: TaskOwner | None = None) -> sqlite3.Row:
        try:
            task_id = str(uuid.UUID(task_id))
        except (ValueError, TypeError):
            raise TaskRuntimeError("task_not_found", 404) from None
        query, params = "SELECT * FROM task_instance WHERE task_id=?", [task_id]
        if owner is not None:
            clause, owner_params = self._owner_clause(owner)
            query += f" AND {clause}"
            params.extend(owner_params)
        row = db.execute(query, params).fetchone()
        if row is None:
            raise TaskRuntimeError("task_not_found", 404)
        return row

    @staticmethod
    def _decode(row: sqlite3.Row) -> dict[str, Any]:
        result = dict(row)
        for key in tuple(result):
            if key.endswith("_json"):
                result[key[:-5]] = json.loads(result.pop(key) or "{}")
        for key in ("pause_requested", "cancel_requested", "valid", "approved"):
            if key in result:
                result[key] = bool(result[key])
        return result

    def _append_event(self, db: sqlite3.Connection, task_id: str, event_type: str,
                      status: str, step_key: str | None = None,
                      safe: Mapping[str, Any] | None = None,
                      internal: Mapping[str, Any] | None = None) -> TaskEvent:
        row = self._require_task(db, task_id)
        sequence = int(row["last_sequence"]) + 1
        event = TaskEvent(new_id(), task_id, sequence, event_type, status, step_key,
                          dict(safe or {}), dict(internal or {}), now_utc())
        db.execute("""INSERT INTO task_event(event_id,task_id,sequence,type,status,step_key,
          safe_json,internal_json,occurred_at) VALUES(?,?,?,?,?,?,?,?,?)""",
          (event.event_id, event.task_id, event.sequence, event.type, event.status,
           event.step_key, canonical_json(event.safe_data), canonical_json(event.internal_data),
           event.occurred_at))
        db.execute("UPDATE task_instance SET last_sequence=?,updated_at=? WHERE task_id=?",
                   (sequence, event.occurred_at, task_id))
        return event

    @staticmethod
    def _assert_transition(current: str, next_status: str) -> None:
        if current == next_status:
            return
        if current not in TASK_STATUSES or next_status not in TASK_STATUSES:
            raise TaskRuntimeError("task_status_invalid", 500)
        if next_status not in TASK_TRANSITIONS[current]:
            raise TaskRuntimeError("task_transition_invalid", 409)

    @staticmethod
    def _input_snapshot(db: sqlite3.Connection, claim: ClaimedStep) -> dict[str, Any]:
        step = db.execute("SELECT dependencies_json FROM task_step WHERE step_id=?",
                          (claim.step_id,)).fetchone()
        dependencies = json.loads(step["dependencies_json"] or "[]") if step else []
        outputs: dict[str, Any] = {}
        for dependency in dependencies:
            row = db.execute("""SELECT output_json FROM task_step WHERE task_id=? AND
              plan_version=? AND step_key=? AND status='completed'""",
              (claim.task_id, claim.plan_version, dependency)).fetchone()
            if row is not None:
                outputs[dependency] = json.loads(row["output_json"] or "{}")
        return {"context": claim.context, "dependencies": outputs}

    def create_task(self, owner: TaskOwner, conversation_id: str | None, title: str,
                    context: Mapping[str, Any], plan: list[dict[str, Any]], *,
                    template_id: str = "rfq_quote_followup",
                    template_version: int = 1) -> dict[str, Any]:
        if conversation_id:
            try:
                conversation_id = str(uuid.UUID(conversation_id))
            except (ValueError, TypeError):
                raise TaskRuntimeError("task_conversation_invalid", 422) from None
        else:
            conversation_id = str(uuid.uuid4())
        title = " ".join(str(title).split())[:255]
        if not title:
            raise TaskRuntimeError("task_title_invalid", 422)
        task_id, now = new_id(), now_utc()
        plan_hash = content_hash(plan)
        with self.tx(immediate=True) as db:
            db.execute("""INSERT INTO task_instance(task_id,tenant_id,owner_type,owner_id,
              customer_account_id,conversation_id,title,template_id,template_version,status,
              context_json,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,'queued',?,?,?)""",
              (task_id, owner.tenant_id, owner.actor_type, owner.actor_id,
               owner.customer_account_id, conversation_id, title, template_id, template_version,
               canonical_json(dict(context)), now, now))
            db.execute("""INSERT INTO task_plan_revision(task_id,plan_version,instruction_id,
              plan_json,plan_hash,diff_json,created_at) VALUES(?,1,NULL,?,?,?,?)""",
              (task_id, canonical_json(plan), plan_hash,
               canonical_json({"created": [item["step_key"] for item in plan]}), now))
            for ordinal, item in enumerate(plan, 1):
                db.execute("""INSERT INTO task_step(step_id,task_id,plan_version,step_key,ordinal,
                  label_key,executor,risk_level,audience,dependencies_json,status,created_at,updated_at)
                  VALUES(?,?,1,?,?,?,?,?,?,?,'pending',?,?)""",
                  (new_id(), task_id, item["step_key"], ordinal, item["label_key"], item["executor"],
                   item["risk_level"], item["audience"], canonical_json(item.get("dependencies", [])), now, now))
            self._append_event(db, task_id, "task.created", "queued", safe={
                "title": title, "template_id": template_id,
                "template_version": template_version, "plan_version": 1,
            })
        return self.get_task(task_id, owner)

    def add_input_snapshots(self, task_id: str, sources: list[Mapping[str, Any]]) -> list[dict[str, Any]]:
        now, rows = now_utc(), []
        with self.tx(immediate=True) as db:
            self._require_task(db, task_id)
            for source in sources:
                source_type = str(source.get("type") or "").strip()
                source_id = str(source.get("id") or "").strip()
                if not source_type or not source_id:
                    raise TaskRuntimeError("task_source_invalid", 422)
                metadata = dict(source.get("metadata") or {})
                raw_hash = str(source.get("raw_hash") or content_hash({
                    "type": source_type, "id": source_id, "metadata": metadata,
                    "content": source.get("content"),
                }))
                snapshot_id = new_id()
                db.execute("""INSERT OR IGNORE INTO task_input_snapshot(
                  snapshot_id,task_id,source_type,source_id,raw_hash,metadata_json,
                  authorization_scope,created_at) VALUES(?,?,?,?,?,?,?,?)""",
                  (snapshot_id, task_id, source_type, source_id, raw_hash,
                   canonical_json(metadata), str(source.get("authorization_scope") or "workspace"), now))
                row = db.execute("""SELECT * FROM task_input_snapshot WHERE task_id=? AND
                  source_type=? AND source_id=? AND raw_hash=?""",
                  (task_id, source_type, source_id, raw_hash)).fetchone()
                rows.append(self._decode(row))
        return rows

    def check_source_access(self, source: Mapping[str, Any]) -> bool:
        source_type = str(source.get("type") or "").strip()
        source_id = str(source.get("id") or "").strip()
        if not source_type or not source_id:
            return False
        if source_type in {"text", "pasted_text"}:
            return True
        if source_type == "upload" and source.get("content") not in {None, ""}:
            return True
        if source_type in {"file", "upload"}:
            return Path(str(source.get("path") or source_id)).expanduser().is_file()
        try:
            if source_type == "email":
                return self._monitor_snapshot("email", source_id)["status"] == "available"
            if source_type == "mailbox":
                return self.connection.execute("""SELECT account_id FROM ops_email_account
                  WHERE account_id=? AND deleted_at IS NULL""", (source_id,)).fetchone() is not None
            if source_type in {"business_record", "existing_business_record"}:
                entity = self.connection.execute("""SELECT entity_id FROM task_business_entity
                  WHERE entity_id=?""", (source_id,)).fetchone()
                task = self.connection.execute("SELECT task_id FROM task_instance WHERE task_id=?",
                                               (source_id,)).fetchone()
                return entity is not None or task is not None
        except Exception:
            return False
        return False

    def check_monitor_target(self, target: Mapping[str, Any]) -> bool:
        target_type = str(target.get("type") or "").strip()
        target_id = str(target.get("id") or "").strip()
        if target_type == "mailbox":
            return self.check_source_access({"type": "mailbox", "id": target_id})
        try:
            return self._monitor_snapshot(target_type, target_id)["status"] == "available"
        except TaskRuntimeError:
            return False

    def list_business_records(self, task_id: str, kind: str) -> list[dict[str, Any]]:
        table = {"entities": "task_business_entity", "facts": "task_field_fact",
                 "uncertainties": "task_uncertainty"}.get(kind)
        if table is None:
            raise TaskRuntimeError("task_record_kind_invalid", 404)
        self._require_task(self.connection, task_id)
        return [self._decode(row) for row in self.connection.execute(
            f"SELECT * FROM {table} WHERE task_id=? ORDER BY created_at", (task_id,)).fetchall()]

    def seed_business_records(self, task_id: str, context: Mapping[str, Any]) -> dict[str, int]:
        now, facts, uncertainties = now_utc(), 0, 0
        fields = ("customer_company", "buyer", "contact", "product_description", "sku",
                  "quantity", "destination", "incoterm", "payment_terms", "currency")
        required = {"product_description", "quantity", "destination"}
        with self.tx(immediate=True) as db:
            self._require_task(db, task_id)
            for field in fields:
                value = context.get(field)
                if value not in (None, ""):
                    normalized = canonical_json(value)
                    existing = db.execute("""SELECT fact_id FROM task_field_fact WHERE task_id=?
                      AND field_name=? AND normalized_value_json=? AND source_locator='task.context'
                      AND resolution_status IN ('auto_confirmed','confirmed') LIMIT 1""",
                      (task_id, field, normalized)).fetchone()
                    if existing is None:
                        db.execute("""INSERT INTO task_field_fact(fact_id,task_id,entity_id,field_name,
                          raw_value_json,normalized_value_json,source_snapshot_id,source_locator,
                          authority_level,confidence,resolution_status,created_at,updated_at)
                          VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                          (new_id(), task_id, None, field, normalized, normalized, None,
                           "task.context", "customer_or_operator_input", 1.0,
                           "auto_confirmed", now, now))
                        facts += 1
                    db.execute("""UPDATE task_uncertainty SET status='resolved',resolved_at=?
                      WHERE task_id=? AND field_name=? AND status='open'""", (now, task_id, field))
                elif field in required:
                    existing = db.execute("""SELECT uncertainty_id FROM task_uncertainty
                      WHERE task_id=? AND field_name=? AND uncertainty_type='missing'
                      AND status='open' LIMIT 1""", (task_id, field)).fetchone()
                    if existing is None:
                        db.execute("""INSERT INTO task_uncertainty(uncertainty_id,task_id,entity_id,
                          field_name,uncertainty_type,impact_level,status,candidates_json,evidence_json,
                          suggested_action,created_at) VALUES(?,?,?,?,?,'high','open','[]','[]',?,?)""",
                          (new_id(), task_id, None, field, "missing", "provide_missing_value", now))
                        uncertainties += 1
        return {"facts": facts, "uncertainties": uncertainties}

    def create_monitor_subscriptions(self, task_id: str,
                                     targets: list[Mapping[str, Any]]) -> list[dict[str, Any]]:
        now, result = now_utc(), []
        allowed_types = {"task", "email", "mailbox", "outbox", "quote", "price_inventory"}
        with self.tx(immediate=True) as db:
            self._require_task(db, task_id)
            for target in targets:
                target_type, target_id = str(target.get("type") or ""), str(target.get("id") or "")
                if not target_type or not target_id:
                    raise TaskRuntimeError("task_monitor_target_invalid", 422)
                if target_type not in allowed_types:
                    raise TaskRuntimeError("task_monitor_target_type_invalid", 422)
                interval = max(60, min(int(target.get("interval_seconds") or 300), 86400))
                subscription_id = new_id()
                db.execute("""INSERT OR IGNORE INTO task_monitor_subscription(subscription_id,task_id,
                  target_type,target_id,interval_seconds,cursor_json,status,next_run_at,created_at,updated_at)
                  VALUES(?,?,?,?,?,'{}','active',?,?,?)""",
                  (subscription_id, task_id, target_type, target_id, interval, now, now, now))
                row = db.execute("""SELECT * FROM task_monitor_subscription WHERE task_id=? AND
                  target_type=? AND target_id=?""", (task_id, target_type, target_id)).fetchone()
                result.append(self._decode(row))
        return result

    def list_monitor_subscriptions(self, task_id: str) -> list[dict[str, Any]]:
        self._require_task(self.connection, task_id)
        return [self._decode(row) for row in self.connection.execute(
            "SELECT * FROM task_monitor_subscription WHERE task_id=? ORDER BY created_at",
            (task_id,)).fetchall()]

    def _monitor_snapshot(self, target_type: str, target_id: str) -> dict[str, Any]:
        queries = {
            "task": ("""SELECT task_id,status,active_plan_version,last_sequence,version,error_code
                       FROM task_instance WHERE task_id=?""", (target_id,)),
            "email": ("""SELECT email_id,status,review_version,updated_at FROM ops_inbound_email
                        WHERE email_id=?""", (target_id,)),
            "mailbox": ("""SELECT account_id,COUNT(*) AS message_count,MAX(email_id) AS cursor
                          FROM ops_inbound_email WHERE account_id=? GROUP BY account_id""", (target_id,)),
            "outbox": ("""SELECT delivery_id,status,attempt_count,internet_message_id,
                         last_error_code,updated_at FROM ops_email_delivery WHERE delivery_id=?""",
                       (target_id,)),
            "quote": ("""SELECT quote_draft_id,version,status,content_hash,approved_at
                        FROM trade_quote_draft WHERE quote_draft_id=?""", (target_id,)),
            "price_inventory": ("""SELECT sku,version,unit_price,currency,approval_status,valid_until
                                  FROM trade_price_rule WHERE sku=? ORDER BY version DESC LIMIT 1""",
                                (target_id,)),
        }
        if target_type not in queries:
            raise TaskRuntimeError("task_monitor_target_type_invalid", 422)
        statement, params = queries[target_type]
        try:
            row = self.connection.execute(statement, params).fetchone()
        except Exception as exc:
            return {"target_type": target_type, "target_id": target_id,
                    "status": "unavailable", "error_code": type(exc).__name__}
        if row is None:
            return {"target_type": target_type, "target_id": target_id, "status": "not_found"}
        return {"target_type": target_type, "target_id": target_id,
                "status": "available", "record": self._decode(row)}

    def run_due_monitors(self, *, limit: int = 100) -> list[dict[str, Any]]:
        """Poll selected durable subscriptions and append only changed observations."""
        now = now_utc()
        due = self.connection.execute("""SELECT * FROM task_monitor_subscription
          WHERE status='active' AND next_run_at<=? ORDER BY next_run_at,subscription_id LIMIT ?""",
          (now, max(1, min(int(limit), 500)))).fetchall()
        results: list[dict[str, Any]] = []
        for raw in due:
            subscription = self._decode(raw)
            snapshot = self._monitor_snapshot(
                str(subscription["target_type"]), str(subscription["target_id"]))
            result_hash = content_hash(snapshot)
            changed = result_hash != subscription.get("last_result_hash")
            next_run = (datetime.now(timezone.utc) + timedelta(
                seconds=int(subscription["interval_seconds"]))).isoformat().replace("+00:00", "Z")
            with self.tx(immediate=True) as db:
                current = db.execute("""SELECT * FROM task_monitor_subscription
                  WHERE subscription_id=? AND status='active'""",
                  (subscription["subscription_id"],)).fetchone()
                if current is None:
                    continue
                current = self._decode(current)
                if current.get("last_result_hash") == result_hash:
                    changed = False
                db.execute("""UPDATE task_monitor_subscription SET cursor_json=?,next_run_at=?,
                  last_run_at=?,last_result_hash=?,updated_at=? WHERE subscription_id=?""",
                  (canonical_json(snapshot), next_run, now, result_hash, now,
                   subscription["subscription_id"]))
                if changed:
                    self._append_event(db, subscription["task_id"], "task.monitor.changed",
                        self._require_task(db, subscription["task_id"])["status"], "outcome_review",
                        safe={"subscription_id": subscription["subscription_id"],
                              "target_type": subscription["target_type"],
                              "target_id": subscription["target_id"],
                              "observation_status": snapshot["status"]},
                        internal={"snapshot": snapshot, "result_hash": result_hash})
                    record = snapshot.get("record") or {}
                    if record.get("status") == "outcome_unknown":
                        pending = db.execute("""SELECT action_id FROM task_human_action WHERE
                          task_id=? AND step_key='outcome_review' AND status='pending'
                          AND prompt_key='task.prompt.verify_unknown_outcome' LIMIT 1""",
                          (subscription["task_id"],)).fetchone()
                        if pending is None:
                            action_id = new_id()
                            db.execute("""INSERT INTO task_human_action(action_id,task_id,step_key,
                              audience,status,prompt_key,payload_json,created_at)
                              VALUES(?,?,?,'workspace','pending',?,?,?)""",
                              (action_id, subscription["task_id"], "outcome_review",
                               "task.prompt.verify_unknown_outcome", canonical_json({
                                   "subscription_id": subscription["subscription_id"],
                                   "target_type": subscription["target_type"],
                                   "target_id": subscription["target_id"],
                               }), now))
                results.append({"subscription_id": subscription["subscription_id"],
                                "task_id": subscription["task_id"], "changed": changed,
                                "snapshot": snapshot, "next_run_at": next_run})
        return results

    def _steps(self, db: sqlite3.Connection, task_id: str, plan_version: int) -> list[dict[str, Any]]:
        rows = db.execute("""SELECT * FROM task_step WHERE task_id=? AND plan_version=?
          ORDER BY ordinal,step_id""", (task_id, plan_version)).fetchall()
        return [self._decode(row) for row in rows]

    def get_task(self, task_id: str, owner: TaskOwner | None = None) -> dict[str, Any]:
        with self._lock:
            row = self._require_task(self.connection, task_id, owner)
            task = self._decode(row)
            task["steps"] = self._steps(self.connection, task_id, int(row["active_plan_version"]))
            task["plan"] = self._decode(self.connection.execute(
                "SELECT * FROM task_plan_revision WHERE task_id=? AND plan_version=?",
                (task_id, row["active_plan_version"])).fetchone())
            task["human_actions"] = [self._decode(item) for item in self.connection.execute(
                "SELECT * FROM task_human_action WHERE task_id=? ORDER BY created_at", (task_id,)).fetchall()]
            task["artifacts"] = [self._decode(item) for item in self.connection.execute(
                "SELECT * FROM task_artifact WHERE task_id=? ORDER BY created_at", (task_id,)).fetchall()]
            task["checkpoints"] = [self._decode(item) for item in self.connection.execute(
                "SELECT * FROM task_checkpoint WHERE task_id=? ORDER BY created_at", (task_id,)).fetchall()]
            task["instructions"] = [self._decode(item) for item in self.connection.execute(
                "SELECT * FROM task_instruction WHERE task_id=? ORDER BY created_at", (task_id,)).fetchall()]
            task["monitor_subscriptions"] = [self._decode(item) for item in self.connection.execute(
                "SELECT * FROM task_monitor_subscription WHERE task_id=? ORDER BY created_at",
                (task_id,)).fetchall()]
            task["etag"] = f'"task-{task_id}-{task["version"]}"'
            return task

    def list_tasks(self, owner: TaskOwner, conversation_id: str | None = None,
                   limit: int = 100) -> list[dict[str, Any]]:
        clause, params = self._owner_clause(owner)
        query = (f"SELECT task_id FROM task_instance WHERE {clause} AND NOT EXISTS "
                 "(SELECT 1 FROM task_archive a WHERE a.task_id=task_instance.task_id)")
        if conversation_id:
            query += " AND conversation_id=?"
            params.append(conversation_id)
        query += " ORDER BY updated_at DESC,task_id DESC LIMIT ?"
        params.append(max(1, min(int(limit), 100)))
        with self._lock:
            ids = [row["task_id"] for row in self.connection.execute(query, params).fetchall()]
        return [self.get_task(task_id, owner) for task_id in ids]

    def tasks_for_conversation(self, conversation_id: str, owner: TaskOwner) -> list[dict[str, Any]]:
        clause, params = self._owner_clause(owner)
        params.append(conversation_id)
        with self._lock:
            rows = self.connection.execute(
                f"SELECT task_id,title,status FROM task_instance WHERE {clause} AND conversation_id=? "
                "ORDER BY updated_at DESC", params).fetchall()
        return [dict(row) for row in rows]

    def list_archived_tasks(self, owner: TaskOwner, *, search: str = "", offset: int = 0,
                            limit: int = 50) -> tuple[list[dict[str, Any]], int]:
        clause, params = self._owner_clause(owner)
        where = f"{clause}"
        if search.strip():
            where += " AND LOWER(t.title) LIKE ?"
            params.append(f"%{search.strip().lower()}%")
        count_params = list(params)
        params.extend((max(1, min(int(limit), 100)), max(0, int(offset))))
        with self._lock:
            total = int(self.connection.execute(
                f"SELECT COUNT(*) AS total FROM task_instance t JOIN task_archive a ON a.task_id=t.task_id WHERE {where}",
                count_params).fetchone()["total"])
            rows = self.connection.execute(
                f"SELECT t.*,a.archived_at,a.archived_by FROM task_instance t JOIN task_archive a "
                f"ON a.task_id=t.task_id WHERE {where} ORDER BY a.archived_at DESC,t.task_id DESC LIMIT ? OFFSET ?",
                params).fetchall()
        items = [self._decode(row) for row in rows]
        for item in items:
            item["etag"] = f'"task-{item["task_id"]}-{item["version"]}"'
        return items, total

    def archive_task(self, task_id: str, owner: TaskOwner, expected_etag: str | None,
                     actor_id: str) -> dict[str, Any]:
        with self.tx(immediate=True) as db:
            row = self._require_task(db, task_id, owner)
            self._require_archive_etag(row, expected_etag)
            if row["status"] not in ARCHIVABLE_TASK_STATUSES:
                raise TaskRuntimeError("task_not_archivable", 409)
            existing = db.execute("SELECT 1 FROM task_archive WHERE task_id=?", (task_id,)).fetchone()
            if existing:
                raise TaskRuntimeError("task_already_archived", 409)
            subscriptions = db.execute(
                "SELECT subscription_id,status FROM task_monitor_subscription WHERE task_id=?",
                (task_id,)).fetchall()
            snapshot = {item["subscription_id"]: item["status"] for item in subscriptions}
            now = now_utc()
            db.execute("INSERT INTO task_archive(task_id,archived_at,archived_by,monitor_state_json) VALUES(?,?,?,?)",
                       (task_id, now, actor_id, canonical_json(snapshot)))
            db.execute("UPDATE task_monitor_subscription SET status='archived',updated_at=? "
                       "WHERE task_id=? AND status='active'", (now, task_id))
            db.execute("UPDATE task_instance SET version=version+1,updated_at=? WHERE task_id=?", (now, task_id))
            self._append_event(db, task_id, "task.archived", row["status"], safe={"actor_id": actor_id})
        return self.get_task(task_id, owner)

    def restore_archived_task(self, task_id: str, owner: TaskOwner,
                              expected_etag: str | None, actor_id: str) -> dict[str, Any]:
        with self.tx(immediate=True) as db:
            row = self._require_task(db, task_id, owner)
            self._require_archive_etag(row, expected_etag)
            archived = db.execute("SELECT * FROM task_archive WHERE task_id=?", (task_id,)).fetchone()
            if archived is None:
                raise TaskRuntimeError("task_not_archived", 409)
            raw = archived["monitor_state_json"]
            snapshot = json.loads(raw) if isinstance(raw, str) else (raw or {})
            now = now_utc()
            for subscription_id, status in snapshot.items():
                db.execute("UPDATE task_monitor_subscription SET status=?,updated_at=? "
                           "WHERE subscription_id=? AND task_id=?", (status, now, subscription_id, task_id))
            db.execute("DELETE FROM task_archive WHERE task_id=?", (task_id,))
            db.execute("UPDATE task_instance SET version=version+1,updated_at=? WHERE task_id=?", (now, task_id))
            self._append_event(db, task_id, "task.restored", row["status"], safe={"actor_id": actor_id})
        return self.get_task(task_id, owner)

    def task_archive_impact(self, task_id: str, owner: TaskOwner) -> dict[str, Any]:
        with self._lock:
            row = self._require_task(self.connection, task_id, owner)
            archived = self.connection.execute("SELECT 1 FROM task_archive WHERE task_id=?", (task_id,)).fetchone()
            tables = ("task_input_snapshot", "task_business_entity", "task_field_fact",
                      "task_uncertainty", "task_monitor_subscription", "task_plan_revision",
                      "task_step", "task_step_attempt", "task_checkpoint", "task_instruction",
                      "task_human_action", "task_event", "task_resume_outbox", "task_artifact")
            counts = {table: int(self.connection.execute(
                f"SELECT COUNT(*) AS total FROM {table} WHERE task_id=?", (task_id,)).fetchone()["total"])
                for table in tables}
            refs = [dict(item) for item in self.connection.execute(
                "SELECT subscription_id,task_id FROM task_monitor_subscription WHERE target_type='task' "
                "AND target_id=? AND task_id<>? AND status='active'", (task_id, task_id)).fetchall()]
        return {"task_id": task_id, "title": row["title"], "status": row["status"],
                "archived": bool(archived), "subrecord_counts": counts,
                "subrecord_count": sum(counts.values()), "monitor_references": refs,
                "can_purge": bool(archived) and not refs,
                "etag": f'"task-{task_id}-{row["version"]}"'}

    @staticmethod
    def _require_archive_etag(row: sqlite3.Row, expected_etag: str | None) -> None:
        if not expected_etag:
            raise TaskRuntimeError("archive_precondition_required", 428)
        if expected_etag != f'"task-{row["task_id"]}-{row["version"]}"':
            raise TaskRuntimeError("archive_version_conflict", 412)

    def archive_idempotent(self, scope: str, key: str, payload: Mapping[str, Any],
                           action: Callable[[], dict[str, Any]]) -> dict[str, Any]:
        if not key or len(key) > 128:
            raise TaskRuntimeError("archive_idempotency_key_required", 400)
        digest = content_hash(dict(payload))
        with self._idempotency_lock:
            row = self.connection.execute(
                "SELECT * FROM archive_idempotency WHERE scope=? AND idempotency_key=?", (scope, key)).fetchone()
            if row:
                if row["payload_hash"] != digest:
                    raise TaskRuntimeError("archive_idempotency_conflict", 409)
                return json.loads(row["response_json"]) if isinstance(row["response_json"], str) else row["response_json"]
            result = action()
            with self.tx(immediate=True) as db:
                db.execute("INSERT INTO archive_idempotency VALUES(?,?,?,?,?)",
                           (scope, key, digest, canonical_json(result), now_utc()))
            return result

    def purge_task_records(self, task_id: str, owner: TaskOwner, expected_etag: str | None,
                           actor_id: str) -> dict[str, int]:
        del actor_id
        with self.tx(immediate=True) as db:
            row = self._require_task(db, task_id, owner)
            self._require_archive_etag(row, expected_etag)
            if db.execute("SELECT 1 FROM task_archive WHERE task_id=?", (task_id,)).fetchone() is None:
                raise TaskRuntimeError("task_not_archived", 409)
            refs = db.execute("SELECT subscription_id,task_id FROM task_monitor_subscription "
                              "WHERE target_type='task' AND target_id=? AND task_id<>? AND status='active'",
                              (task_id, task_id)).fetchall()
            if refs:
                exc = TaskRuntimeError("task_monitor_references_exist", 409)
                exc.references = [dict(item) for item in refs]
                raise exc
            order = ("task_uncertainty", "task_field_fact", "task_business_entity",
                     "task_input_snapshot", "task_monitor_subscription", "task_step_attempt",
                     "task_checkpoint", "task_artifact", "task_human_action", "task_instruction",
                     "task_event", "task_resume_outbox", "task_step", "task_plan_revision", "task_archive")
            counts: dict[str, int] = {}
            for table in order:
                result = db.execute(f"DELETE FROM {table} WHERE task_id=?", (task_id,))
                counts[table] = max(0, int(result.rowcount))
            # Task idempotency is scoped, rather than linked by a foreign key.
            result = db.execute("DELETE FROM task_idempotency WHERE scope LIKE ?", (f"%{task_id}%",))
            counts["task_idempotency"] = max(0, int(result.rowcount))
            result = db.execute("DELETE FROM archive_idempotency WHERE scope LIKE ?", (f"%{task_id}%",))
            counts["archive_idempotency"] = max(0, int(result.rowcount))
            result = db.execute("DELETE FROM task_instance WHERE task_id=?", (task_id,))
            counts["task_instance"] = max(0, int(result.rowcount))
            return counts

    def events(self, task_id: str, after_sequence: int = 0,
               owner: TaskOwner | None = None) -> list[TaskEvent]:
        with self._lock:
            self._require_task(self.connection, task_id, owner)
            rows = self.connection.execute("""SELECT * FROM task_event WHERE task_id=? AND
              sequence>? ORDER BY sequence""", (task_id, max(0, int(after_sequence)))).fetchall()
        return [TaskEvent(row["event_id"], row["task_id"], int(row["sequence"]), row["type"],
                          row["status"], row["step_key"], json.loads(row["safe_json"]),
                          json.loads(row["internal_json"]), row["occurred_at"]) for row in rows]

    def latest_event(self, task_id: str) -> TaskEvent | None:
        events = self.events(task_id, max(0, self.get_task(task_id)["last_sequence"] - 1))
        return events[-1] if events else None

    def idempotent(self, scope: str, key: str, payload: Mapping[str, Any],
                   action: Callable[[], dict[str, Any]]) -> dict[str, Any]:
        if not key or len(key) > 255:
            raise TaskRuntimeError("task_idempotency_key_required", 400)
        digest = content_hash(dict(payload))
        pending = {"__task_runtime_pending__": True}
        with self._idempotency_lock:
            try:
                with self.tx(immediate=True) as db:
                    row = db.execute("SELECT * FROM task_idempotency WHERE scope=? AND idempotency_key=?",
                                     (scope, key)).fetchone()
                    if row:
                        if row["payload_hash"] != digest:
                            raise TaskRuntimeError("task_idempotency_conflict", 409)
                        raw_response = row["response_json"]
                        response = (json.loads(raw_response)
                                    if isinstance(raw_response, str) else raw_response)
                        if response == pending:
                            raise TaskRuntimeError("task_idempotency_outcome_unknown", 409)
                        return response
                    db.execute("INSERT INTO task_idempotency VALUES(?,?,?,?,?)",
                               (scope, key, digest, canonical_json(pending), now_utc()))
            except TaskRuntimeError:
                raise
            except Exception:
                # A concurrent process may have won the unique-key reservation.
                row = self.connection.execute(
                    "SELECT * FROM task_idempotency WHERE scope=? AND idempotency_key=?",
                    (scope, key)).fetchone()
                if row is None:
                    raise
                if row["payload_hash"] != digest:
                    raise TaskRuntimeError("task_idempotency_conflict", 409) from None
                raw_response = row["response_json"]
                response = json.loads(raw_response) if isinstance(raw_response, str) else raw_response
                if response == pending:
                    raise TaskRuntimeError("task_idempotency_outcome_unknown", 409) from None
                return response
            try:
                value = action()
            except Exception:
                with self.tx(immediate=True) as db:
                    db.execute("""DELETE FROM task_idempotency WHERE scope=? AND
                      idempotency_key=? AND payload_hash=?""", (scope, key, digest))
                raise
            with self.tx(immediate=True) as db:
                db.execute("""UPDATE task_idempotency SET response_json=? WHERE scope=? AND
                  idempotency_key=? AND payload_hash=?""",
                  (canonical_json(value), scope, key, digest))
            return value

    @staticmethod
    def _require_etag(row: sqlite3.Row, expected_etag: str | None) -> None:
        if not expected_etag:
            raise TaskRuntimeError("task_precondition_required", 428)
        if expected_etag != f'"task-{row["task_id"]}-{row["version"]}"':
            raise TaskRuntimeError("task_version_conflict", 412)

    def command(self, task_id: str, command: str, owner: TaskOwner,
                expected_etag: str | None, actor_id: str) -> dict[str, Any]:
        if command not in {"pause", "resume", "cancel", "retry"}:
            raise TaskRuntimeError("task_command_invalid")
        with self.tx(immediate=True) as db:
            row = self._require_task(db, task_id, owner)
            self._require_etag(row, expected_etag)
            status, now = row["status"], now_utc()
            if status in TERMINAL_TASK_STATUSES:
                raise TaskRuntimeError("task_command_not_allowed", 409)
            if command == "pause":
                if status in {"paused", "pause_requested"}:
                    return self.get_task(task_id, owner)
                if status not in {"queued", "running", "retry_wait"}:
                    raise TaskRuntimeError("task_not_pausable", 409)
                running = db.execute("""SELECT 1 FROM task_step WHERE task_id=? AND
                  plan_version=? AND status='running' LIMIT 1""",
                  (task_id, row["active_plan_version"])).fetchone()
                next_status = "pause_requested" if running else "paused"
                self._assert_transition(status, next_status)
                db.execute("""UPDATE task_instance SET status=?,pause_requested=1,version=version+1,
                  updated_at=? WHERE task_id=?""", (next_status, now, task_id))
                self._append_event(db, task_id, "task.pause_requested" if running else "task.paused",
                                   next_status, safe={"actor_id": actor_id})
            elif command == "resume":
                if status not in {"paused", "pause_requested"}:
                    raise TaskRuntimeError("task_not_resumable", 409)
                self._assert_transition(status, "queued")
                db.execute("""UPDATE task_instance SET status='queued',pause_requested=0,error_code=NULL,
                  version=version+1,updated_at=? WHERE task_id=?""", (now, task_id))
                command_id = new_id()
                db.execute("""INSERT OR IGNORE INTO task_resume_outbox(command_id,task_id,command_type,
                  idempotency_key,payload_json,status,created_at,updated_at) VALUES(?,?, 'resume',?,?,
                  'pending',?,?)""", (command_id, task_id, f"resume:{task_id}:{row['version']}", "{}", now, now))
                self._append_event(db, task_id, "task.resumed", "queued", safe={"actor_id": actor_id})
            elif command == "cancel":
                self._assert_transition(status, "cancelled")
                db.execute("""UPDATE task_instance SET status='cancelled',cancel_requested=1,
                  pause_requested=0,version=version+1,updated_at=?,completed_at=? WHERE task_id=?""",
                  (now, now, task_id))
                db.execute("""UPDATE task_step SET status='cancelled',updated_at=? WHERE task_id=?
                  AND plan_version=? AND status IN ('pending','retry_wait','waiting_input','waiting_review','failed')""",
                  (now, task_id, row["active_plan_version"]))
                db.execute("UPDATE task_human_action SET status='cancelled',resolved_at=? WHERE task_id=? AND status='pending'",
                           (now, task_id))
                self._append_event(db, task_id, "task.cancelled", "cancelled", safe={"actor_id": actor_id})
            else:
                if status not in {"failed", "retry_wait"}:
                    raise TaskRuntimeError("task_no_retryable_step", 409)
                failed = db.execute("""SELECT * FROM task_step WHERE task_id=? AND plan_version=?
                  AND status IN ('failed','retry_wait') ORDER BY ordinal LIMIT 1""",
                  (task_id, row["active_plan_version"])).fetchone()
                if failed is None:
                    raise TaskRuntimeError("task_no_retryable_step", 409)
                self._assert_transition(status, "queued")
                db.execute("""UPDATE task_step SET status='pending',error_code=NULL,lease_owner=NULL,
                  lease_until=NULL,updated_at=? WHERE step_id=?""", (now, failed["step_id"]))
                db.execute("""UPDATE task_instance SET status='queued',error_code=NULL,version=version+1,
                  updated_at=? WHERE task_id=?""", (now, task_id))
                self._append_event(db, task_id, "task.retry_queued", "queued", failed["step_key"],
                                   safe={"actor_id": actor_id})
        return self.get_task(task_id, owner)

    def claim_step(self, worker_id: str, *, lease_seconds: int = 60,
                   task_id: str | None = None) -> ClaimedStep | None:
        now = now_utc()
        until = (datetime.now(timezone.utc) + timedelta(seconds=max(1, lease_seconds))).isoformat().replace("+00:00", "Z")
        with self.tx(immediate=True) as db:
            task_filter = " AND t.task_id=?" if task_id else ""
            parameters: list[Any] = [now, now]
            if task_id:
                parameters.append(task_id)
            candidates = db.execute("""SELECT s.*,t.context_json,t.status AS task_status,
              t.pause_requested,t.cancel_requested FROM task_step s JOIN task_instance t ON t.task_id=s.task_id
              WHERE s.plan_version=t.active_plan_version AND t.status IN ('queued','running','retry_wait')
              AND t.pause_requested=0 AND t.cancel_requested=0 AND
              ((s.status IN ('pending','retry_wait') AND (s.lease_until IS NULL OR s.lease_until<=?))
               OR (s.status='running' AND s.lease_until<?))
              """ + task_filter + " ORDER BY t.created_at,s.ordinal,s.step_id LIMIT 50",
              parameters).fetchall()
            selected = None
            for row in candidates:
                dependencies = json.loads(row["dependencies_json"])
                if dependencies:
                    completed = {item["step_key"] for item in db.execute("""SELECT step_key FROM task_step
                      WHERE task_id=? AND plan_version=? AND status='completed'""",
                      (row["task_id"], row["plan_version"])).fetchall()}
                    if not set(dependencies).issubset(completed):
                        continue
                selected = row
                break
            if selected is None:
                return None
            attempt_no = int(selected["attempt_count"]) + 1
            attempt_id = new_id()
            cursor = db.execute("""UPDATE task_step SET status='running',lease_owner=?,lease_until=?,
              attempt_count=?,started_at=COALESCE(started_at,?),updated_at=? WHERE step_id=? AND
              ((status IN ('pending','retry_wait') AND (lease_until IS NULL OR lease_until<=?))
               OR (status='running' AND lease_until<?))""",
              (worker_id, until, attempt_no, now, now, selected["step_id"], now, now))
            if cursor.rowcount != 1:
                return None
            db.execute("""UPDATE task_step_attempt SET status='lease_expired',
              error_code='task_step_lease_expired',completed_at=? WHERE step_id=? AND status='running'""",
              (now, selected["step_id"]))
            db.execute("""INSERT INTO task_step_attempt(attempt_id,task_id,step_id,attempt_no,
              worker_id,status,started_at) VALUES(?,?,?,?,?,'running',?)""",
              (attempt_id, selected["task_id"], selected["step_id"], attempt_no, worker_id, now))
            self._assert_transition(selected["task_status"], "running")
            db.execute("""UPDATE task_instance SET status='running',current_step_key=?,version=version+1,
              updated_at=? WHERE task_id=?""", (selected["step_key"], now, selected["task_id"]))
            self._append_event(db, selected["task_id"], "task.step.started", "running",
                               selected["step_key"], safe={"attempt": attempt_no})
            return ClaimedStep(selected["task_id"], selected["step_id"], int(selected["plan_version"]),
                               selected["step_key"], selected["executor"], selected["risk_level"],
                               selected["audience"], json.loads(selected["context_json"]),
                               attempt_id, attempt_no)

    def defer_claim_for_control(self, claim: ClaimedStep, worker_id: str) -> dict[str, Any] | None:
        """Release a just-claimed step when pause/cancel arrived before execution."""
        now = now_utc()
        with self.tx(immediate=True) as db:
            task, _step = self._assert_lease(db, claim, worker_id)
            if task["cancel_requested"]:
                db.execute("""UPDATE task_step SET status='cancelled',lease_owner=NULL,
                  lease_until=NULL,updated_at=? WHERE step_id=?""", (now, claim.step_id))
                db.execute("""UPDATE task_step_attempt SET status='cancelled',completed_at=?
                  WHERE attempt_id=?""", (now, claim.attempt_id))
                self._append_event(db, claim.task_id, "task.step.cancelled", "cancelled",
                                   claim.step_key)
                return self.get_task(claim.task_id)
            if task["pause_requested"]:
                self._assert_transition(task["status"], "paused")
                db.execute("""UPDATE task_step SET status='pending',lease_owner=NULL,
                  lease_until=NULL,updated_at=? WHERE step_id=?""", (now, claim.step_id))
                db.execute("""UPDATE task_step_attempt SET status='paused',completed_at=?
                  WHERE attempt_id=?""", (now, claim.attempt_id))
                db.execute("""UPDATE task_instance SET status='paused',version=version+1,
                  updated_at=? WHERE task_id=?""", (now, claim.task_id))
                self._append_event(db, claim.task_id, "task.paused", "paused", claim.step_key)
                return self.get_task(claim.task_id)
        return None

    def _assert_lease(self, db: sqlite3.Connection, claim: ClaimedStep,
                      worker_id: str) -> tuple[sqlite3.Row, sqlite3.Row]:
        task = self._require_task(db, claim.task_id)
        step = db.execute("SELECT * FROM task_step WHERE step_id=?", (claim.step_id,)).fetchone()
        if step is None or step["status"] != "running" or step["lease_owner"] != worker_id:
            raise TaskRuntimeError("task_step_lease_lost", 409)
        return task, step

    def complete_step(self, claim: ClaimedStep, worker_id: str, output: Mapping[str, Any],
                      artifacts: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        artifacts, now = artifacts or [], now_utc()
        output_data = dict(output)
        output_digest = content_hash(output_data)
        checkpoint_id = new_id()
        with self.tx(immediate=True) as db:
            task, _step = self._assert_lease(db, claim, worker_id)
            if task["cancel_requested"]:
                db.execute("UPDATE task_step SET status='cancelled',lease_owner=NULL,lease_until=NULL,updated_at=? WHERE step_id=?",
                           (now, claim.step_id))
                db.execute("UPDATE task_step_attempt SET status='cancelled',completed_at=? WHERE attempt_id=?",
                           (now, claim.attempt_id))
                self._append_event(db, claim.task_id, "task.step.cancelled", "cancelled",
                                   claim.step_key)
                return self.get_task(claim.task_id)
            input_digest = content_hash(self._input_snapshot(db, claim))
            db.execute("""INSERT INTO task_checkpoint(checkpoint_id,task_id,step_id,plan_version,step_key,
              input_hash,output_hash,output_json,artifact_refs_json,executor_version,created_at)
              VALUES(?,?,?,?,?,?,?,?,?,'task-runtime-v1',?)""",
              (checkpoint_id, claim.task_id, claim.step_id, claim.plan_version, claim.step_key,
               input_digest, output_digest, canonical_json(output_data),
               canonical_json([item.get("artifact_id") for item in artifacts]), now))
            db.execute("""UPDATE task_step SET status='completed',input_hash=?,output_json=?,output_hash=?,
              checkpoint_id=?,lease_owner=NULL,lease_until=NULL,completed_at=?,updated_at=? WHERE step_id=?""",
              (input_digest, canonical_json(output_data), output_digest, checkpoint_id, now, now, claim.step_id))
            db.execute("""UPDATE task_step_attempt SET status='completed',input_hash=?,output_hash=?,
              completed_at=? WHERE attempt_id=?""", (input_digest, output_digest, now, claim.attempt_id))
            paused = bool(task["pause_requested"])
            remaining = db.execute("""SELECT 1 FROM task_step WHERE task_id=? AND plan_version=?
              AND status NOT IN ('completed','superseded','cancelled') LIMIT 1""",
              (claim.task_id, claim.plan_version)).fetchone()
            next_status = "paused" if paused else ("queued" if remaining else "completed")
            self._assert_transition(task["status"], next_status)
            completed_at = now if next_status == "completed" else None
            db.execute("""UPDATE task_instance SET status=?,current_step_key=?,pause_requested=?,
              version=version+1,updated_at=?,completed_at=? WHERE task_id=?""",
              (next_status, claim.step_key, int(paused), now, completed_at, claim.task_id))
            self._append_event(db, claim.task_id, "task.step.completed", next_status, claim.step_key,
                               safe={"checkpoint_id": checkpoint_id, "has_artifacts": bool(artifacts)},
                               internal={"output_hash": output_digest})
            if next_status == "paused":
                self._append_event(db, claim.task_id, "task.paused", "paused", claim.step_key)
            elif next_status == "completed":
                self._append_event(db, claim.task_id, "task.completed", "completed", claim.step_key)
        return self.get_task(claim.task_id)

    def wait_step(self, claim: ClaimedStep, worker_id: str, *, status: str,
                  prompt_key: str, missing: list[str] | None = None,
                  output: Mapping[str, Any] | None = None) -> dict[str, Any]:
        if status not in {"waiting_input", "waiting_review"}:
            raise TaskRuntimeError("task_wait_status_invalid")
        now, action_id = now_utc(), new_id()
        audience = "customer" if claim.audience == "customer" else "workspace"
        with self.tx(immediate=True) as db:
            task, _step = self._assert_lease(db, claim, worker_id)
            self._assert_transition(task["status"], status)
            db.execute("""UPDATE task_step SET status=?,output_json=?,lease_owner=NULL,lease_until=NULL,
              updated_at=? WHERE step_id=?""", (status, canonical_json(dict(output or {})), now, claim.step_id))
            db.execute("UPDATE task_step_attempt SET status=?,completed_at=? WHERE attempt_id=?",
                       (status, now, claim.attempt_id))
            db.execute("""INSERT INTO task_human_action(action_id,task_id,step_key,audience,status,
              prompt_key,payload_json,created_at) VALUES(?,?,?,?, 'pending',?,?,?)""",
              (action_id, claim.task_id, claim.step_key, audience, prompt_key,
               canonical_json({"missing_fields": missing or []}), now))
            db.execute("""UPDATE task_instance SET status=?,current_step_key=?,version=version+1,
              updated_at=? WHERE task_id=?""", (status, claim.step_key, now, claim.task_id))
            self._append_event(db, claim.task_id, f"task.step.{status}", status, claim.step_key,
                               safe={"action_id": action_id, "prompt_key": prompt_key,
                                     "missing_fields": missing or []})
        return self.get_task(claim.task_id)

    def fail_step(self, claim: ClaimedStep, worker_id: str, error_code: str,
                  *, retryable: bool = True, max_attempts: int = 3) -> dict[str, Any]:
        now = now_utc()
        with self.tx(immediate=True) as db:
            task, _step = self._assert_lease(db, claim, worker_id)
            retry_wait = retryable and claim.attempt_no < max_attempts
            step_status, task_status = ("retry_wait", "retry_wait") if retry_wait else ("failed", "failed")
            self._assert_transition(task["status"], task_status)
            db.execute("""UPDATE task_step SET status=?,error_code=?,lease_owner=NULL,lease_until=NULL,
              updated_at=? WHERE step_id=?""", (step_status, error_code[:128], now, claim.step_id))
            db.execute("""UPDATE task_step_attempt SET status=?,error_code=?,completed_at=? WHERE attempt_id=?""",
                       (step_status, error_code[:128], now, claim.attempt_id))
            db.execute("""UPDATE task_instance SET status=?,error_code=?,version=version+1,
              updated_at=? WHERE task_id=?""", (task_status, error_code[:128], now, claim.task_id))
            self._append_event(db, claim.task_id, "task.step.retry_wait" if retry_wait else "task.step.failed",
                               task_status, claim.step_key, safe={"error_code": error_code[:128],
                               "attempt": claim.attempt_no})
        return self.get_task(claim.task_id)

    def apply_instruction(self, task_id: str, owner: TaskOwner, content: str,
                          changes: Mapping[str, Any], impacts: list[str], plan: list[dict[str, Any]]) -> dict[str, Any]:
        content = str(content).strip()
        if not content or len(content) > 10000:
            raise TaskRuntimeError("task_instruction_invalid", 422)
        instruction_id, now = new_id(), now_utc()
        with self.tx(immediate=True) as db:
            task = self._require_task(db, task_id, owner)
            if task["status"] in TERMINAL_TASK_STATUSES:
                raise TaskRuntimeError("task_instruction_not_allowed", 409)
            self._assert_transition(task["status"], "replanning")
            db.execute("UPDATE task_instance SET status='replanning',updated_at=? WHERE task_id=?",
                       (now, task_id))
            self._append_event(db, task_id, "task.replanning", "replanning", safe={
                "actor_type": owner.actor_type,
            })
            old_version, new_version = int(task["active_plan_version"]), int(task["active_plan_version"]) + 1
            context = json.loads(task["context_json"])
            context.update(dict(changes))
            db.execute("""INSERT INTO task_instruction(instruction_id,task_id,conversation_id,actor_type,
              actor_id,content,changes_json,impact_json,status,created_at) VALUES(?,?,?,?,?,?,?,?, 'applied',?)""",
              (instruction_id, task_id, task["conversation_id"], owner.actor_type, owner.actor_id,
               content, canonical_json(dict(changes)), canonical_json(impacts), now))
            old_steps = {row["step_key"]: row for row in db.execute("""SELECT * FROM task_step
              WHERE task_id=? AND plan_version=?""", (task_id, old_version)).fetchall()}
            reused, invalidated = [], []
            preserved_waiting: set[str] = set()
            for key, row in old_steps.items():
                if key in impacts and row["status"] == "completed":
                    invalidated.append(key)
                    if row["checkpoint_id"]:
                        db.execute("""UPDATE task_checkpoint SET valid=0,
                          invalidated_by_instruction_id=? WHERE checkpoint_id=?""",
                          (instruction_id, row["checkpoint_id"]))
                if row["status"] not in {"completed", "cancelled", "superseded"}:
                    db.execute("UPDATE task_step SET status='superseded',superseded_at=?,updated_at=? WHERE step_id=?",
                               (now, now, row["step_id"]))
                elif key in impacts and row["status"] == "completed":
                    db.execute("UPDATE task_step SET status='superseded',superseded_at=?,updated_at=? WHERE step_id=?",
                               (now, now, row["step_id"]))
            artifact_steps = set(impacts)
            if "internal_review" in artifact_steps:
                artifact_steps.add("quote_drafting")
            if artifact_steps:
                placeholders = ",".join("?" for _ in artifact_steps)
                db.execute(f"""UPDATE task_artifact SET approved=0,visibility='internal'
                  WHERE task_id=? AND step_key IN ({placeholders})""",
                  [task_id, *sorted(artifact_steps)])
            diff = {"instruction_id": instruction_id, "reused": reused,
                    "invalidated": invalidated, "impacted": impacts, "rerun": [],
                    "changes": dict(changes)}
            db.execute("""INSERT INTO task_plan_revision(task_id,plan_version,instruction_id,plan_json,
              plan_hash,diff_json,created_at) VALUES(?,?,?,?,?,?,?)""",
              (task_id, new_version, instruction_id, canonical_json(plan), content_hash(plan),
               canonical_json(diff), now))
            for ordinal, item in enumerate(plan, 1):
                old = old_steps.get(item["step_key"])
                can_reuse = bool(old and old["status"] in {"completed", "waiting_input", "waiting_review"}
                                 and item["step_key"] not in impacts)
                status = old["status"] if can_reuse else "pending"
                if can_reuse:
                    reused.append(item["step_key"])
                    if status in {"waiting_input", "waiting_review"}:
                        preserved_waiting.add(item["step_key"])
                db.execute("""INSERT INTO task_step(step_id,task_id,plan_version,step_key,ordinal,
                  label_key,executor,risk_level,audience,dependencies_json,status,input_hash,output_json,
                  output_hash,checkpoint_id,attempt_count,started_at,completed_at,created_at,updated_at)
                  VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                  (new_id(), task_id, new_version, item["step_key"], ordinal, item["label_key"],
                   item["executor"], item["risk_level"], item["audience"],
                   canonical_json(item.get("dependencies", [])), status,
                   old["input_hash"] if can_reuse else None,
                   old["output_json"] if can_reuse else "{}",
                   old["output_hash"] if can_reuse else None,
                   old["checkpoint_id"] if can_reuse else None,
                   int(old["attempt_count"]) if can_reuse else 0,
                   old["started_at"] if can_reuse else None,
                   old["completed_at"] if can_reuse else None, now, now))
            diff["reused"] = reused
            diff["rerun"] = [item["step_key"] for item in plan if item["step_key"] not in reused]
            db.execute("UPDATE task_plan_revision SET diff_json=? WHERE task_id=? AND plan_version=?",
                       (canonical_json(diff), task_id, new_version))
            for action in db.execute("""SELECT action_id,step_key FROM task_human_action
              WHERE task_id=? AND status='pending'""", (task_id,)).fetchall():
                if action["step_key"] not in preserved_waiting:
                    db.execute("""UPDATE task_human_action SET status='superseded',resolved_at=?
                      WHERE action_id=?""", (now, action["action_id"]))
            waiting_step = next((item for item in plan if item["step_key"] in preserved_waiting), None)
            next_status = old_steps[waiting_step["step_key"]]["status"] if waiting_step else "queued"
            next_step_key = (waiting_step["step_key"] if waiting_step else
                             next((item["step_key"] for item in plan if item["step_key"] not in reused),
                                  task["current_step_key"]))
            self._assert_transition("replanning", next_status)
            db.execute("""UPDATE task_instance SET status=?,active_plan_version=?,context_json=?,
              current_step_key=?,pause_requested=0,error_code=NULL,version=version+1,
              updated_at=? WHERE task_id=?""",
              (next_status, new_version, canonical_json(context), next_step_key, now, task_id))
            db.execute("UPDATE task_instruction SET applied_at=? WHERE instruction_id=?", (now, instruction_id))
            self._append_event(db, task_id, "task.plan.revised", next_status,
              waiting_step["step_key"] if waiting_step else None, safe={
                "plan_version": new_version, "reused": reused, "rerun": diff["rerun"],
            }, internal={"instruction_id": instruction_id, "changes": dict(changes)})
        return self.get_task(task_id, owner)

    def resolve_action(self, task_id: str, action_id: str, owner: TaskOwner,
                       decision: str, comment: str = "") -> dict[str, Any]:
        if decision not in {"approve", "reject", "confirm"}:
            raise TaskRuntimeError("task_decision_invalid", 422)
        now = now_utc()
        with self.tx(immediate=True) as db:
            task = self._require_task(db, task_id, owner)
            action = db.execute("SELECT * FROM task_human_action WHERE task_id=? AND action_id=?",
                                (task_id, action_id)).fetchone()
            if action is None or action["status"] != "pending":
                raise TaskRuntimeError("task_action_not_found", 404)
            if owner.is_customer and action["audience"] != "customer":
                raise TaskRuntimeError("task_action_not_found", 404)
            if action["step_key"] == "outcome_review" and action["prompt_key"] == "task.prompt.verify_unknown_outcome":
                if decision not in {"confirm", "reject"}:
                    raise TaskRuntimeError("task_decision_invalid", 422)
                db.execute("""UPDATE task_human_action SET status='resolved',decision_json=?,
                  resolved_at=?,resolved_by=? WHERE action_id=?""",
                  (canonical_json({"decision": decision, "comment": comment[:1000]}),
                   now, owner.actor_id, action_id))
                self._append_event(db, task_id, "task.monitor.outcome_verified", task["status"],
                    "outcome_review", safe={"action_id": action_id, "decision": decision})
                return self.get_task(task_id, owner)
            step = db.execute("""SELECT * FROM task_step WHERE task_id=? AND plan_version=? AND step_key=?""",
                              (task_id, task["active_plan_version"], action["step_key"])).fetchone()
            if step is None or step["status"] != "waiting_review":
                raise TaskRuntimeError("task_action_not_found", 404)
            allowed_decisions = ({"approve", "reject"} if step["step_key"] in {"internal_review", "workspace_review"}
                                 else {"confirm", "reject"} if step["step_key"] == "customer_confirmation"
                                 else set())
            if decision not in allowed_decisions:
                raise TaskRuntimeError("task_decision_invalid", 422)
            db.execute("""UPDATE task_human_action SET status='resolved',decision_json=?,resolved_at=?,
              resolved_by=? WHERE action_id=?""",
              (canonical_json({"decision": decision, "comment": comment[:1000]}), now, owner.actor_id, action_id))
            if decision == "reject":
                self._assert_transition(task["status"], "failed")
                db.execute("UPDATE task_step SET status='failed',error_code='human_rejected',updated_at=? WHERE step_id=?",
                           (now, step["step_id"]))
                next_status = "failed"
            else:
                output = {"decision": decision, "resolved_by": owner.actor_id, "comment": comment[:1000]}
                digest = content_hash(output)
                checkpoint_id = new_id()
                db.execute("""INSERT INTO task_checkpoint(checkpoint_id,task_id,step_id,plan_version,step_key,
                  input_hash,output_hash,output_json,artifact_refs_json,executor_version,created_at)
                  VALUES(?,?,?,?,?,?,?,?,?,'human-decision-v1',?)""",
                  (checkpoint_id, task_id, step["step_id"], task["active_plan_version"], step["step_key"],
                   content_hash(json.loads(task["context_json"])), digest, canonical_json(output), "[]", now))
                db.execute("""UPDATE task_step SET status='completed',output_json=?,output_hash=?,checkpoint_id=?,
                  completed_at=?,updated_at=? WHERE step_id=?""",
                  (canonical_json(output), digest, checkpoint_id, now, now, step["step_id"]))
                if step["step_key"] == "internal_review" and decision == "approve":
                    db.execute("UPDATE task_artifact SET approved=1,visibility='customer' WHERE task_id=? AND step_key='quote_drafting'",
                               (task_id,))
                next_status = "queued"
                self._assert_transition(task["status"], next_status)
            db.execute("""UPDATE task_instance SET status=?,error_code=?,version=version+1,
              updated_at=? WHERE task_id=?""",
              (next_status, "human_rejected" if decision == "reject" else None, now, task_id))
            self._append_event(db, task_id, "task.human_action.resolved", next_status,
                               action["step_key"], safe={"action_id": action_id, "decision": decision})
        return self.get_task(task_id, owner)

    def save_artifact(self, task_id: str, step_key: str, plan_version: int,
                      visibility: str, kind: str, path: str | Path) -> dict[str, Any]:
        resolved = Path(path).resolve()
        data, now = resolved.read_bytes(), now_utc()
        record = {"artifact_id": new_id(), "task_id": task_id, "step_key": step_key,
                  "plan_version": int(plan_version), "visibility": visibility, "kind": kind,
                  "file_name": resolved.name, "storage_path": str(resolved), "byte_size": len(data),
                  "sha256": hashlib.sha256(data).hexdigest(), "approved": False, "created_at": now}
        with self.tx(immediate=True) as db:
            self._require_task(db, task_id)
            db.execute("""INSERT INTO task_artifact(artifact_id,task_id,step_key,plan_version,
              visibility,kind,file_name,storage_path,byte_size,sha256,approved,created_at)
              VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""", tuple(record.values()))
        return record

    def acknowledge_resume_outbox(self, task_id: str) -> None:
        now = now_utc()
        with self.tx(immediate=True) as db:
            self._require_task(db, task_id)
            db.execute("""UPDATE task_resume_outbox SET status='completed',lease_owner=NULL,
              lease_until=NULL,updated_at=? WHERE task_id=? AND status='pending'""",
              (now, task_id))


def create_task_runtime_repository(database_path: str | Path | None = None) -> TaskRuntimeRepository:
    config = load_business_config()
    if config.database_backend == "mysql" and database_path is None:
        from agent.business.mysql_task_runtime_repository import MySQLTaskRuntimeRepository
        return MySQLTaskRuntimeRepository()
    return SQLiteTaskRuntimeRepository(database_path)
