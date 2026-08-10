from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote

import uvicorn
from fastapi import FastAPI, Header, HTTPException, Request, Response, WebSocket
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles


def now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class State:
    def __init__(self) -> None:
        conversation_id = str(uuid.uuid4())
        self.conversations = [self.item(conversation_id, "Playwright seeded conversation")]
        self.messages = {
            conversation_id: [
                {"role": "assistant", "content": "Seeded assistant message", "timestamp": now()}
            ]
        }
        self.seen: dict[str, dict[str, str]] = {}
        self.knowledge = [self.knowledge_item("knowledge-seed", "product-guide.pdf")]
        self.tasks = [self.task_item("task-seed", conversation_id, "Seeded trade task")]
        self.task_events = {"task-seed": [{"event_id": "event-1", "task_id": "task-seed", "sequence": 1, "type": "task.created", "status": "running", "occurred_at": now()}]}
        self.archived_conversations = [{"kind": "conversation", "id": "archived-conversation", "title": "Archived RFQ conversation", "status": "archived", "archived_at": now(), "related_task_count": 0, "can_purge": True, "etag": '"conversation-archived-conversation-2"'}]
        self.archived_tasks = [{"kind": "task", "id": "archived-task", "title": "Archived quote task", "status": "failed", "archived_at": now(), "related_task_count": 0, "can_purge": True, "etag": '"task-archived-task-3"'}]
        self.email_accounts = [{"account_id": "mailbox-1", "provider": "netease_163", "address": "sales@example.test", "display_name": "Sales mailbox", "status": "healthy", "allowed_recipients": ["buyer@example.test"], "credential_configured": True}]
        self.email_inbound = [{"email_id": 17, "subject": "RFQ for control boards", "sender_masked": "b***@example.test", "status": "needs_review", "missing_count": 0}]
        self.email_sendable = [{"approval_key": 21, "email_id": 17, "subject": "Quotation for control boards", "work_status": "pending_approval", "total_usd": 1250, "recipient": "buyer@example.test"}]
        self.email_deliveries = []
        self.email_templates = [{"template_id": "template-1", "template_key": "quotation", "locale": "en", "subject_template": "Quotation {{quote_id}}", "body_template": "Please find the quotation attached.", "status": "draft", "content_hash": "template-hash-1"}]
        self.email_drafts = [{"draft_id": "draft-1", "email_id": 17, "subject": "Re: RFQ for control boards", "body": "Thank you for your request.", "status": "pending_review"}]
        self.customer_accounts: dict[str, dict] = {}
        self.customer_sessions: dict[str, str] = {}
        self.customer_conversations: dict[str, list[dict]] = {}
        self.customer_messages: dict[str, list[dict]] = {}
        self.customer_tasks: dict[str, list[dict]] = {}

    @staticmethod
    def knowledge_item(document_id: str, name: str) -> dict:
        return {
            "document_id": document_id, "original_name": name, "content_type": "application/pdf",
            "classification": "internal", "status": "review_required", "parse_status": "ready",
            "chunk_status": "ready", "index_status": "pending", "last_error_code": None,
            "pages": 2, "text_chars": 3200, "size_bytes": 4096, "parent_count": 2,
            "child_count": 4, "indexed_count": 0, "image_count": 1, "ocr_image_count": 1,
            "ocr_no_text_count": 0, "needs_ocr": False, "review_type": "ocr_low_confidence",
            "review_approval_eligible": True, "parse_warnings": ["ocr_low_confidence"],
        }

    @staticmethod
    def task_item(task_id: str, conversation_id: str | None, title: str) -> dict:
        return {"task_id": task_id, "conversation_id": conversation_id, "title": title, "template_id": "foreign_trade_full", "status": "running", "current_step_key": "source_ingestion", "active_plan_version": 1, "last_sequence": 1, "version": 1, "etag": f'"task-{task_id}-1"', "created_at": now(), "updated_at": now(), "steps": [{"step_key": "source_ingestion", "ordinal": 1, "status": "running", "label_key": "source_ingestion"}, {"step_key": "content_parsing", "ordinal": 2, "status": "pending", "label_key": "content_parsing"}], "checkpoints": [], "artifacts": [], "human_actions": [{"action_id": f"action-{task_id}", "step_key": "source_ingestion", "status": "pending", "prompt_key": "confirm_source", "audience": "workspace", "payload": {}}]}

    @staticmethod
    def item(conversation_id: str, title: str) -> dict:
        timestamp = now()
        return {
            "conversation_id": conversation_id,
            "owner_id": "local",
            "title": title,
            "channel": "web",
            "created_at": timestamp,
            "updated_at": timestamp,
            "deleted_at": None,
            "version": 1,
            "etag": f'"conversation-{conversation_id}-1"',
        }

    def get(self, conversation_id: str) -> dict:
        for item in self.conversations:
            if item["conversation_id"] == conversation_id:
                return item
        raise HTTPException(404, "conversation_not_found")

    @staticmethod
    def workflow(conversation_id: str) -> dict:
        return {
            "run_id": str(uuid.uuid5(uuid.NAMESPACE_URL, conversation_id)),
            "conversation_id": conversation_id,
            "owner_id": "local",
            "workflow_type": "foreign_trade_quote",
            "status": "running",
            "current_node": "search_product",
            "completed_nodes": ["extract_rfq"],
            "waiting_reason": None,
            "last_error_code": None,
            "created_at": now(),
            "updated_at": now(),
            "last_sequence": 1,
            "version": 1,
        }


def create_app(dist: Path) -> FastAPI:
    app = FastAPI(title="NanoClaw Vue Playwright Fixture")
    state = State()
    app.mount("/vue-static", StaticFiles(directory=dist), name="vue-static")

    @app.post("/__test/reset", status_code=204)
    async def reset_state():
        nonlocal state
        state = State()

    @app.get("/api/knowledge/documents")
    async def knowledge_list(search: str = "", offset: int = 0, limit: int = 100, include_deleted: bool = False):
        items = [item for item in state.knowledge if include_deleted or item["status"] != "revoked"]
        if search:
            items = [item for item in items if search.casefold() in item["original_name"].casefold()]
        visible = items[offset:offset + limit]
        return {"items": visible, "total": len(items), "offset": offset, "limit": limit, "summary": {
            "total_documents": len(items), "indexed_count": sum(i["index_status"] == "indexed" for i in items),
            "index_error_count": 0, "parse_error_count": 0,
        }}

    @app.post("/api/knowledge/import", status_code=202)
    async def knowledge_import(request: Request):
        name = unquote(request.headers.get("x-file-name") or "")
        if not name: raise HTTPException(400, "missing_file_name")
        if not await request.body(): raise HTTPException(400, "empty_file")
        item = State.knowledge_item(str(uuid.uuid4()), name)
        item.update({"content_type": request.headers.get("content-type", "application/octet-stream"),
                     "classification": request.headers.get("x-knowledge-classification", "internal")})
        state.knowledge.insert(0, item)
        return item

    def knowledge_get(document_id: str) -> dict:
        item = next((row for row in state.knowledge if row["document_id"] == document_id), None)
        if not item: raise HTTPException(404, "knowledge_document_not_found")
        return item

    @app.get("/api/knowledge/documents/{document_id}")
    async def knowledge_detail(document_id: str): return knowledge_get(document_id)

    @app.get("/api/knowledge/documents/{document_id}/chunks-preview")
    async def knowledge_chunks(document_id: str, limit: int = 12):
        knowledge_get(document_id)
        chunks = [{"text": "Product specifications and delivery terms", "block_type": "paragraph", "page_start": 1, "page_end": 1, "section_path": ["Products"]}]
        return {"parents": chunks[:limit], "children": chunks[:limit], "parent_count": 1, "child_count": 1}

    @app.get("/api/knowledge/documents/{document_id}/images")
    async def knowledge_images(document_id: str, limit: int = 100):
        knowledge_get(document_id)
        items = [{"image_id": "image-1", "image_index": 1, "source_kind": "page", "page_number": 1,
                  "ocr_status": "recognized", "ocr_text": "SKU-100", "ocr_confidence": 0.72}]
        return {"items": items[:limit], "image_count": 1, "ocr_image_count": 1}

    @app.patch("/api/knowledge/documents/{document_id}/classification")
    async def knowledge_classification(document_id: str, request: Request):
        item = knowledge_get(document_id); value = (await request.json()).get("classification")
        if value not in {"internal", "public"}: raise HTTPException(400, "knowledge_classification_invalid")
        item["classification"] = value; return item

    @app.post("/api/knowledge/documents/{document_id}/approve-review")
    async def knowledge_approve(document_id: str):
        item = knowledge_get(document_id); item.update({"status": "published", "index_status": "indexed", "indexed_count": 4, "review_approval_eligible": False}); return item

    @app.post("/api/knowledge/documents/{document_id}/retry-index")
    async def knowledge_retry(document_id: str): return knowledge_get(document_id)

    @app.delete("/api/knowledge/documents/{document_id}")
    async def knowledge_delete(document_id: str):
        item = knowledge_get(document_id); item["status"] = "revoked"; return item

    @app.get("/api/tasks")
    async def task_list(conversation_id: str | None = None, limit: int = 100):
        items = [item for item in state.tasks if not conversation_id or item["conversation_id"] == conversation_id]
        return {"items": items[:limit]}

    @app.get("/api/tasks/templates")
    async def task_templates(): return {"modes": ["full", "organize", "monitor"]}

    @app.post("/api/tasks/preflight")
    async def task_preflight(request: Request):
        body = await request.json(); mode = body.get("mode"); ready = bool(body.get("monitor_targets") if mode == "monitor" else body.get("sources"))
        return {"start_allowed": ready, "blockers": [] if ready else [{"code": "task_sources_required", "fix_action": "select_sources"}], "warnings": []}

    @app.post("/api/tasks", status_code=201)
    async def task_create(request: Request, idempotency_key: str | None = Header(None)):
        if not idempotency_key: raise HTTPException(400, "task_idempotency_key_required")
        body = await request.json(); task_id = str(uuid.uuid4()); item = State.task_item(task_id, body.get("conversation_id"), body.get("title") or "New task")
        state.tasks.insert(0, item); state.task_events[task_id] = [{"event_id": str(uuid.uuid4()), "task_id": task_id, "sequence": 1, "type": "task.created", "status": "running", "occurred_at": now()}]; return item

    def task_get(task_id: str) -> dict:
        item = next((row for row in state.tasks if row["task_id"] == task_id), None)
        if not item: raise HTTPException(404, "task_not_found")
        return item

    @app.get("/api/tasks/{task_id}")
    async def task_detail(task_id: str, response: Response):
        item = task_get(task_id); response.headers["ETag"] = item["etag"]; return item

    @app.get("/api/tasks/{task_id}/events")
    async def task_event_list(task_id: str, after_sequence: int = 0): return {"items": [event for event in state.task_events.get(task_id, []) if event["sequence"] > after_sequence]}

    @app.post("/api/tasks/{task_id}/commands/{command}")
    async def task_command(task_id: str, command: str, if_match: str | None = Header(None), idempotency_key: str | None = Header(None)):
        item = task_get(task_id)
        if not idempotency_key: raise HTTPException(400, "task_idempotency_key_required")
        if if_match != item["etag"]: raise HTTPException(412, "task_version_conflict")
        item["status"] = {"pause": "paused", "resume": "running", "retry": "running"}.get(command, item["status"]); item["version"] += 1; item["etag"] = f'"task-{task_id}-{item["version"]}"'; item["last_sequence"] += 1
        state.task_events.setdefault(task_id, []).append({"event_id": str(uuid.uuid4()), "task_id": task_id, "sequence": item["last_sequence"], "type": f"task.{command}", "status": item["status"], "occurred_at": now()}); return item

    @app.post("/api/tasks/{task_id}/actions/{action_id}/decision")
    async def task_decision(task_id: str, action_id: str, request: Request, idempotency_key: str | None = Header(None)):
        if not idempotency_key: raise HTTPException(400, "task_idempotency_key_required")
        item = task_get(task_id); action = next((a for a in item["human_actions"] if a["action_id"] == action_id), None)
        if not action: raise HTTPException(404, "task_action_not_found")
        action["status"] = "resolved"; return item

    @app.get("/api/email/providers")
    async def email_providers():
        return {"contract_version": 1, "providers": [{"provider": "netease_163", "label": "NetEase 163", "address_domains": ["163.com"], "imap": {"host": "imap.163.com", "port": 993}}]}

    @app.get("/api/email/accounts")
    async def email_accounts(): return {"items": state.email_accounts}

    @app.post("/api/email/accounts", status_code=201)
    async def email_account_create(request: Request):
        body = await request.json(); body.pop("auth_code", None); item = {**body, "account_id": str(uuid.uuid4()), "status": "disabled", "credential_configured": True}; state.email_accounts.append(item); return item

    @app.patch("/api/email/accounts/{account_id}")
    async def email_account_update(account_id: str, request: Request):
        item = next(i for i in state.email_accounts if i["account_id"] == account_id); body = await request.json(); body.pop("auth_code", None); item.update(body); return item

    @app.post("/api/email/accounts/{account_id}/{action}")
    async def email_account_action(account_id: str, action: str):
        item = next(i for i in state.email_accounts if i["account_id"] == account_id); item["status"] = {"enable": "validating", "disable": "disabled", "test": "healthy"}.get(action, item["status"]); return item

    @app.get("/api/email/inbound")
    async def email_inbound(): return {"items": state.email_inbound, "next_cursor": None}

    @app.get("/api/email/inbound/{email_id}")
    async def email_inbound_detail(email_id: int, response: Response):
        response.headers["ETag"] = f'"email-{email_id}-review-0"'; return {**next(i for i in state.email_inbound if i["email_id"] == email_id), "text_body": "Please quote 50 control boards. <script>alert(1)</script>", "attachments": [{"filename": "spec.pdf", "content_type": "application/pdf"}], "agent_check": {"status": "ready_for_business_confirmation", "pending_fields": []}}

    @app.post("/api/email/inbound/{email_id}/review-preview")
    async def email_inbound_preview(email_id: int, request: Request):
        body = await request.json(); return {"email_id": email_id, "confirmable": bool(body), "missing_fields": [], "preview": body}

    @app.post("/api/email/inbound/{email_id}/confirm")
    async def email_inbound_confirm(email_id: int, request: Request, if_match: str | None = Header(None), idempotency_key: str | None = Header(None)):
        if if_match != f'"email-{email_id}-review-0"': raise HTTPException(412, "email_review_version_conflict")
        if not idempotency_key: raise HTTPException(400, "email_review_idempotency_key_required")
        await request.json(); state.email_inbound = [i for i in state.email_inbound if i["email_id"] != email_id]; return {"email_id": email_id, "status": "confirmed"}

    @app.get("/api/email/sendable-quotes")
    async def email_sendable(): return {"items": state.email_sendable}

    @app.post("/api/email/approvals/{approval_key}/decision")
    async def email_approval(approval_key: int, request: Request):
        body = await request.json(); item = next(i for i in state.email_sendable if i["approval_key"] == approval_key); item["work_status"] = "approved" if body.get("action") == "approve" else "rejected"; return item

    @app.get("/api/email/deliveries")
    async def email_deliveries(): return {"items": state.email_deliveries}

    @app.post("/api/email/deliveries")
    async def email_delivery_create(request: Request):
        body = await request.json()
        if body.get("operator_confirmed") is not True: raise HTTPException(400, "email_delivery_confirmation_required")
        item = {**body, "delivery_id": str(uuid.uuid4()), "status": "pending", "recipient_masked": "b***@example.test"}; state.email_deliveries.insert(0, item); return item

    @app.post("/api/email/deliveries/{delivery_id}/retry")
    async def email_delivery_retry(delivery_id: str):
        item = next(i for i in state.email_deliveries if i["delivery_id"] == delivery_id); item["status"] = "pending"; return item

    @app.get("/api/email/templates")
    async def email_templates(): return {"items": state.email_templates}

    @app.post("/api/email/templates", status_code=201)
    async def email_template_create(request: Request, idempotency_key: str | None = Header(None)):
        if not idempotency_key: raise HTTPException(400, "email_reply_idempotency_key_required")
        item = {**await request.json(), "template_id": str(uuid.uuid4()), "status": "draft", "content_hash": str(uuid.uuid4())}; state.email_templates.append(item); return item

    @app.patch("/api/email/templates/{template_id}")
    async def email_template_update(template_id: str, request: Request, if_match: str | None = Header(None), idempotency_key: str | None = Header(None)):
        item = next(i for i in state.email_templates if i["template_id"] == template_id)
        if if_match != item["content_hash"]: raise HTTPException(412, "email_template_version_conflict")
        if not idempotency_key: raise HTTPException(400, "email_reply_idempotency_key_required")
        item.update(await request.json()); item["content_hash"] = str(uuid.uuid4()); return item

    @app.post("/api/email/templates/{template_id}/{action}")
    async def email_template_action(template_id: str, action: str, if_match: str | None = Header(None), idempotency_key: str | None = Header(None)):
        item = next(i for i in state.email_templates if i["template_id"] == template_id)
        if if_match != item["content_hash"]: raise HTTPException(412, "email_template_version_conflict")
        if not idempotency_key: raise HTTPException(400, "email_reply_idempotency_key_required")
        item["status"] = "published" if action == "publish" else "retired"; item["content_hash"] = str(uuid.uuid4()); return item

    @app.get("/api/email/reply-drafts")
    async def email_drafts(): return {"items": state.email_drafts}

    @app.post("/api/email/reply-drafts", status_code=201)
    async def email_draft_create(request: Request, idempotency_key: str | None = Header(None)):
        if not idempotency_key: raise HTTPException(400, "email_reply_idempotency_key_required")
        item = {**await request.json(), "draft_id": str(uuid.uuid4()), "subject": "Generated reply", "body": "Generated plain text reply", "status": "pending_review"}; state.email_drafts.append(item); return item

    @app.post("/api/email/reply-drafts/{draft_id}/decision")
    async def email_draft_decision(draft_id: str, request: Request, idempotency_key: str | None = Header(None)):
        if not idempotency_key: raise HTTPException(400, "email_reply_idempotency_key_required")
        item = next(i for i in state.email_drafts if i["draft_id"] == draft_id); item["status"] = "approved" if (await request.json())["decision"] == "approve" else "rejected"; return item

    @app.post("/api/email/reply-drafts/{draft_id}/queue")
    async def email_draft_queue(draft_id: str, request: Request, idempotency_key: str | None = Header(None)):
        if not idempotency_key: raise HTTPException(400, "email_reply_idempotency_key_required")
        await request.json(); item = next(i for i in state.email_drafts if i["draft_id"] == draft_id); item["status"] = "queued"; return item

    def customer_account(request: Request) -> str:
        token = request.cookies.get("nanoclaw_customer_session", "")
        account_id = state.customer_sessions.get(token)
        if not account_id:
            raise HTTPException(401, "customer_auth_required")
        return account_id

    def customer_csrf(request: Request) -> None:
        if request.headers.get("x-csrf-token") != request.cookies.get("nanoclaw_customer_csrf"):
            raise HTTPException(403, "customer_csrf_invalid")

    @app.get("/customer")
    async def customer_page(): return FileResponse(dist / "customer.html", media_type="text/html")

    @app.get("/official")
    async def official_page(): return FileResponse(dist / "marketing.html", media_type="text/html")

    @app.get("/product")
    async def product_page(): return FileResponse(dist / "marketing.html", media_type="text/html")

    @app.get("/api/public/config")
    async def customer_public_config(): return {"sales_email": "sales@example.test"}

    @app.get("/api/customer/auth/session")
    async def customer_session(request: Request, response: Response):
        csrf = request.cookies.get("nanoclaw_customer_csrf") or str(uuid.uuid4())
        response.set_cookie("nanoclaw_customer_csrf", csrf)
        account_id = state.customer_sessions.get(request.cookies.get("nanoclaw_customer_session", ""))
        account = next((item for item in state.customer_accounts.values() if item["account_id"] == account_id), None)
        return {"authenticated": bool(account), **({"account_id": account_id, "preferred_locale": account["locale"]} if account else {})}

    @app.post("/api/customer/auth/register", status_code=201)
    async def customer_register(request: Request):
        customer_csrf(request); body = await request.json(); email = str(body["email"]).casefold()
        if email in state.customer_accounts: raise HTTPException(409, "customer_identity_conflict")
        state.customer_accounts[email] = {"account_id": str(uuid.uuid4()), "password": body["password"], "locale": body.get("locale", "en")}
        return {"account_id": state.customer_accounts[email]["account_id"], "preferred_locale": state.customer_accounts[email]["locale"]}

    @app.post("/api/customer/auth/login")
    async def customer_login(request: Request, response: Response):
        customer_csrf(request); body = await request.json(); account = state.customer_accounts.get(str(body["email"]).casefold())
        if not account or account["password"] != body["password"]: raise HTTPException(401, "customer_auth_failed")
        token = str(uuid.uuid4()); state.customer_sessions[token] = account["account_id"]; response.set_cookie("nanoclaw_customer_session", token, httponly=False); response.set_cookie("nanoclaw_customer_csrf", str(uuid.uuid4()))
        return {"authenticated": True, "account_id": account["account_id"], "preferred_locale": account["locale"]}

    @app.post("/api/customer/auth/logout", status_code=204)
    async def customer_logout(request: Request, response: Response):
        customer_csrf(request); state.customer_sessions.pop(request.cookies.get("nanoclaw_customer_session", ""), None); response.delete_cookie("nanoclaw_customer_session"); return Response(status_code=204, headers=response.headers)

    @app.get("/api/customer/conversations")
    async def customer_conversations(request: Request): return {"items": state.customer_conversations.get(customer_account(request), []), "next_cursor": None}

    @app.post("/api/customer/conversations", status_code=201)
    async def customer_conversation_create(request: Request):
        customer_csrf(request); account = customer_account(request); body = await request.json(); item = {"conversation_id": str(uuid.uuid4()), "title": body.get("title", "New inquiry"), "version": 1, "status": "active", "updated_at": now()}; state.customer_conversations.setdefault(account, []).insert(0, item); state.customer_messages[item["conversation_id"]] = []; state.customer_tasks[item["conversation_id"]] = [{"task_id": "customer-task-" + item["conversation_id"][:8], "conversation_id": item["conversation_id"], "title": "Customer RFQ", "status": "running", "etag": '"customer-task-1"', "active_plan_version": 1, "steps": [{"step_key":"inquiry_structuring","status":"running","ordinal":1}], "human_actions": [], "artifacts": []}]; return item

    @app.get("/api/customer/conversations/{conversation_id}/messages")
    async def customer_messages(conversation_id: str, request: Request): customer_account(request); return {"items": state.customer_messages.get(conversation_id, []), "next_cursor": None}

    @app.delete("/api/customer/conversations/{conversation_id}", status_code=202)
    async def customer_conversation_delete(conversation_id: str, request: Request):
        customer_csrf(request); account=customer_account(request)
        if not request.headers.get("idempotency-key"): raise HTTPException(400, "customer_idempotency_key_required")
        state.customer_conversations[account]=[item for item in state.customer_conversations.get(account,[]) if item["conversation_id"]!=conversation_id]; return {"status":"queued"}

    @app.get("/api/customer/tasks")
    async def customer_tasks(request: Request, conversation_id: str): customer_account(request); return {"items": state.customer_tasks.get(conversation_id, [])}

    @app.get("/api/customer/tasks/{task_id}")
    async def customer_task(task_id: str, request: Request, response: Response):
        customer_account(request)
        for items in state.customer_tasks.values():
            for item in items:
                if item["task_id"] == task_id: response.headers["ETag"] = item["etag"]; return item
        raise HTTPException(404, "customer_resource_not_found")

    @app.post("/api/customer/tasks/{task_id}/commands/{command}")
    async def customer_task_command(task_id: str, command: str, request: Request, if_match: str | None = Header(None), idempotency_key: str | None = Header(None)):
        customer_csrf(request); customer_account(request)
        if not idempotency_key: raise HTTPException(400, "task_idempotency_key_required")
        for items in state.customer_tasks.values():
            for item in items:
                if item["task_id"] == task_id:
                    if if_match != item["etag"]: raise HTTPException(412, "task_version_conflict")
                    item["status"] = {"pause":"paused","resume":"running","retry":"running"}.get(command,item["status"]); return item
        raise HTTPException(404, "customer_resource_not_found")

    @app.get("/api/archive")
    async def archive_list(kind: str | None = None, search: str = "", offset: int = 0, limit: int = 20):
        result = {"offset": offset, "limit": limit}
        if kind in {None, "conversation"}:
            items = [i for i in state.archived_conversations if search.casefold() in i["title"].casefold()]
            result["conversations"] = {"items": items[offset:offset + limit], "total": len(items)}
        if kind in {None, "task"}:
            items = [i for i in state.archived_tasks if search.casefold() in i["title"].casefold()]
            result["tasks"] = {"items": items[offset:offset + limit], "total": len(items)}
        return result

    def archived(kind: str, object_id: str) -> dict:
        items = state.archived_conversations if kind == "conversations" else state.archived_tasks
        item = next((i for i in items if i["id"] == object_id), None)
        if not item: raise HTTPException(404, {"code": "archive_not_found"})
        return item

    @app.get("/api/archive/{kind}/{object_id}/impact")
    async def archive_impact(kind: str, object_id: str):
        item = archived(kind, object_id); return {**item, "message_count": 3 if kind == "conversations" else 0, "subrecord_count": 2 if kind == "tasks" else 0, "file_count": 1, "monitor_references": []}

    @app.post("/api/conversations/{conversation_id}/restore")
    async def archive_restore_conversation(conversation_id: str, if_match: str | None = Header(None), idempotency_key: str | None = Header(None)):
        item = archived("conversations", conversation_id)
        if not idempotency_key: raise HTTPException(400, {"code": "archive_idempotency_key_required"})
        if if_match != item["etag"]: raise HTTPException(412, {"code": "archive_version_conflict"})
        state.archived_conversations.remove(item); return item

    @app.post("/api/tasks/{task_id}/restore")
    async def archive_restore_task(task_id: str, if_match: str | None = Header(None), idempotency_key: str | None = Header(None)):
        item = archived("tasks", task_id)
        if not idempotency_key: raise HTTPException(400, {"code": "archive_idempotency_key_required"})
        if if_match != item["etag"]: raise HTTPException(412, {"code": "archive_version_conflict"})
        state.archived_tasks.remove(item); return item

    @app.post("/api/archive/{kind}/{object_id}/purge")
    async def archive_purge(kind: str, object_id: str, request: Request, if_match: str | None = Header(None), idempotency_key: str | None = Header(None)):
        item = archived(kind, object_id); body = await request.json()
        if body.get("confirmed") is not True: raise HTTPException(409, {"code": "archive_confirmation_required"})
        if not idempotency_key: raise HTTPException(400, {"code": "archive_idempotency_key_required"})
        if if_match != item["etag"]: raise HTTPException(412, {"code": "archive_version_conflict"})
        (state.archived_conversations if kind == "conversations" else state.archived_tasks).remove(item); return {"purged": True, "kind": kind}

    @app.get("/workspace-vue")
    async def workspace_vue():
        return FileResponse(dist / "workspace.html", media_type="text/html")

    @app.get("/workspace")
    async def workspace_page():
        return FileResponse(dist / "workspace.html", media_type="text/html")

    @app.get("/api/conversations")
    async def list_conversations(limit: int = 100):
        items = state.conversations[:limit]
        return {"items": items, "total": len(state.conversations), "offset": 0, "limit": limit}

    @app.post("/api/conversations", status_code=201)
    async def create_conversation(request: Request):
        body = await request.json()
        conversation_id = str(uuid.uuid4())
        item = state.item(conversation_id, str(body.get("title") or "New conversation"))
        state.conversations.insert(0, item)
        state.messages[conversation_id] = []
        return item

    @app.get("/api/conversations/{conversation_id}/messages")
    async def list_messages(conversation_id: str, limit: int = 500):
        state.get(conversation_id)
        items = state.messages.get(conversation_id, [])[:limit]
        return {"items": items, "total": len(items), "offset": 0, "limit": limit}

    @app.get("/api/conversations/{conversation_id}/workflow-runs")
    async def workflow_runs(conversation_id: str):
        state.get(conversation_id)
        return {"items": [state.workflow(conversation_id)]}

    @app.post("/api/conversations/{conversation_id}/archive")
    async def archive_conversation(
        conversation_id: str,
        idempotency_key: str | None = Header(None),
        if_match: str | None = Header(None),
    ):
        item = state.get(conversation_id)
        if not idempotency_key:
            raise HTTPException(400, "archive_idempotency_key_required")
        if if_match != item["etag"]:
            raise HTTPException(412, "conversation_version_conflict")
        state.conversations = [row for row in state.conversations if row["conversation_id"] != conversation_id]
        return {**item, "deleted_at": now()}

    @app.post("/api/files/read")
    async def read_file(request: Request):
        file_name = request.headers.get("x-file-name")
        if not file_name:
            raise HTTPException(400, "missing_file_name")
        payload = await request.body()
        if len(payload) > 512 * 1024:
            raise HTTPException(413, "file_too_large")
        try:
            content = payload.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise HTTPException(400, "file_must_be_utf8") from exc
        if not content.strip():
            raise HTTPException(400, "empty_file")
        return {
            "name": unquote(file_name),
            "content": content,
            "content_type": "text/plain",
            "size": len(payload),
        }

    @app.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket):
        await websocket.accept()
        bound: str | None = None
        while True:
            try:
                payload = json.loads(await websocket.receive_text())
            except Exception:
                return
            if payload.get("type") == "conversation.bind":
                if payload.get("protocol_version") != 2:
                    await websocket.send_json({"type": "error", "protocol_version": 2, "code": "unsupported_protocol"})
                    continue
                bound = str(payload.get("conversation_id") or "")
                try:
                    state.get(bound)
                except HTTPException:
                    await websocket.send_json({"type": "error", "protocol_version": 2, "code": "conversation_not_found"})
                    continue
                await websocket.send_json({"type": "conversation.bound", "protocol_version": 2, "conversation_id": bound})
                await websocket.send_json({"type": "workflow.snapshot", "protocol_version": 2, "conversation_id": bound, "runs": [state.workflow(bound)]})
                await websocket.send_json({"type": "task.snapshot", "protocol_version": 2, "conversation_id": bound, "tasks": [item for item in state.tasks if item["conversation_id"] == bound]})
                continue
            customer_conversation = str(payload.get("conversation_id") or "")
            if payload.get("type") == "chat.message" and customer_conversation in state.customer_messages:
                request_id = str(payload.get("request_id") or "")
                content = str(payload.get("content") or "")
                digest = hashlib.sha256(content.strip().encode()).hexdigest()
                previous = state.seen.setdefault("customer:" + customer_conversation, {}).get(request_id)
                if previous:
                    event = {"type": "chat.duplicate" if previous == digest else "error", "protocol_version": 2, "conversation_id": customer_conversation, "request_id": request_id}
                    if previous != digest: event["code"] = "request_id_conflict"
                    await websocket.send_json(event); continue
                state.seen["customer:" + customer_conversation][request_id] = digest
                answer = f"Customer reply: {content}"
                state.customer_messages[customer_conversation].extend([{"role":"user","content":content,"request_id":request_id},{"role":"assistant","content":answer,"request_id":request_id}])
                await websocket.send_json({"type":"assistant.message","protocol_version":2,"conversation_id":customer_conversation,"request_id":request_id,"content":answer})
                continue
            if payload.get("type") != "chat.message" or payload.get("conversation_id") != bound:
                await websocket.send_json({"type": "error", "protocol_version": 2, "code": "conversation_not_bound"})
                continue
            request_id = str(payload.get("request_id") or "")
            content = str(payload.get("content") or "")
            digest = hashlib.sha256(content.strip().encode()).hexdigest()
            previous = state.seen.setdefault(bound, {}).get(request_id)
            if previous:
                event = {"type": "chat.duplicate" if previous == digest else "error", "protocol_version": 2, "conversation_id": bound, "request_id": request_id}
                if previous != digest:
                    event["code"] = "request_id_conflict"
                await websocket.send_json(event)
                continue
            state.seen[bound][request_id] = digest
            question_match = re.search(r"<user_question>\n(.*?)\n</user_question>", content, re.DOTALL)
            question = question_match.group(1) if question_match else content
            file_match = re.search(r'<conversation_file name="([^"]+)">', content)
            answer = f"Context received: {file_match.group(1)}. Answered: {question}" if file_match else f"Echo: {question}"
            state.messages.setdefault(bound, []).extend([
                {"role": "user", "content": question, "timestamp": now()},
                {"role": "assistant", "content": answer, "timestamp": now()},
            ])
            state.get(bound)["updated_at"] = now()
            await websocket.send_json({
                "type": "assistant.message",
                "protocol_version": 2,
                "conversation_id": bound,
                "request_id": request_id,
                "content": html.escape(answer),
            })

    return app


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8877)
    parser.add_argument("--dist", type=Path, required=True)
    args = parser.parse_args()
    uvicorn.run(create_app(args.dist.resolve()), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
