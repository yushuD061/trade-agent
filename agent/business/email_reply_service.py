"""Versioned fixed email templates and reply-to-original-message drafts."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import threading
from typing import Any, Mapping
import uuid

from agent.business.config import load_business_config
from agent.business.mysql_database import create_connection


PLACEHOLDER_RE = re.compile(r"{{\s*([a-z][a-z0-9_]*)\s*}}", re.I)
PLACEHOLDER_TOKEN_RE = re.compile(r"{{.*?}}", re.S)
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
TRUSTED_AUTHORITIES = frozenset({
    "customer_email", "approved_quote", "operator_confirmed", "account_master", "system",
})


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def _hash(value: Any) -> str:
    raw = value if isinstance(value, str) else _json(value)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class EmailReplyError(RuntimeError):
    def __init__(self, code: str, status_code: int = 400):
        self.code, self.status_code = code, status_code
        super().__init__(code)


class _MySQLResult:
    def __init__(self, cursor): self.cursor = cursor
    def fetchone(self): return self.cursor.fetchone()
    def fetchall(self): return self.cursor.fetchall()
    @property
    def rowcount(self): return self.cursor.rowcount


class _MySQLAdapter:
    def __init__(self, raw): self.raw = raw
    def execute(self, sql: str, parameters=()):
        cursor = self.raw.cursor()
        cursor.execute(sql.replace("INSERT OR IGNORE", "INSERT IGNORE").replace("?", "%s"), parameters)
        return _MySQLResult(cursor)


class EmailReplyRepository:
    def __init__(self, connection=None, *, mysql: bool = False):
        self.mysql = mysql
        self.raw = connection or (create_connection() if mysql else sqlite3.connect(
            load_business_config().database_path, check_same_thread=False))
        if not mysql:
            self.raw.row_factory = sqlite3.Row
        self.connection = _MySQLAdapter(self.raw) if mysql else self.raw
        self._lock = threading.RLock()
        self.migrate()

    @contextmanager
    def tx(self):
        with self._lock:
            if self.mysql:
                self.raw.begin()
            else:
                self.raw.execute("BEGIN IMMEDIATE")
            try:
                yield self.connection
                self.raw.commit()
            except Exception:
                self.raw.rollback()
                raise

    def migrate(self) -> None:
        if self.mysql:
            rows = self.connection.execute("""SELECT table_name FROM information_schema.tables
              WHERE table_schema=DATABASE() AND table_name IN
              ('ops_email_template','ops_email_reply_draft','ops_email_reply_approval','ops_email_reply_idempotency')""").fetchall()
            if {row["table_name"] for row in rows} != {
                    "ops_email_template", "ops_email_reply_draft", "ops_email_reply_approval",
                    "ops_email_reply_idempotency"}:
                raise EmailReplyError("email_reply_mysql_migration_incomplete", 503)
            required = {
                "ops_email_template": {"template_id", "template_key", "locale", "version",
                                       "status", "placeholders_json", "content_hash"},
                "ops_email_reply_draft": {"reply_draft_id", "email_id", "template_id",
                                          "draft_version", "render_hash", "references_json",
                                          "attachment_manifest_json", "status"},
                "ops_email_reply_approval": {"approval_id", "reply_draft_id", "render_hash",
                                             "status", "idempotency_key"},
                "ops_email_delivery": {"source_type", "reply_draft_id", "references_json",
                                       "attachment_manifest_json"},
            }
            columns = self.connection.execute("""SELECT table_name,column_name
              FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name IN
              ('ops_email_template','ops_email_reply_draft','ops_email_reply_approval','ops_email_delivery')""").fetchall()
            actual: dict[str, set[str]] = {}
            for row in columns:
                actual.setdefault(row["table_name"], set()).add(row["column_name"])
            missing = sorted(f"{table}.{column}" for table, names in required.items()
                             for column in names - actual.get(table, set()))
            if missing:
                raise EmailReplyError(
                    "email_reply_mysql_migration_incomplete:" + ",".join(missing), 503)
            return
        path = Path(__file__).with_name("migrations") / "009_email_reply_templates.sqlite.sql"
        with self._lock:
            first_reply_migration = self.raw.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='ops_email_template'"
            ).fetchone() is None
            exists = self.raw.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='ops_email_delivery'").fetchone()
            if exists is None:
                from agent.business.email_delivery_repository import EmailDeliveryRepository
                EmailDeliveryRepository(self.raw).init_schema()
            self.raw.executescript(path.read_text(encoding="utf-8"))
            columns = {row[1] for row in self.raw.execute("PRAGMA table_info(ops_email_delivery)")}
            for name, definition in (
                ("source_type", "TEXT NOT NULL DEFAULT 'quote_legacy'"),
                ("reply_draft_id", "TEXT"),
                ("references_json", "TEXT NOT NULL DEFAULT '[]'"),
                ("attachment_manifest_json", "TEXT NOT NULL DEFAULT '[]'"),
            ):
                if name not in columns:
                    self.raw.execute(f"ALTER TABLE ops_email_delivery ADD COLUMN {name} {definition}")
            if first_reply_migration:
                self.raw.execute("""UPDATE ops_email_delivery SET status='stale',
                  last_error_code='email_legacy_migrated_no_resend',updated_at=?
                  WHERE source_type='quote_legacy' AND status IN ('pending','sending','retry_wait')""",
                  (_now(),))
            self.raw.commit()

    def idempotent(self, scope: str, key: str, payload: Any, action):
        payload_hash = _hash(payload)
        row = self.connection.execute("""SELECT * FROM ops_email_reply_idempotency
          WHERE scope=? AND idempotency_key=?""", (scope, key)).fetchone()
        if row is not None:
            row = dict(row)
            if row["payload_hash"] != payload_hash:
                raise EmailReplyError("email_reply_idempotency_conflict", 409)
            raw = row["response_json"]
            return json.loads(raw) if isinstance(raw, str) else raw
        result = action()
        with self.tx() as db:
            db.execute("""INSERT OR IGNORE INTO ops_email_reply_idempotency(scope,idempotency_key,
              payload_hash,response_json,created_at) VALUES(?,?,?,?,?)""",
              (scope, key, payload_hash, _json(result), _now()))
        return result

    @staticmethod
    def row(row) -> dict[str, Any] | None:
        if row is None: return None
        result = dict(row)
        for key, value in tuple(result.items()):
            if key.endswith("_json"):
                result[key[:-5]] = json.loads(value) if isinstance(value, str) else (value or [])
            if isinstance(value, datetime):
                result[key] = value.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")
        return result

    def list_templates(self) -> list[dict[str, Any]]:
        return [self.row(item) for item in self.connection.execute(
            "SELECT * FROM ops_email_template ORDER BY template_key,locale,version DESC").fetchall()]

    def get_template(self, template_id: str) -> dict[str, Any] | None:
        return self.row(self.connection.execute(
            "SELECT * FROM ops_email_template WHERE template_id=?", (template_id,)).fetchone())

    def published_exists(self, template_key: str = "quotation_reply", locale: str = "en") -> bool:
        return self.connection.execute("""SELECT template_id FROM ops_email_template
          WHERE template_key=? AND locale=? AND status='published' LIMIT 1""",
          (template_key, locale)).fetchone() is not None

    def create_template(self, payload: Mapping[str, Any], actor: str) -> dict[str, Any]:
        key = str(payload.get("template_key") or "").strip()
        locale = str(payload.get("locale") or "en").strip().lower()
        subject, body = str(payload.get("subject_template") or ""), str(payload.get("body_template") or "")
        placeholders = list(payload.get("placeholders") or [])
        self._validate_template(key, locale, subject, body, placeholders)
        now, template_id = _now(), str(uuid.uuid4())
        with self.tx() as db:
            row = db.execute("SELECT MAX(version) AS version FROM ops_email_template WHERE template_key=? AND locale=?",
                             (key, locale)).fetchone()
            version = int((row or {}).get("version") or 0) + 1 if isinstance(row, dict) else int(row[0] or 0) + 1
            content_hash = _hash({"subject": subject, "body": body, "placeholders": placeholders})
            db.execute("""INSERT INTO ops_email_template(template_id,template_key,locale,version,status,
              subject_template,body_template,placeholders_json,content_hash,created_by,created_at,updated_at)
              VALUES(?,?,?,?,'draft',?,?,?,?,?,?,?)""",
              (template_id, key, locale, version, subject, body, _json(placeholders), content_hash,
               actor, now, now))
        return self.get_template(template_id)

    @staticmethod
    def _validate_template(key: str, locale: str, subject: str, body: str,
                           placeholders: list[Mapping[str, Any]]) -> None:
        if not re.fullmatch(r"[a-z][a-z0-9_.-]{1,95}", key) or not re.fullmatch(r"[a-z]{2}(?:-[a-z0-9]+)?", locale):
            raise EmailReplyError("email_template_identity_invalid", 422)
        if not subject or len(subject) > 998 or not body or len(body) > 200_000:
            raise EmailReplyError("email_template_content_invalid", 422)
        definitions: dict[str, Mapping[str, Any]] = {}
        for item in placeholders:
            name = str(item.get("name") or "")
            if not re.fullmatch(r"[a-z][a-z0-9_]{0,63}", name) or name in definitions:
                raise EmailReplyError("email_template_placeholder_invalid", 422)
            if str(item.get("type") or "string") not in {"string", "integer", "decimal", "date", "currency", "lines"}:
                raise EmailReplyError("email_template_placeholder_invalid", 422)
            source = str(item.get("source") or "").strip()
            if not source or len(source) > 255:
                raise EmailReplyError("email_template_placeholder_source_required", 422)
            definitions[name] = item
        tokens = PLACEHOLDER_TOKEN_RE.findall(subject + "\n" + body)
        if "{{" in PLACEHOLDER_TOKEN_RE.sub("", subject + "\n" + body):
            raise EmailReplyError("email_template_placeholder_invalid", 422)
        if any(PLACEHOLDER_RE.fullmatch(token) is None for token in tokens):
            raise EmailReplyError("email_template_placeholder_invalid", 422)
        used = set(PLACEHOLDER_RE.findall(subject + "\n" + body))
        if used - set(definitions):
            raise EmailReplyError("email_template_placeholder_undefined", 422)

    def update_template(self, template_id: str, payload: Mapping[str, Any], expected_hash: str,
                        actor: str) -> dict[str, Any]:
        current = self.get_template(template_id)
        if not current: raise EmailReplyError("email_template_not_found", 404)
        if expected_hash != current["content_hash"]: raise EmailReplyError("email_template_version_conflict", 409)
        subject = str(payload.get("subject_template", current["subject_template"]))
        body = str(payload.get("body_template", current["body_template"]))
        placeholders = list(payload.get("placeholders", current.get("placeholders") or []))
        self._validate_template(current["template_key"], current["locale"], subject, body, placeholders)
        if current["status"] == "published":
            return self.create_template({
                "template_key": current["template_key"], "locale": current["locale"],
                "subject_template": subject, "body_template": body,
                "placeholders": placeholders,
            }, actor)
        if current["status"] != "draft":
            raise EmailReplyError("email_template_immutable", 409)
        now, content_hash = _now(), _hash({"subject": subject, "body": body, "placeholders": placeholders})
        with self.tx() as db:
            db.execute("""UPDATE ops_email_template SET subject_template=?,body_template=?,
              placeholders_json=?,content_hash=?,updated_at=? WHERE template_id=? AND status='draft'""",
              (subject, body, _json(placeholders), content_hash, now, template_id))
        return self.get_template(template_id)

    def set_template_status(self, template_id: str, status: str, expected_hash: str) -> dict[str, Any]:
        current = self.get_template(template_id)
        if not current: raise EmailReplyError("email_template_not_found", 404)
        if expected_hash != current["content_hash"]: raise EmailReplyError("email_template_version_conflict", 409)
        now = _now()
        with self.tx() as db:
            if status == "published":
                if current["status"] != "draft": raise EmailReplyError("email_template_state_invalid", 409)
                db.execute("""UPDATE ops_email_template SET status='retired',retired_at=?,updated_at=?
                  WHERE template_key=? AND locale=? AND status='published'""",
                  (now, now, current["template_key"], current["locale"]))
                db.execute("""UPDATE ops_email_reply_draft SET status='superseded',updated_at=?
                  WHERE template_id IN (SELECT template_id FROM ops_email_template WHERE
                  template_key=? AND locale=? AND status='retired')
                  AND status IN ('draft','waiting_review','approved')""",
                  (now, current["template_key"], current["locale"]))
                db.execute("""UPDATE ops_email_template SET status='published',published_at=?,updated_at=?
                  WHERE template_id=?""", (now, now, template_id))
            elif status == "retired":
                if current["status"] != "published": raise EmailReplyError("email_template_state_invalid", 409)
                db.execute("UPDATE ops_email_template SET status='retired',retired_at=?,updated_at=? WHERE template_id=?",
                           (now, now, template_id))
            else:
                raise EmailReplyError("email_template_state_invalid", 422)
        return self.get_template(template_id)

    def create_draft(self, payload: Mapping[str, Any], actor: str) -> dict[str, Any]:
        email_id = int(payload.get("email_id") or 0)
        template = self.get_template(str(payload.get("template_id") or ""))
        if not template or template["status"] != "published":
            raise EmailReplyError("email_published_template_required", 422)
        email = self.connection.execute("SELECT * FROM ops_inbound_email WHERE email_id=?", (email_id,)).fetchone()
        if email is None: raise EmailReplyError("email_inbound_not_found", 404)
        email = dict(email)
        envelope = json.loads(email.get("envelope_json") or "{}")
        reply_to = list(envelope.get("reply_to") or [])
        recipient = str(reply_to[0] if reply_to else email.get("from_address") or "").lower()
        if not EMAIL_RE.fullmatch(recipient): raise EmailReplyError("email_reply_recipient_invalid", 422)
        variables = dict(payload.get("variables") or {})
        variables.setdefault("original_subject", {"value": email.get("subject") or "", "source": "email.subject",
                                                   "authority_level": "customer_email"})
        variables.setdefault("customer_name", {"value": email.get("from_name") or "", "source": "email.from_name",
                                                "authority_level": "customer_email"})
        subject, body, snapshot, unresolved = self._render(template, variables)
        original_subject = str(email.get("subject") or "")
        if not subject.lower().startswith("re:"):
            subject = "Re: " + (original_subject or subject)
        message_id = str(email.get("internet_message_id") or "").strip()
        if not message_id: unresolved.append({"name": "internet_message_id", "reason": "missing"})
        references = list(envelope.get("references") or [])
        if message_id and message_id not in references: references.append(message_id)
        attachments = list(payload.get("attachments") or [])
        business_hash = _hash(payload.get("business_context") or {})
        render_hash = _hash({"template": template["content_hash"], "variables": snapshot,
                             "recipient": recipient, "subject": subject, "body": body,
                             "in_reply_to": message_id, "references": references,
                             "attachments": attachments, "business": business_hash})
        now, draft_id = _now(), str(uuid.uuid4())
        with self.tx() as db:
            row = db.execute("SELECT MAX(draft_version) AS version FROM ops_email_reply_draft WHERE email_id=?",
                             (email_id,)).fetchone()
            version = int((row or {}).get("version") or 0) + 1 if isinstance(row, dict) else int(row[0] or 0) + 1
            db.execute("UPDATE ops_email_reply_draft SET status='superseded',updated_at=? WHERE email_id=? AND status IN ('draft','waiting_review','approved')",
                       (now, email_id))
            db.execute("""INSERT INTO ops_email_reply_draft(reply_draft_id,email_id,template_id,
              template_version,draft_version,classification,intent_summary,variable_snapshot_json,
              unresolved_placeholders_json,recipient,recipient_source,subject_snapshot,body_snapshot,
              in_reply_to,references_json,attachment_manifest_json,business_context_hash,render_hash,
              status,created_by,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
              (draft_id, email_id, template["template_id"], template["version"], version,
               str(payload.get("classification") or "quotation_reply"),
               str(payload.get("intent_summary") or "")[:1000], _json(snapshot), _json(unresolved),
               recipient, "reply_to" if reply_to else "from", subject, body, message_id,
               _json(references), _json(attachments), business_hash, render_hash,
               "draft" if unresolved else "waiting_review", actor, now, now))
        return self.get_draft(draft_id)

    @staticmethod
    def _render(template: Mapping[str, Any], variables: Mapping[str, Any]):
        snapshot, unresolved = {}, []
        definitions = {item["name"]: item for item in template.get("placeholders") or []}
        for name, definition in definitions.items():
            raw = variables.get(name)
            item = dict(raw) if isinstance(raw, Mapping) else {"value": raw, "source": "request",
                                                               "authority_level": "unverified"}
            value, authority = item.get("value"), str(item.get("authority_level") or "unverified")
            if bool(definition.get("required", True)) and value in (None, ""):
                unresolved.append({"name": name, "reason": "missing"})
            elif str(item.get("status") or "confirmed") in {"conflict", "expired", "unconfirmed"}:
                unresolved.append({"name": name, "reason": str(item.get("status"))})
            elif value not in (None, "") and authority not in TRUSTED_AUTHORITIES:
                unresolved.append({"name": name, "reason": "unverified"})
            elif value not in (None, "") and not EmailReplyRepository._value_matches_type(
                    value, str(definition.get("type") or "string")):
                unresolved.append({"name": name, "reason": "invalid_type"})
            snapshot[name] = {"value": value, "source": str(item.get("source") or ""),
                              "authority_level": authority, "type": definition.get("type", "string")}
        def replace(match):
            value = snapshot.get(match.group(1), {}).get("value")
            if isinstance(value, list): return "\n".join(str(item) for item in value)
            return "" if value is None else str(value)
        return (PLACEHOLDER_RE.sub(replace, template["subject_template"]),
                PLACEHOLDER_RE.sub(replace, template["body_template"]), snapshot, unresolved)

    @staticmethod
    def _value_matches_type(value: Any, value_type: str) -> bool:
        if value_type == "integer":
            return isinstance(value, int) and not isinstance(value, bool)
        if value_type == "decimal":
            try:
                float(value)
                return not isinstance(value, bool)
            except (TypeError, ValueError):
                return False
        if value_type == "date":
            return bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(value)))
        if value_type == "currency":
            return bool(re.fullmatch(r"[A-Z]{3}\s+[-+]?[0-9][0-9,]*(?:\.\d{1,4})?", str(value)))
        if value_type == "lines":
            return isinstance(value, list) and all(isinstance(item, (str, int, float)) for item in value)
        return isinstance(value, (str, int, float)) and not isinstance(value, bool)

    def get_draft(self, draft_id: str) -> dict[str, Any] | None:
        return self.row(self.connection.execute(
            "SELECT * FROM ops_email_reply_draft WHERE reply_draft_id=?", (draft_id,)).fetchone())

    def list_drafts(self, email_id: int | None = None) -> list[dict[str, Any]]:
        sql, params = "SELECT * FROM ops_email_reply_draft", ()
        if email_id is not None: sql, params = sql + " WHERE email_id=?", (email_id,)
        return [self.row(row) for row in self.connection.execute(sql + " ORDER BY created_at DESC", params).fetchall()]

    def decide_draft(self, draft_id: str, *, approve: bool, reviewer: str, comment: str,
                     idempotency_key: str) -> dict[str, Any]:
        draft = self.get_draft(draft_id)
        if not draft: raise EmailReplyError("email_reply_draft_not_found", 404)
        if draft["status"] not in {"waiting_review", "approved"}: raise EmailReplyError("email_reply_draft_not_reviewable", 409)
        if approve and draft.get("unresolved_placeholders"): raise EmailReplyError("email_reply_placeholders_unresolved", 422)
        existing = self.connection.execute("SELECT * FROM ops_email_reply_approval WHERE idempotency_key=?",
                                           (idempotency_key,)).fetchone()
        if existing: return self.row(existing)
        now, approval_id, status = _now(), str(uuid.uuid4()), "approved" if approve else "rejected"
        with self.tx() as db:
            db.execute("""INSERT INTO ops_email_reply_approval(approval_id,reply_draft_id,draft_version,
              render_hash,status,reviewer,comment,idempotency_key,created_at,decided_at)
              VALUES(?,?,?,?,?,?,?,?,?,?)""",
              (approval_id, draft_id, draft["draft_version"], draft["render_hash"], status,
               reviewer, comment[:1000], idempotency_key, now, now))
            db.execute("UPDATE ops_email_reply_draft SET status=?,updated_at=? WHERE reply_draft_id=?",
                       (status, now, draft_id))
        return self.row(self.connection.execute(
            "SELECT * FROM ops_email_reply_approval WHERE approval_id=?", (approval_id,)).fetchone())

    def queue_draft(self, draft_id: str, account_id: str, actor: str) -> dict[str, Any]:
        draft = self.get_draft(draft_id)
        if not draft or draft["status"] != "approved": raise EmailReplyError("email_reply_not_approved", 409)
        approval = self.connection.execute("""SELECT * FROM ops_email_reply_approval WHERE
          reply_draft_id=? AND status='approved' AND render_hash=? ORDER BY decided_at DESC LIMIT 1""",
          (draft_id, draft["render_hash"])).fetchone()
        if approval is None: raise EmailReplyError("email_reply_approval_stale", 409)
        template = self.get_template(draft["template_id"])
        if not template or template["status"] != "published" or int(template["version"]) != int(draft["template_version"]):
            raise EmailReplyError("email_reply_template_stale", 409)
        account = self.connection.execute("SELECT * FROM ops_email_account WHERE account_id=? AND deleted_at IS NULL",
                                          (account_id,)).fetchone()
        if account is None: raise EmailReplyError("email_account_not_found", 404)
        account = dict(account)
        allowed = account.get("allowed_recipients_json") or []
        allowed = json.loads(allowed) if isinstance(allowed, str) else list(allowed)
        if not account.get("outbound_enabled") or account.get("status") != "healthy":
            raise EmailReplyError("email_outbound_account_disabled", 422)
        if draft["recipient"].lower() not in {str(item).lower() for item in allowed}:
            raise EmailReplyError("email_recipient_not_allowed", 422)
        now = _now()
        idem = _hash({"draft": draft_id, "version": draft["draft_version"],
                      "render": draft["render_hash"], "account": account_id})
        delivery_id, message_id = str(uuid.uuid4()), f"<nanoclaw.reply.{idem[:32]}@outbox.local>"
        snapshot_hash = _hash(draft["subject_snapshot"] + "\n" + draft["body_snapshot"])
        with self.tx() as db:
            quote_placeholder = None if self.mysql else 0
            db.execute("""INSERT OR IGNORE INTO ops_email_delivery(delivery_id,idempotency_key,account_id,
              quote_id,quote_version,approval_key,recipient,subject_snapshot,body_snapshot,content_hash,
              snapshot_hash,status,attempt_count,max_attempts,smtp_message_id,in_reply_to,created_by,
              created_at,updated_at,source_type,reply_draft_id,references_json,attachment_manifest_json)
              VALUES(?,?,?,?,?,?,?,?,?,?,?,'pending',0,5,?,?,?,?,?,'email_reply',?,?,?)""",
              (delivery_id, idem, account_id, quote_placeholder, quote_placeholder, quote_placeholder,
               draft["recipient"], draft["subject_snapshot"], draft["body_snapshot"], draft["render_hash"],
               snapshot_hash, message_id, draft["in_reply_to"], actor, now, now, draft_id,
               _json(draft.get("references") or []), _json(draft.get("attachment_manifest") or [])))
            row = db.execute("SELECT * FROM ops_email_delivery WHERE idempotency_key=?", (idem,)).fetchone()
            db.execute("UPDATE ops_email_reply_draft SET status='queued',updated_at=? WHERE reply_draft_id=?",
                       (now, draft_id))
        return self.row(row)


class EmailReplyService:
    def __init__(self, repository: EmailReplyRepository): self.repository = repository
    def templates(self): return self.repository.list_templates()
    def published_exists(self): return self.repository.published_exists()


def create_default_email_reply_service() -> EmailReplyService:
    config = load_business_config()
    return EmailReplyService(EmailReplyRepository(mysql=config.database_backend == "mysql"))
