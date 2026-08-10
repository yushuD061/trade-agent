"""Protected workspace API for fixed templates and inbound email replies."""
from __future__ import annotations

import ipaddress
import secrets
from typing import Any
from urllib.parse import urlparse

from fastapi import APIRouter, Header, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from agent.business.email_reply_service import EmailReplyError, EmailReplyService


class TemplatePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    template_key: str = Field(min_length=2, max_length=96)
    locale: str = Field(default="en", min_length=2, max_length=16)
    subject_template: str = Field(min_length=1, max_length=998)
    body_template: str = Field(min_length=1, max_length=200000)
    placeholders: list[dict[str, Any]] = Field(default_factory=list, max_length=100)


class TemplateUpdatePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    subject_template: str | None = Field(default=None, min_length=1, max_length=998)
    body_template: str | None = Field(default=None, min_length=1, max_length=200000)
    placeholders: list[dict[str, Any]] | None = Field(default=None, max_length=100)


class DraftPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email_id: int = Field(gt=0)
    template_id: str
    classification: str = Field(default="quotation_reply", max_length=64)
    intent_summary: str = Field(default="", max_length=1000)
    variables: dict[str, Any] = Field(default_factory=dict)
    business_context: dict[str, Any] = Field(default_factory=dict)
    attachments: list[dict[str, Any]] = Field(default_factory=list, max_length=20)


class DecisionPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: str
    comment: str = Field(default="", max_length=1000)


class QueuePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    account_id: str


def _loopback(value: str | None) -> bool:
    try: return ipaddress.ip_address((value or "").split("%", 1)[0]).is_loopback
    except ValueError: return value in {"testclient", "testserver", "localhost"}


def build_email_reply_router(service: EmailReplyService, *, admin_token: str = "",
                             allowed_origins: tuple[str, ...] = ()) -> APIRouter:
    router = APIRouter(prefix="/api/email", tags=["email-reply"])

    def guard(request: Request) -> None:
        if not _loopback(request.client.host if request.client else ""):
            scheme, _, supplied = request.headers.get("authorization", "").partition(" ")
            if not admin_token: raise HTTPException(503, "email_admin_auth_not_configured")
            if scheme.casefold() != "bearer" or not secrets.compare_digest(supplied, admin_token):
                raise HTTPException(401, "email_admin_unauthorized")
        origin = request.headers.get("origin")
        if origin:
            parsed = urlparse(origin)
            request_origin = f"{request.url.scheme}://{request.headers.get('host', request.url.netloc)}"
            if origin.rstrip("/") not in {request_origin.rstrip("/"), *(item.rstrip("/") for item in allowed_origins)}:
                raise HTTPException(403, "email_admin_origin_forbidden")

    def fail(exc: Exception):
        if isinstance(exc, EmailReplyError): raise HTTPException(exc.status_code, exc.code) from None
        raise HTTPException(500, "email_reply_internal_error") from exc

    def require_key(value: str | None) -> str:
        if not value: raise HTTPException(400, "email_reply_idempotency_key_required")
        return value[:128]

    @router.get("/templates")
    async def templates(request: Request):
        guard(request); return {"items": service.repository.list_templates()}

    @router.post("/templates", status_code=201)
    async def create_template(payload: TemplatePayload, request: Request,
                              idempotency_key: str | None = Header(None)):
        guard(request); key = require_key(idempotency_key); data = payload.model_dump()
        try: return service.repository.idempotent("template:create", key, data,
            lambda: service.repository.create_template(data, "email_admin"))
        except Exception as exc: fail(exc)

    @router.patch("/templates/{template_id}")
    async def update_template(template_id: str, payload: TemplateUpdatePayload, request: Request,
                              if_match: str | None = Header(None),
                              idempotency_key: str | None = Header(None)):
        guard(request); key = require_key(idempotency_key)
        data = {k: v for k, v in payload.model_dump().items() if v is not None}
        try: return service.repository.idempotent(f"template:update:{template_id}", key, data,
            lambda: service.repository.update_template(template_id, data, if_match or "", "email_admin"))
        except Exception as exc: fail(exc)

    @router.post("/templates/{template_id}/{action}")
    async def template_action(template_id: str, action: str, request: Request,
                              if_match: str | None = Header(None),
                              idempotency_key: str | None = Header(None)):
        guard(request); key = require_key(idempotency_key)
        if action not in {"publish", "retire"}: raise HTTPException(404, "email_template_action_invalid")
        try: return service.repository.idempotent(f"template:{action}:{template_id}", key, {"hash": if_match},
            lambda: service.repository.set_template_status(template_id,
                "published" if action == "publish" else "retired", if_match or ""))
        except Exception as exc: fail(exc)

    @router.get("/reply-drafts")
    async def drafts(request: Request, email_id: int | None = Query(None, gt=0)):
        guard(request); return {"items": service.repository.list_drafts(email_id)}

    @router.post("/reply-drafts", status_code=201)
    async def create_draft(payload: DraftPayload, request: Request,
                           idempotency_key: str | None = Header(None)):
        guard(request); key = require_key(idempotency_key); data = payload.model_dump()
        try: return service.repository.idempotent("reply-draft:create", key, data,
            lambda: service.repository.create_draft(data, "email_admin"))
        except Exception as exc: fail(exc)

    @router.post("/reply-drafts/{draft_id}/decision")
    async def decide(draft_id: str, payload: DecisionPayload, request: Request,
                     idempotency_key: str | None = Header(None)):
        guard(request); key = require_key(idempotency_key)
        if payload.decision not in {"approve", "reject"}: raise HTTPException(422, "email_reply_decision_invalid")
        try: return service.repository.decide_draft(draft_id, approve=payload.decision == "approve",
            reviewer="email_admin", comment=payload.comment, idempotency_key=key)
        except Exception as exc: fail(exc)

    @router.post("/reply-drafts/{draft_id}/queue")
    async def queue(draft_id: str, payload: QueuePayload, request: Request,
                    idempotency_key: str | None = Header(None)):
        guard(request); key = require_key(idempotency_key); data = payload.model_dump()
        try: return service.repository.idempotent(f"reply-draft:queue:{draft_id}", key, data,
            lambda: service.repository.queue_draft(draft_id, payload.account_id, "email_admin"))
        except Exception as exc: fail(exc)

    return router
