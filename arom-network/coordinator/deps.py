"""Small request helpers shared by the route modules: auth, JSON bodies, demo-mode guard."""
from __future__ import annotations

import hmac
import re

from fastapi import Request

from coordinator.errors import APIError

HEX32 = re.compile(r"^[0-9a-f]{32}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")


def ctx_of(request: Request):
    return request.app.state.ctx


async def json_body(request: Request) -> dict:
    try:
        body = await request.json()
    except Exception:
        raise APIError(400, "BAD_REQUEST", "body must be JSON")
    if not isinstance(body, dict):
        raise APIError(400, "BAD_REQUEST", "body must be a JSON object")
    return body


def require_user(request: Request) -> str:
    """Returns the user_id for `Authorization: Bearer <token>`, or raises 401."""
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        raise APIError(401, "UNAUTHORIZED", "log in first (missing Bearer token)")
    token = auth[7:].strip()
    conn = ctx_of(request).db()
    try:
        row = conn.execute("SELECT user_id FROM sessions WHERE token=?", (token,)).fetchone()
    finally:
        conn.close()
    if row is None:
        raise APIError(401, "UNAUTHORIZED", "session expired or invalid; log in again")
    return row["user_id"]


def require_provider(request: Request, provider_id: str):
    """Returns the provider row if `X-Provider-Token` matches, else 404/401."""
    conn = ctx_of(request).db()
    try:
        row = conn.execute("SELECT * FROM providers WHERE id=?", (provider_id,)).fetchone()
    finally:
        conn.close()
    if row is None:
        raise APIError(404, "NOT_FOUND", "unknown provider")
    token = request.headers.get("x-provider-token", "")
    if not hmac.compare_digest(token.encode(), row["token"].encode()):
        raise APIError(401, "UNAUTHORIZED", "bad provider token")
    return row


def require_demo(request: Request) -> None:
    if not ctx_of(request).config.get("demo_mode"):
        raise APIError(409, "NOT_DEMO_MODE", "only available in demo mode")
