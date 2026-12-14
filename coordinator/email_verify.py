"""Email verification (CONTRACT-CHANGES #7). Standard library only: smtplib + ssl to send, secrets for codes.

- A code is 10 characters from a 32-letter alphabet (50 bits). Only sha256(code) is stored. A code works once,
  expires after `email.code_ttl_min` minutes, stops working after `email.max_tries_per_code` wrong tries, and is
  replaced by the next code that is sent.
- /start answers the same whether or not the address already belongs to another account. If it does, that inbox gets
  a short warning instead of a code, so the response never shows who has an account.
- Addresses, codes and SMTP credentials are never logged: log lines name only the kind of failure.
- The SMTP username and password come only from env BZ_SMTP_USER / BZ_SMTP_PASSWORD. TLS certificates are always
  checked (`ca_file` can add a LAN relay's own certificate). A password is never sent over plain SMTP.
- Policy (a), chosen by the owner: accounts created while verification is on must verify before uploading
  (`email_addr.must_verify`). Older accounts keep working and are only reminded.
- Email only proves an address. It never resets a password or opens files.
"""
from __future__ import annotations

import hashlib
import hmac
import ipaddress
import logging
import os
import re
import secrets
import smtplib
import socket
import sqlite3
import ssl
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

from coordinator.errors import APIError
from shared.clock import iso_real, parse_iso
from shared.privacy import mask_name

log = logging.getLogger("coordinator.email")

ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"   # 32 symbols: no 0/O or 1/I to mix up
CODE_LEN = 10                                     # 10 x 5 bits = 50 bits
_SOURCE_KEY = secrets.token_bytes(32)             # per process, so client addresses are never stored
_LOCAL = re.compile(r"[a-z0-9!#$%&'*+/=?^_`{|}~-]+(\.[a-z0-9!#$%&'*+/=?^_`{|}~-]+)*")
_LABEL = re.compile(r"[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?")


def _now() -> datetime:
    """Real time (UTC). Tests replace it to move time forward."""
    return datetime.now(timezone.utc)


# ------------------------------------------------------------------ small helpers

def cfg(ctx) -> dict:
    return ctx.config.get("email") or {}


def enabled(ctx) -> bool:
    return bool(cfg(ctx).get("enabled"))


def problem(ctx) -> str | None:
    """Why this network can't send verification emails (from its config), or None if it can try."""
    c = cfg(ctx)
    if not c.get("enabled"):
        return "Email verification is turned off on this network."
    if not str(c.get("smtp_host") or "").strip() or not str(c.get("from") or "").strip():
        return ("Email verification is on, but this network's mail server isn't set up yet "
                "(config.json: email.smtp_host and email.from).")
    if c.get("security", "starttls") not in ("starttls", "tls", "none"):
        return "This network's mail settings are invalid (email.security must be starttls, tls or none)."
    if c.get("security") == "none" and not _on_this_computer(c.get("smtp_host")):
        return ("This network's mail settings would send codes unencrypted to another computer (security: none). "
                "Use starttls or tls; none is only for a mail server on this computer.")
    if c.get("security") == "none" and (os.environ.get("BZ_SMTP_USER") or os.environ.get("BZ_SMTP_PASSWORD")):
        return ("This network's mail server is set to plain SMTP (security: none), so the mail login "
                "won't be sent over it. Use starttls or tls.")
    return None


def _on_this_computer(host) -> bool:
    """True only for a loopback address or the name localhost (a hostname isn't looked up: it could resolve anywhere)."""
    h = str(host or "").strip().strip("[]").lower()
    if h == "localhost":
        return True
    try:
        return ipaddress.ip_address(h).is_loopback
    except ValueError:
        return False


def normalize_email(value) -> str | None:
    """Trimmed, lowercased, plain-ASCII address with a dotted domain, or None if it isn't one."""
    if not isinstance(value, str):
        return None
    e = value.strip().lower()
    if len(e) > 254 or e.count("@") != 1:
        return None
    local, domain = e.split("@")
    labels = domain.split(".")
    if not 1 <= len(local) <= 64 or not _LOCAL.fullmatch(local):
        return None
    if len(labels) < 2 or not all(_LABEL.fullmatch(x) for x in labels) or labels[-1].isdigit():
        return None
    return e


def hint(email_norm: str) -> str:
    """a***@example.com (the same masking as everywhere else, CONTRACT-CHANGES #8)"""
    return mask_name(email_norm)


def new_code() -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(CODE_LEN))


def clean_code(value) -> str | None:
    """What the user typed, without spaces or dashes and in capitals; None if it can't be a code."""
    if not isinstance(value, str):
        return None
    c = re.sub(r"[\s-]", "", value).upper()
    return c if len(c) == CODE_LEN and all(ch in ALPHABET for ch in c) else None


def code_hash(code: str) -> str:
    return hashlib.sha256(code.encode()).hexdigest()


def source_hash(client_host: str) -> str:
    return hmac.new(_SOURCE_KEY, (client_host or "").encode(), hashlib.sha256).hexdigest()[:32]


def _wait_text(s: int) -> str:
    return f"{s} s" if s < 90 else f"{-(-s // 60)} min"


# ------------------------------------------------------------------ mail

class MailError(Exception):
    """Sending failed. The message never contains the address, the code or a credential."""


def code_message(code: str, ttl_min: int) -> tuple[str, str]:
    return ("Your AROM verification code",
            f"Your AROM code is:\n\n    {code[:5]}-{code[5:]}\n\n"
            f"Enter it in AROM within {ttl_min} minutes to verify this email address. It works once.\n\n"
            "If you didn't ask for this, you can ignore this email. Nobody can verify your address without this code.\n\n"
            "This code only proves you own this address. It can't reset a password or open files, "
            "and AROM never asks for your password by email.\n")


def taken_message() -> tuple[str, str]:
    return ("Someone tried to add your email to AROM",
            "Someone asked to add this email address to a different AROM account.\n\n"
            "It is already verified on another account, so nothing changed and no code was sent.\n\n"
            "If that was you, sign in with the account that already uses this address. "
            "Otherwise you can ignore this email.\n")


def send_mail(c: dict, to_addr: str, subject: str, body: str) -> None:
    """Send one message through the configured relay, or raise MailError."""
    msg = EmailMessage()
    msg["From"] = str(c["from"]).strip()
    msg["To"] = to_addr
    msg["Subject"] = subject
    msg["Auto-Submitted"] = "auto-generated"
    msg.set_content(body)
    security = c.get("security", "starttls")
    user, password = os.environ.get("BZ_SMTP_USER", ""), os.environ.get("BZ_SMTP_PASSWORD", "")
    me = socket.gethostname() or "localhost"   # not getfqdn(): its reverse DNS lookup can stall on Windows
    try:
        host, port, timeout = str(c["smtp_host"]).strip(), int(c.get("smtp_port") or 587), float(c.get("timeout_s") or 15)
        ca_file = str(c.get("ca_file") or "").strip()
        tls = ssl.create_default_context(cafile=ca_file or None)   # always checks the certificate and host name
    except (OSError, TypeError, ValueError) as e:   # e.g. a ca_file that can't be read
        raise MailError(f"the mail settings are invalid ({type(e).__name__})") from None
    smtp = None
    try:
        if security == "tls":
            smtp = smtplib.SMTP_SSL(host, port, local_hostname=me, timeout=timeout, context=tls)
        else:
            smtp = smtplib.SMTP(host, port, local_hostname=me, timeout=timeout)
        if security == "starttls":
            smtp.starttls(context=tls)   # no STARTTLS offered -> SMTPNotSupportedError: never falls back to plain
            smtp.ehlo()
        if user or password:
            smtp.login(user, password)
        smtp.send_message(msg)
    except ssl.SSLCertVerificationError:
        raise MailError("the mail server's certificate couldn't be verified") from None
    except smtplib.SMTPNotSupportedError:
        raise MailError("the mail server doesn't offer STARTTLS or login") from None
    except smtplib.SMTPAuthenticationError:
        raise MailError("the mail server refused the SMTP username or password") from None
    except smtplib.SMTPRecipientsRefused:
        raise MailError("the mail server refused this address") from None
    except (smtplib.SMTPException, OSError) as e:
        raise MailError(f"the mail server couldn't be reached ({type(e).__name__})") from None
    finally:
        if smtp is not None:
            try:
                smtp.quit()
            except Exception:   # the message is already sent (or already failed); just drop the connection
                try:
                    smtp.close()
                except Exception:
                    pass


# ------------------------------------------------------------------ rate limits

def _wait(conn, kind: str, col: str, val: str, limit: int, window_s: int, now: datetime) -> int:
    """Seconds until one more `kind` attempt is allowed for this account or source (0 = now)."""
    if limit <= 0 or window_s <= 0:
        return 0
    rows = conn.execute(f"SELECT at_real FROM email_attempts WHERE kind=? AND {col}=? AND at_real>? "
                        "ORDER BY at_real DESC LIMIT ?",
                        (kind, val, iso_real(now - timedelta(seconds=window_s)), limit)).fetchall()
    if len(rows) < limit:
        return 0
    frees_at = parse_iso(rows[-1]["at_real"]) + timedelta(seconds=window_s)
    return max(1, int((frees_at - now).total_seconds()) + 1)


def _check_and_count(conn, c: dict, kind: str, user_id: str, src: str, now: datetime) -> None:
    if kind == "send":
        checks = [("user_id", user_id, 1, int(c.get("resend_cooldown_s", 60)), "A code was sent a moment ago."),
                  ("user_id", user_id, int(c.get("sends_per_account_per_hour", 5)), 3600,
                   "That's the most codes an account can get in an hour."),
                  ("source_hash", src, int(c.get("sends_per_source_per_hour", 20)), 3600,
                   "Too many codes were sent from this device in the last hour.")]
    else:
        checks = [("user_id", user_id, int(c.get("verify_tries_per_account_per_hour", 20)), 3600,
                   "Too many codes were tried on this account in the last hour."),
                  ("source_hash", src, int(c.get("verify_tries_per_source_per_hour", 60)), 3600,
                   "Too many codes were tried from this device in the last hour.")]
    wait, why = max((_wait(conn, kind, col, val, limit, win, now), why) for col, val, limit, win, why in checks)
    if wait:
        raise APIError(429, "RATE_LIMITED", f"{why} Try again in {_wait_text(wait)}.", retry_after_s=wait)
    conn.execute("INSERT INTO email_attempts(kind, user_id, source_hash, at_real) VALUES (?,?,?,?)",
                 (kind, user_id, src, iso_real(now)))
    conn.execute("DELETE FROM email_attempts WHERE at_real<?", (iso_real(now - timedelta(days=1)),))


# ------------------------------------------------------------------ the three endpoints

def status(ctx, user_id: str) -> dict:
    """GET /api/users/me"""
    conn = ctx.db()
    try:
        u = conn.execute("SELECT id, name FROM users WHERE id=?", (user_id,)).fetchone()
        e = conn.execute("SELECT * FROM email_addr WHERE user_id=?", (user_id,)).fetchone()
    finally:
        conn.close()
    verified = bool(e and e["email_norm"] and e["verified_real"])
    return {"user_id": u["id"], "name": u["name"], "email_verified": verified,
            "email_hint": hint(e["email_norm"]) if verified else None,
            "email_required": bool(enabled(ctx) and e and e["must_verify"]),
            "email_service": problem(ctx) is None}


def start(ctx, user_id: str, client_host: str, raw_email) -> dict:
    """POST /api/users/email/start. Blocking (SMTP): call it from a worker thread."""
    why = problem(ctx)
    if why:
        raise APIError(503, "EMAIL_UNAVAILABLE", why)
    email = normalize_email(raw_email)
    if email is None:
        raise APIError(400, "BAD_REQUEST", "Enter a valid email address.")
    c, now = cfg(ctx), _now()
    ttl = int(c.get("code_ttl_min", 30))
    code = None
    conn = ctx.db()
    try:
        _check_and_count(conn, c, "send", user_id, source_hash(client_host), now)
        conn.execute("DELETE FROM email_tokens WHERE expires_real<?", (iso_real(now - timedelta(days=1)),))
        owner = conn.execute("SELECT user_id FROM email_addr WHERE email_norm=?", (email,)).fetchone()
        if owner is None or owner["user_id"] == user_id:
            for _ in range(3):
                code = new_code()
                try:
                    conn.execute("INSERT INTO email_tokens(token_hash, user_id, email_norm, created_real, expires_real) "
                                 "VALUES (?,?,?,?,?)", (code_hash(code), user_id, email, iso_real(now),
                                                        iso_real(now + timedelta(minutes=ttl))))
                    break
                except sqlite3.IntegrityError:   # same code as an open one (about 1 in 10^15): draw again
                    code = None
        conn.commit()
    finally:
        conn.close()

    # Send outside the transaction: it can take seconds. The old code keeps working until the new one is sent.
    try:
        send_mail(c, email, *(code_message(code, ttl) if code else taken_message()))
    except MailError as e:
        log.warning("verification email not sent: %s", e)
        if code:
            _forget(ctx, "DELETE FROM email_tokens WHERE token_hash=?", (code_hash(code),))
        raise APIError(503, "EMAIL_UNAVAILABLE", f"Couldn't send the email: {e}. Your address is not verified.")
    if code:
        _forget(ctx, "DELETE FROM email_tokens WHERE user_id=? AND used_real IS NULL AND token_hash<>?",
                (user_id, code_hash(code)))
    return {"resend_after_s": int(c.get("resend_cooldown_s", 60)), "expires_in_s": ttl * 60}


def _forget(ctx, sql: str, args: tuple) -> None:
    conn = ctx.db()
    try:
        conn.execute(sql, args)
        conn.commit()
    finally:
        conn.close()


def verify(ctx, user_id: str, client_host: str, raw_code) -> dict:
    """POST /api/users/email/verify. Needs no mail server, so an already-sent code still works offline."""
    if not enabled(ctx):
        raise APIError(503, "EMAIL_UNAVAILABLE", "Email verification is turned off on this network.")
    c, now = cfg(ctx), _now()
    max_tries = int(c.get("max_tries_per_code", 5))
    conn = ctx.db()
    try:
        _check_and_count(conn, c, "try", user_id, source_hash(client_host), now)
        code = clean_code(raw_code)
        hit = None
        if code:
            want = code_hash(code)
            for r in conn.execute("SELECT * FROM email_tokens WHERE user_id=? AND used_real IS NULL", (user_id,)):
                if hmac.compare_digest(r["token_hash"], want):
                    hit = r
        if hit is None or hit["expires_real"] <= iso_real(now) or hit["tries"] >= max_tries:
            conn.execute("UPDATE email_tokens SET tries=tries+1 WHERE user_id=? AND used_real IS NULL", (user_id,))
            conn.commit()
            raise APIError(400, "BAD_CODE", "That code didn't work. A code works once, for "
                           f"{int(c.get('code_ttl_min', 30))} minutes, and stops working when a newer one is sent.")
        conn.execute("UPDATE email_tokens SET used_real=? WHERE token_hash=?", (iso_real(now), hit["token_hash"]))
        conn.execute("DELETE FROM email_tokens WHERE user_id=? AND used_real IS NULL", (user_id,))
        # Only someone holding a code sent to this inbox can see this answer, so it reveals nothing new.
        taken = conn.execute("SELECT 1 FROM email_addr WHERE email_norm=? AND user_id<>?",
                             (hit["email_norm"], user_id)).fetchone()
        if not taken:
            try:
                conn.execute("INSERT INTO email_addr(user_id, email_norm, verified_real, created_real) VALUES (?,?,?,?) "
                             "ON CONFLICT(user_id) DO UPDATE SET email_norm=excluded.email_norm, "
                             "verified_real=excluded.verified_real",
                             (user_id, hit["email_norm"], iso_real(now), iso_real(now)))
            except sqlite3.IntegrityError:
                taken = True
        conn.commit()
    finally:
        conn.close()
    if taken:
        raise APIError(409, "EXISTS", "That address was verified on another account first.")
    return {"email_verified": True, "email_hint": hint(hit["email_norm"])}


# ------------------------------------------------------------------ hooks used by other routes

def on_register(conn, ctx, user_id: str) -> None:
    """Policy (a): an account created while verification is on must verify before uploading."""
    if enabled(ctx):
        conn.execute("INSERT INTO email_addr(user_id, must_verify, created_real) VALUES (?,1,?)", (user_id, iso_real()))


def require_for_upload(ctx, user_id: str) -> None:
    """403 EMAIL_NOT_VERIFIED for an account that must verify and hasn't. Accounts from before stay untouched."""
    if not enabled(ctx):
        return
    conn = ctx.db()
    try:
        row = conn.execute("SELECT must_verify, verified_real FROM email_addr WHERE user_id=?", (user_id,)).fetchone()
    finally:
        conn.close()
    if row is not None and row["must_verify"] and not row["verified_real"]:
        raise APIError(403, "EMAIL_NOT_VERIFIED", "Verify your email address before uploading (Profile → Email).")
