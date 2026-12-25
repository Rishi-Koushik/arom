"""Files (CONTRACT §8 Files, §16 flows) + location changes (CONTRACT-CHANGES #2)."""
from __future__ import annotations

import base64
import binascii
import hashlib
import json
import logging
import secrets
import sqlite3

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, JSONResponse, Response

from coordinator import email_verify, views
from coordinator.container import ContainerError, check_file
from coordinator.deps import HEX32, HEX64, ctx_of, require_user
from coordinator.errors import APIError, error_response
from shared.clock import iso_real, iso_sim

log = logging.getLogger("coordinator.files")
router = APIRouter(prefix="/api")

CHANGE_TYPES = ("repair.started", "repair.done", "replica.stored", "replica.failed", "file.status")
CHANGES_PAGE = 500


def _own_file(conn, file_id: str, user_id: str):
    if not HEX32.match(file_id):
        raise APIError(400, "BAD_REQUEST", "file_id must be 32 lowercase hex characters")
    row = conn.execute("SELECT * FROM files WHERE id=? AND deleted=0", (file_id,)).fetchone()
    if row is None or row["owner_id"] != user_id:  # don't reveal other users' files
        raise APIError(404, "NOT_FOUND", "no such file")
    return row


# ------------------------------------------------------------------ upload

@router.put("/files/{file_id}")
async def upload(file_id: str, request: Request):
    ctx = ctx_of(request)
    user_id = require_user(request)
    email_verify.require_for_upload(ctx, user_id)   # CONTRACT-CHANGES #7: new accounts verify first
    if not HEX32.match(file_id):
        raise APIError(400, "BAD_REQUEST", "file_id must be 32 lowercase hex characters")
    want_sha = request.headers.get("x-sha256", "").strip().lower()
    if len(want_sha) != 64 or any(c not in "0123456789abcdef" for c in want_sha):
        raise APIError(400, "BAD_REQUEST", "X-SHA256 header (64 hex chars) is required")
    enc_name = request.headers.get("x-enc-name", "").strip()
    try:
        if not enc_name or not base64.b64decode(enc_name, validate=True):
            raise ValueError
    except (binascii.Error, ValueError):
        raise APIError(400, "BAD_REQUEST", "X-Enc-Name header (base64) is required")
    read_hash = request.headers.get("x-read-hash", "").strip().lower() or None
    if read_hash is not None and not HEX64.match(read_hash):
        raise APIError(400, "BAD_REQUEST", "X-Read-Hash must be 64 hex characters")

    max_bytes = int(ctx.config["max_file_mb"]) * 1024 * 1024
    declared = request.headers.get("content-length")
    if declared is not None and declared.isdigit() and int(declared) > max_bytes:
        raise APIError(413, "TOO_LARGE", f"files are limited to {ctx.config['max_file_mb']} MB")

    conn = ctx.db()
    try:
        if conn.execute("SELECT 1 FROM files WHERE id=?", (file_id,)).fetchone():
            raise APIError(409, "EXISTS", "a file with this id already exists")
    finally:
        conn.close()

    # 1. Stream the body to staging while hashing.
    part = ctx.staging_dir / f"{file_id}.bz1.part"
    final = ctx.staging_dir / f"{file_id}.bz1"
    sha, size = hashlib.sha256(), 0
    try:
        with open(part, "wb") as out:
            async for chunk in request.stream():
                size += len(chunk)
                if size > max_bytes:
                    raise APIError(413, "TOO_LARGE", f"files are limited to {ctx.config['max_file_mb']} MB")
                sha.update(chunk)
                out.write(chunk)
        if size == 0:
            raise APIError(400, "BAD_CONTAINER", "empty upload")
        if sha.hexdigest() != want_sha:
            raise APIError(400, "BAD_HASH", "sha256 of the body doesn't match X-SHA256")
        try:
            check_file(part)
        except ContainerError as e:
            raise APIError(400, "BAD_CONTAINER", str(e))
        part.replace(final)
    except BaseException:
        part.unlink(missing_ok=True)
        raise

    # 2. Merkle root of the ciphertext.
    data = final.read_bytes()
    root, leaf_count = ctx.mods.merkle.merkle_root(data, int(ctx.config["leaf_size"]))
    del data

    # 3. Choose the holders.
    candidates = ctx.placement_candidates(size)
    choice = None
    if candidates:
        choice = ctx.mods.placement.choose_holders(
            candidates, size, int(ctx.config["replicas"]), predicted=ctx.predicted(),
            max_vetting=int(ctx.config["vetting"]["max_vetting_holders_per_file"]))
    if not choice or not choice.get("holders"):
        final.unlink(missing_ok=True)
        raise APIError(503, "NO_PROVIDERS", "no host has room right now; try again when a host is registered")

    # 4. Record the file and its pending copies.
    now_real = iso_real()
    conn = ctx.db()
    try:
        try:
            conn.execute(
                "INSERT INTO files(id, owner_id, enc_name, size_cipher, sha256, merkle_root, leaf_count, in_staging, "
                "created_sim, read_hash) VALUES (?,?,?,?,?,?,?,1,?,?)",
                (file_id, user_id, enc_name, size, want_sha, root, leaf_count, iso_sim(ctx.clock.now()), read_hash))
        except sqlite3.IntegrityError:
            final.unlink(missing_ok=True)
            raise APIError(409, "EXISTS", "a file with this id already exists")
        conn.executemany("INSERT INTO replicas(file_id, provider_id, status, updated_real) VALUES (?,?,'pending',?)",
                         [(file_id, pid, now_real) for pid in choice["holders"]])
        conn.commit()
    finally:
        conn.close()

    coverage = {k: choice.get(k) for k in ("c1", "c2", "expected", "gaps")}
    ctx.emit("file.uploaded", {"file_id": file_id, "owner_id": user_id, "size_cipher": size,
                               "holders": list(choice["holders"]), "coverage": coverage})
    if float(choice.get("c1") or 0) < float(ctx.config["coverage"]["warn_below"]):
        ctx.emit("placement.gap", {"file_id": file_id, "gaps": choice.get("gaps", [])})

    # 5. Deliver what we can now, then sign the receipt.
    try:
        await ctx.mods.integrity.deliver_now(ctx, file_id)
    except Exception:
        log.exception("deliver_now failed for %s (copies stay pending)", file_id)
    receipt, sig = ctx.mods.integrity.make_receipt(ctx, file_id)

    conn = ctx.db()
    try:
        row = conn.execute("SELECT * FROM files WHERE id=?", (file_id,)).fetchone()
        info = views.file_info(ctx, conn, row)
        canonical = conn.execute("SELECT receipt_json FROM files WHERE id=?", (file_id,)).fetchone()[0]
    finally:
        conn.close()
    if not canonical:
        canonical = json.dumps(receipt, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    info.update({"receipt": receipt, "receipt_canonical": canonical, "receipt_sig": sig})
    return JSONResponse(info, status_code=201)


# ------------------------------------------------------------------ read

@router.get("/files")
async def list_files(request: Request):
    ctx = ctx_of(request)
    user_id = require_user(request)
    conn = ctx.db()
    try:
        rows = conn.execute("SELECT * FROM files WHERE owner_id=? AND deleted=0 ORDER BY created_sim DESC, rowid DESC",
                            (user_id,)).fetchall()
        return JSONResponse({"files": views.file_infos(ctx, conn, rows)})
    finally:
        conn.close()


@router.get("/files/{file_id}")
async def file_details(file_id: str, request: Request):
    ctx = ctx_of(request)
    user_id = require_user(request)
    conn = ctx.db()
    try:
        f = _own_file(conn, file_id, user_id)
        info = views.file_info(ctx, conn, f)
        info["replicas"] = [dict(r) for r in conn.execute(
            "SELECT r.provider_id, p.name, r.status, r.updated_real FROM replicas r "
            "JOIN providers p ON p.id=r.provider_id WHERE r.file_id=? ORDER BY r.updated_real", (file_id,))]
        audits = []
        for a in conn.execute("SELECT * FROM audits WHERE file_id=? ORDER BY id DESC LIMIT 10", (file_id,)):
            try:
                leaves = json.loads(a["leaves"]) if a["leaves"] else []
            except ValueError:
                leaves = []
            audits.append({"provider_id": a["provider_id"], "ok": bool(a["ok"]), "latency_ms": a["latency_ms"],
                           "leaves": leaves, "reason": a["reason"], "sim_time": a["sim_time"],
                           "real_time": a["real_time"]})
        info["recent_audits"] = audits
        return info
    finally:
        conn.close()


@router.get("/files/{file_id}/blob")
async def download(file_id: str, request: Request):
    ctx = ctx_of(request)
    user_id = require_user(request)
    conn = ctx.db()
    try:
        f = _own_file(conn, file_id, user_id)
        holder_rows = conn.execute(
            "SELECT p.* FROM replicas r JOIN providers p ON p.id=r.provider_id "
            "WHERE r.file_id=? AND r.status IN ('stored','suspect','pending')", (file_id,)).fetchall()
    finally:
        conn.close()

    try:
        got = await ctx.mods.integrity.fetch_replica(ctx, file_id)
    except Exception:
        log.exception("fetch_replica failed for %s", file_id)
        got = None
    if got:
        data, pid = got
        return Response(content=data, media_type="application/octet-stream", headers={"X-Served-By": pid})

    staged = ctx.staging_dir / f"{file_id}.bz1"
    if f["in_staging"] and staged.exists():
        return FileResponse(staged, media_type="application/octet-stream", headers={"X-Served-By": "staging"})

    now = ctx.clock.now()
    times = []
    for p in holder_rows:
        try:
            t = ctx.mods.placement.next_online(ctx.schedule_of(p), now)
        except Exception:
            t = None
        if t is not None:
            times.append(t)
    nxt = iso_sim(min(times)) if times else None
    return error_response(503, "NO_HOLDER_ONLINE", "none of the devices holding this file is on right now",
                          next_online_sim=nxt)


@router.post("/files/{file_id}/verify")
async def verify(file_id: str, request: Request):
    ctx = ctx_of(request)
    user_id = require_user(request)
    conn = ctx.db()
    try:
        _own_file(conn, file_id, user_id)
    finally:
        conn.close()
    return await ctx.mods.integrity.verify_file(ctx, file_id)


@router.delete("/files/{file_id}")
async def delete(file_id: str, request: Request):
    ctx = ctx_of(request)
    user_id = require_user(request)
    conn = ctx.db()
    try:
        _own_file(conn, file_id, user_id)
        conn.execute("UPDATE files SET deleted=1 WHERE id=?", (file_id,))
        conn.execute("DELETE FROM shares WHERE file_id=?", (file_id,))  # #13: a deleted file's links stop working
        conn.execute("UPDATE replicas SET status='to_remove', updated_real=? WHERE file_id=? AND status!='removed'",
                     (iso_real(), file_id))
        conn.commit()
    finally:
        conn.close()
    return Response(status_code=204)


# ------------------------------------------------------------------ share links (CONTRACT §8 stretch, CONTRACT-CHANGES #13)
# A link is https://<network>/#/share/<file_id>/<base64url(file_key)>/<share_token>. The file key stays in the
# #fragment, so it never reaches the network; the token only lets someone fetch the locked container.

def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _shared_file(conn, file_id: str, token: str | None):
    """The file a share token opens. Unknown file, wrong token and deleted file all look the same (404)."""
    if not HEX32.match(file_id) or not token or len(token) > 128:
        raise APIError(404, "NOT_FOUND", "this link doesn't work (it was turned off, or the file was deleted)")
    row = conn.execute("SELECT f.* FROM shares s JOIN files f ON f.id=s.file_id "
                       "WHERE s.token_hash=? AND s.file_id=? AND f.deleted=0", (_token_hash(token), file_id)).fetchone()
    if row is None:
        raise APIError(404, "NOT_FOUND", "this link doesn't work (it was turned off, or the file was deleted)")
    return row


@router.post("/files/{file_id}/share")
async def share_create(file_id: str, request: Request):
    ctx = ctx_of(request)
    user_id = require_user(request)
    conn = ctx.db()
    try:
        _own_file(conn, file_id, user_id)
        token = secrets.token_urlsafe(24)
        conn.execute("INSERT INTO shares(token_hash, file_id, user_id, created_real) VALUES (?,?,?,?)",
                     (_token_hash(token), file_id, user_id, iso_real()))
        conn.commit()
    finally:
        conn.close()
    return JSONResponse({"share_token": token}, status_code=201)


@router.delete("/files/{file_id}/share")
async def share_revoke(file_id: str, request: Request):
    """Turns off every link to this file."""
    ctx = ctx_of(request)
    user_id = require_user(request)
    conn = ctx.db()
    try:
        _own_file(conn, file_id, user_id)
        n = conn.execute("DELETE FROM shares WHERE file_id=?", (file_id,)).rowcount
        conn.commit()
    finally:
        conn.close()
    return {"ok": True, "revoked": n}


@router.get("/share/{file_id}")
async def share_info(file_id: str, request: Request):
    """What the share page needs to show the file: its locked name and size."""
    ctx = ctx_of(request)
    conn = ctx.db()
    try:
        f = _shared_file(conn, file_id, request.query_params.get("t"))
    finally:
        conn.close()
    return {"file_id": file_id, "enc_name": f["enc_name"], "size_cipher": f["size_cipher"]}


@router.get("/share/{file_id}/blob")
async def share_blob(file_id: str, request: Request):
    """The locked container, like the owner's download (any online holder, sha256-checked)."""
    ctx = ctx_of(request)
    conn = ctx.db()
    try:
        f = _shared_file(conn, file_id, request.query_params.get("t"))
    finally:
        conn.close()
    try:
        got = await ctx.mods.integrity.fetch_replica(ctx, file_id)
    except Exception:
        log.exception("fetch_replica failed for shared %s", file_id)
        got = None
    if got:
        return Response(content=got[0], media_type="application/octet-stream")
    staged = ctx.staging_dir / f"{file_id}.bz1"
    if f["in_staging"] and staged.exists():
        return FileResponse(staged, media_type="application/octet-stream")
    return error_response(503, "NO_HOLDER_ONLINE", "none of the devices holding this file is on right now")


@router.get("/files/{file_id}/receipt")
async def receipt(file_id: str, request: Request):
    ctx = ctx_of(request)
    user_id = require_user(request)
    conn = ctx.db()
    try:
        _own_file(conn, file_id, user_id)
        payload = views.receipt_payload(conn, file_id)
    finally:
        conn.close()
    if payload is None:
        ctx.mods.integrity.make_receipt(ctx, file_id)
        conn = ctx.db()
        try:
            payload = views.receipt_payload(conn, file_id)
        finally:
            conn.close()
    return payload


@router.get("/receipt-key")
async def receipt_key(request: Request):
    ctx = ctx_of(request)
    try:
        return ctx.mods.integrity.receipt_public_jwk(ctx)
    except NotImplementedError as e:
        raise APIError(501, "NOT_IMPLEMENTED", str(e))


# ------------------------------------------------------------------ location changes (CONTRACT-CHANGES #2)

@router.get("/location-changes")
async def location_changes(request: Request, since: str | None = None):
    ctx = ctx_of(request)
    user_id = require_user(request)
    conn = ctx.db()
    try:
        newest = conn.execute("SELECT COALESCE(MAX(id), 0) FROM events").fetchone()[0]
        if since is None or since == "":
            return {"last_id": newest, "changes": [], "files": [], "more": False}
        try:
            since_id = int(since)
        except ValueError:
            raise APIError(400, "BAD_REQUEST", "since must be an event id (integer)")
        # A file's own events, plus provider.moved for any host holding one of this user's files (#9): every
        # location record that names that host needs its new address.
        rows = conn.execute(
            f"SELECT * FROM events WHERE id > ? AND ((type IN ({','.join('?' * len(CHANGE_TYPES))}) "
            "AND json_extract(data_json, '$.file_id') IN (SELECT id FROM files WHERE owner_id=? AND deleted=0)) "
            "OR (type='provider.moved' AND json_extract(data_json, '$.provider_id') IN "
            "(SELECT r.provider_id FROM replicas r JOIN files f ON f.id=r.file_id WHERE f.owner_id=? AND f.deleted=0))) "
            "ORDER BY id LIMIT ?",
            (since_id, *CHANGE_TYPES, user_id, user_id, CHANGES_PAGE + 1)).fetchall()
        more = len(rows) > CHANGES_PAGE
        rows = rows[:CHANGES_PAGE]
        changes = []
        for r in rows:
            try:
                data = json.loads(r["data_json"]) if r["data_json"] else {}
            except ValueError:
                data = {}
            changes.append({"id": r["id"], "type": r["type"], "sim_time": r["sim_time"],
                            "real_time": r["real_time"], "data": data})
        last_id = rows[-1]["id"] if more else max(newest, since_id)
        file_ids = []
        for c in changes:
            if c["type"] == "provider.moved":
                file_ids += [r[0] for r in conn.execute(
                    "SELECT r.file_id FROM replicas r JOIN files f ON f.id=r.file_id "
                    "WHERE r.provider_id=? AND f.owner_id=? AND f.deleted=0", (c["data"].get("provider_id"), user_id))]
            else:
                file_ids.append(c["data"].get("file_id"))
        file_ids = list(dict.fromkeys(file_ids))
        rows = {}
        for i in range(0, len(file_ids), 500):
            part = file_ids[i:i + 500]
            for f in conn.execute(f"SELECT * FROM files WHERE id IN ({','.join('?' * len(part))}) AND owner_id=? "
                                  "AND deleted=0", (*part, user_id)):
                rows[f["id"]] = f
        files = views.file_infos(ctx, conn, [rows[fid] for fid in file_ids if fid in rows])
        return JSONResponse({"last_id": last_id, "changes": changes, "files": files, "more": more})
    finally:
        conn.close()
