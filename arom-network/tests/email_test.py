"""Email verification end to end (CONTRACT-CHANGES #7): a real coordinator process, 3 real hosts and a local test
mail server that needs STARTTLS (certificate checked) and a login.

  python tests\\email_test.py        (ports 8460, 9461-9463; ~1 min)

Checks policy (a), codes, a poisoned Host header, a mail server that goes away (as when the internet is cut), a
coordinator restart, and that the coordinator's own log (access log included) never shows an address, a code or the
SMTP login.
"""
from __future__ import annotations

import json
import os
import secrets
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import ROOT, Client, System  # noqa: E402
from smtp_sink import SmtpSink, server_tls  # noqa: E402

sys.path.insert(0, str(ROOT))
from launcher.main import make_cert  # noqa: E402

RESULTS: list[bool] = []


def check(ok, what, detail=""):
    RESULTS.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {what}" + (f"  ({detail})" if detail else ""), flush=True)


def call(c: Client, method: str, path: str, **kw):
    return c.http.request(method, path, headers={**c._h(), **kw.pop("headers", {})}, **kw)


def upload_status(c: Client, data: bytes, name: str) -> tuple[int, str, dict | None]:
    try:
        info = c.upload(data, name)
        return 201, "", info
    except RuntimeError as e:   # "upload failed: <status> <body>"
        parts = str(e).split(" ", 3)
        return int(parts[2]), parts[3] if len(parts) > 3 else "", None


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="bz-mail-"))
    cert, key = make_cert(tmp / "tls", "127.0.0.1")
    smtp_user, smtp_pw = "smtp-user-" + secrets.token_hex(4), "smtp-pass-" + secrets.token_hex(8)
    sink = SmtpSink(starttls_context=server_tls(cert, key), auth=(smtp_user, smtp_pw)).start()
    mail_cfg = {"enabled": False, "smtp_host": "127.0.0.1", "smtp_port": sink.port, "security": "starttls",
                "ca_file": str(cert), "from": "AROM test <arom@example.com>", "timeout_s": 5}
    s = System(n_providers=3, port=8460, base_port=9460, extra_config={"email": mail_cfg})
    s.env.update(BZ_SMTP_USER=smtp_user, BZ_SMTP_PASSWORD=smtp_pw)
    codes: list[str] = []
    try:
        s.start()
        old = Client(s.base)
        old.signup("old@example.com", "old-password-123")
        check(upload_status(old, b"made before email was on", "old.txt")[0] == 201, "email off: uploads work as before")

        # The owner turns verification on (config + restart).
        s.stop_coordinator()
        cfg = json.loads((s.tmp / "cfg.json").read_text(encoding="utf-8"))
        cfg["email"]["enabled"] = True
        (s.tmp / "cfg.json").write_text(json.dumps(cfg), encoding="utf-8")
        s.start_coordinator()

        old.login("old@example.com", "old-password-123")
        me = call(old, "GET", "/api/users/me").json()
        check(not me["email_required"] and upload_status(old, b"still fine", "old2.txt")[0] == 201,
              "policy (a): an older account isn't asked to verify and keeps uploading")

        new = Client(s.base)
        new.signup("new.person@example.com", "new-password-123")
        st, body, _ = upload_status(new, b"too early", "early.txt")
        check(st == 403 and "EMAIL_NOT_VERIFIED" in body, "a new account can't upload before verifying", st)

        r = call(new, "POST", "/api/users/email/start", json={"email": "New.Person@example.com"},
                 headers={"Host": "evil.example:666"})
        mails = sink.to("new.person@example.com")
        check(r.status_code == 202 and len(mails) == 1, "code sent through the test relay", r.status_code)
        mail = mails[0] if mails else None
        check(mail is not None and mail.tls and sink.logins == [(smtp_user, smtp_pw)],
              "relay reached over STARTTLS with a checked certificate, then logged in")
        check(mail is not None and "http" not in mail.body.lower() and "evil" not in mail.raw.decode("utf-8", "replace"),
              "the email has no link, so a poisoned Host header changes nothing")
        code = mail.code if mail else ""
        codes.append(code)

        bad = call(new, "POST", "/api/users/email/verify", json={"code": "ABCDEFGHJK"})
        ok = call(new, "POST", "/api/users/email/verify", json={"code": code})
        again = call(new, "POST", "/api/users/email/verify", json={"code": code})
        check((bad.status_code, ok.status_code, again.status_code) == (400, 200, 400),
              "wrong code refused, right code works once", (bad.status_code, ok.status_code, again.status_code))
        st, _, info = upload_status(new, b"hello after verifying", "after.txt")
        got = new.download(info["file_id"])[0] if info else b""
        check(st == 201 and got == b"hello after verifying", "after verifying: upload and download work")

        sink.stop()   # the mail server (or the internet) is gone
        other = Client(s.base)
        other.signup("other@example.com", "other-password-123")
        r = call(other, "POST", "/api/users/email/start", json={"email": "other@example.com"})
        me = call(other, "GET", "/api/users/me").json()
        check(r.status_code == 503 and r.json()["error"]["code"] == "EMAIL_UNAVAILABLE" and not me["email_verified"],
              "no mail server: an honest 503 and the address stays unverified", r.status_code)
        new.login("new.person@example.com", "new-password-123")
        st, _, info = upload_status(new, b"no internet needed", "offline.txt")
        got = new.download(info["file_id"])[0] if info else b""
        check(st == 201 and got == b"no internet needed", "a verified account signs in and works with no mail server")

        s.stop_coordinator()
        s.start_coordinator()
        new.login("new.person@example.com", "new-password-123")
        me = call(new, "GET", "/api/users/me").json()
        check(me["email_verified"] and me["email_hint"] == "n***@example.com", "verification survives a restart")

        log = (s.tmp / "logs" / "coordinator.log").read_text(encoding="utf-8", errors="replace")
        check("/api/users/email/verify" in log and "name=<hidden>" in log, "the access log is on (so the next check means something)")
        leaks = [x for x in (smtp_user, smtp_pw, code, f"{code[:5]}-{code[5:]}", "@example.com", "new.person")
                 if x and x in log]
        check(not leaks, "the coordinator's log has no address, code or SMTP login", ", ".join(leaks) or "clean")
        stored = b"".join(p.read_bytes() for p in s.data.glob("coordinator.db*"))
        check(code and code.encode() not in stored, "the database holds only the code's hash")
    finally:
        sink.stop()
        s.stop()
    print(f"\n{sum(RESULTS)}/{len(RESULTS)} checks passed")
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
