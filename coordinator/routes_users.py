"""User accounts (CONTRACT §8 Users). The server stores only a salt and sha256(auth_key), never the password."""
from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import secrets
import sqlite3
import uuid

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from coordinator import email_verify
from coordinator.auth_limits import client_address, limits_of
from coordinator.deps import ctx_of, json_body
from coordinator.errors import APIError
from shared.clock import iso_real

router = APIRouter(prefix="/api/users")

_NO_ACCOUNT = "0" * 64   # compared against when a name has no account, so both cases do the same work


def _b64(value, field: str) -> bytes:
    if not isinstance(value, str) or not value:
        raise APIError(400, "BAD_REQUEST", f"{field} is required (base64)")
    try:
        return base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError):
        raise APIError(400, "BAD_REQUEST", f"{field} must be standard base64")


def _name(value) -> str:
    if not isinstance(value, str) or not value.strip():
        raise APIError(400, "BAD_REQUEST", "name is required")
    name = value.strip()
    if len(name) > 64:
        raise APIError(400, "BAD_REQUEST", "name is too long (max 64 characters)")
    return name


def _new_session(conn, user_id: str) -> str:
    token = secrets.token_urlsafe(32)
    conn.execute("INSERT INTO sessions(token, user_id, created_at) VALUES (?,?,?)", (token, user_id, iso_real()))
    return token


def _fake_salt_key(ctx) -> bytes:
    key = getattr(ctx, "_fake_salt_key", None)
    if key is None:
        conn = ctx.db()
        try:
            key = bytes.fromhex(conn.execute("SELECT value FROM coordinator_meta WHERE key='fake_salt_key'")
                                .fetchone()["value"])
        finally:
            conn.close()
        ctx._fake_salt_key = key
    return key


def fake_salt(ctx, name: str) -> str:
    """A stand-in salt for a name with no account (CONTRACT-CHANGES #8). It is shaped like the clients' real salts
    (16 bytes, base64) and stays the same across calls and restarts, so /salt doesn't reveal whether an account
    exists. The key is random per network and kept in coordinator_meta."""
    digest = hmac.new(_fake_salt_key(ctx), b"bz/fake-salt/v1\x00" + name.encode("utf-8"), hashlib.sha256).digest()
    return base64.b64encode(digest[:16]).decode()


@router.get("/salt")
async def salt(request: Request, name: str = ""):
    name = _name(name)
    ctx = ctx_of(request)
    conn = ctx.db()
    try:
        row = conn.execute("SELECT kdf_salt FROM users WHERE name=?", (name,)).fetchone()
    finally:
        conn.close()
    # No account: a stable stand-in, so signing in just fails like a wrong password (CONTRACT-CHANGES #8)
    return {"salt": row["kdf_salt"] if row else fake_salt(ctx, name)}


@router.post("/register")
async def register(request: Request):
    body = await json_body(request)
    name = _name(body.get("name"))
    salt_bytes = _b64(body.get("salt"), "salt")
    auth_key = _b64(body.get("auth_key"), "auth_key")
    if len(salt_bytes) < 8:
        raise APIError(400, "BAD_REQUEST", "salt is too short")
    limits_of(ctx_of(request)).signup(client_address(request))   # CONTRACT-CHANGES #10 (I2)
    user_id = uuid.uuid4().hex
    conn = ctx_of(request).db()
    try:
        try:
            conn.execute("INSERT INTO users(id, name, kdf_salt, auth_hash, created_at) VALUES (?,?,?,?,?)",
                         (user_id, name, body["salt"], hashlib.sha256(auth_key).hexdigest(), iso_real()))
        except sqlite3.IntegrityError:
            raise APIError(409, "EXISTS", "that name is taken")
        email_verify.on_register(conn, ctx_of(request), user_id)   # CONTRACT-CHANGES #7, policy (a)
        token = _new_session(conn, user_id)
        conn.commit()
    finally:
        conn.close()
    return JSONResponse({"user_id": user_id, "token": token}, status_code=201)


@router.post("/login")
async def login(request: Request):
    body = await json_body(request)
    name = _name(body.get("name"))
    auth_key = _b64(body.get("auth_key"), "auth_key")
    limits, src = limits_of(ctx_of(request)), client_address(request)
    limits.check_login(name, src)   # CONTRACT-CHANGES #10 (I2): same for unknown names, so it reveals nothing
    conn = ctx_of(request).db()
    try:
        row = conn.execute("SELECT id, auth_hash FROM users WHERE name=?", (name,)).fetchone()
        given = hashlib.sha256(auth_key).hexdigest()
        matches = hmac.compare_digest(given, row["auth_hash"] if row else _NO_ACCOUNT)
        if row is None or not matches:   # one answer for both, so login doesn't reveal which accounts exist
            limits.login_failed(name, src)
            raise APIError(401, "UNAUTHORIZED", "wrong name or password")
        limits.login_ok(name)
        token = _new_session(conn, row["id"])
        conn.commit()
    finally:
        conn.close()
    return {"user_id": row["id"], "token": token}
