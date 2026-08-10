"""Workspace-only HTTP API for recoverable archives and permanent deletion."""
from __future__ import annotations

import ipaddress
from typing import Any
from urllib.parse import urlparse

from fastapi import APIRouter, Header, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, StrictBool

from agent.business.archive_service import ArchiveService
from agent.business.task_runtime_repository import TaskRuntimeError
from session.conversation import ConversationError


class PurgePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirmed: StrictBool


def _loopback(value: str | None) -> bool:
    if value in {"testclient", "testserver", "localhost"}:
        return True
    try:
        return ipaddress.ip_address(value or "").is_loopback
    except ValueError:
        return False


def _guard(request: Request) -> None:
    host = (request.url.hostname or "").lower()
    client = request.client.host if request.client else ""
    if not (_loopback(host) and _loopback(client)):
        raise HTTPException(403, "archive_workspace_loopback_required")
    origin = request.headers.get("origin")
    if origin:
        parsed = urlparse(origin)
        request_port = request.url.port or (443 if request.url.scheme == "https" else 80)
        origin_port = parsed.port or (443 if parsed.scheme == "https" else 80)
        if parsed.scheme != request.url.scheme or parsed.hostname != host or origin_port != request_port:
            raise HTTPException(403, "archive_origin_forbidden")


def _fail(exc: Exception):
    if isinstance(exc, (TaskRuntimeError, ConversationError)):
        detail: dict[str, Any] = {"code": exc.code}
        if hasattr(exc, "references"):
            detail["references"] = getattr(exc, "references")
        if hasattr(exc, "tasks"):
            detail["tasks"] = getattr(exc, "tasks")
        raise HTTPException(exc.status_code, detail) from None
    raise HTTPException(500, {"code": "archive_internal_error"}) from exc


def build_archive_router(service: ArchiveService) -> APIRouter:
    router = APIRouter(tags=["archive"])

    def mutate(scope: str, key: str | None, payload: dict[str, Any], action):
        if not key:
            raise HTTPException(400, {"code": "archive_idempotency_key_required"})
        try:
            return service.repository.archive_idempotent(scope, key, payload, action)
        except Exception as exc:
            _fail(exc)

    @router.get("/api/archive")
    async def list_archive(request: Request, kind: str | None = None, search: str = "",
                           offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100)):
        _guard(request)
        try:
            return service.list_archive(kind=kind, search=search, offset=offset, limit=limit)
        except Exception as exc:
            _fail(exc)

    @router.get("/api/archive/{kind}/{object_id}/impact")
    async def impact(kind: str, object_id: str, request: Request):
        _guard(request)
        try:
            if kind == "conversations":
                return service.conversation_impact(object_id)
            if kind == "tasks":
                return service.task_impact(object_id)
            raise TaskRuntimeError("archive_kind_invalid", 422)
        except Exception as exc:
            _fail(exc)

    @router.post("/api/conversations/{conversation_id}/archive")
    async def archive_conversation(conversation_id: str, request: Request,
                                   idempotency_key: str | None = Header(None),
                                   if_match: str | None = Header(None)):
        _guard(request)
        return mutate(f"conversation:{conversation_id}:archive", idempotency_key,
                      {"conversation_id": conversation_id, "etag": if_match},
                      lambda: service.archive_conversation(conversation_id, if_match, "local"))

    @router.post("/api/tasks/{task_id}/archive")
    async def archive_task(task_id: str, request: Request,
                           idempotency_key: str | None = Header(None),
                           if_match: str | None = Header(None)):
        _guard(request)
        return mutate(f"task:{task_id}:archive", idempotency_key,
                      {"task_id": task_id, "etag": if_match},
                      lambda: service.archive_task(task_id, if_match, "local"))

    @router.post("/api/tasks/{task_id}/restore")
    async def restore_task(task_id: str, request: Request,
                           idempotency_key: str | None = Header(None),
                           if_match: str | None = Header(None)):
        _guard(request)
        return mutate(f"task:{task_id}:restore", idempotency_key,
                      {"task_id": task_id, "etag": if_match},
                      lambda: service.restore_task(task_id, if_match, "local"))

    @router.post("/api/archive/conversations/{conversation_id}/purge")
    async def purge_conversation(conversation_id: str, payload: PurgePayload, request: Request,
                                 idempotency_key: str | None = Header(None),
                                 if_match: str | None = Header(None)):
        _guard(request)
        body = {"conversation_id": conversation_id, "confirmed": payload.confirmed,
                "etag": if_match}
        return mutate(f"conversation:{conversation_id}:purge", idempotency_key, body,
                      lambda: service.purge_conversation(conversation_id,
                          confirmed=payload.confirmed,
                          expected_etag=if_match, actor_id="local"))

    @router.post("/api/archive/tasks/{task_id}/purge")
    async def purge_task(task_id: str, payload: PurgePayload, request: Request,
                         idempotency_key: str | None = Header(None),
                         if_match: str | None = Header(None)):
        _guard(request)
        body = {"task_id": task_id, "confirmed": payload.confirmed,
                "etag": if_match}
        return mutate(f"task:{task_id}:purge", idempotency_key, body,
                      lambda: service.purge_task(task_id,
                          confirmed=payload.confirmed,
                          expected_etag=if_match, actor_id="local"))

    return router
