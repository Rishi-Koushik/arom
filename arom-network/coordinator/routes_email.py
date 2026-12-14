"""Email verification endpoints (CONTRACT-CHANGES #7). The logic is in coordinator/email_verify.py."""
from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from coordinator import email_verify
from coordinator.deps import ctx_of, json_body, require_user

router = APIRouter(prefix="/api/users")


def _client(request: Request) -> str:
    return request.client.host if request.client else ""


@router.get("/me")
async def me(request: Request):
    return email_verify.status(ctx_of(request), require_user(request))


@router.post("/email/start")
async def email_start(request: Request):
    user_id = require_user(request)
    body = await json_body(request)
    # SMTP can take seconds, so it runs on a worker thread instead of the event loop.
    out = await run_in_threadpool(email_verify.start, ctx_of(request), user_id, _client(request), body.get("email"))
    return JSONResponse(out, status_code=202)


@router.post("/email/verify")
async def email_verify_code(request: Request):
    user_id = require_user(request)
    body = await json_body(request)
    return email_verify.verify(ctx_of(request), user_id, _client(request), body.get("code"))
