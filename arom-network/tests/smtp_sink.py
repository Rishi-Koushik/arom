"""A tiny SMTP server for tests. Standard library only (Python 3.12 removed smtpd; aiosmtpd would be a new package).

In tests:
    sink = SmtpSink().start()          # 127.0.0.1, a free port: sink.port
    ... sink.messages, sink.last_code(), sink.logins ...
    sink.stop()

By hand, as a TEST mail server for a test network (prints every message it gets):
    python tests\\smtp_sink.py --port 2525
  with this in the test network's config:
    "email": {"enabled": true, "smtp_host": "127.0.0.1", "smtp_port": 2525, "security": "none",
              "from": "AROM test <arom@example.com>"}
  TEST ONLY: whoever can read its window can verify any address. A real network needs a real mail server.

Options: tls_context (TLS from the first byte, like port 465), starttls_context (offers STARTTLS),
auth=(user, password) (offers AUTH PLAIN/LOGIN once TLS is on and records what it got), refuse_rcpt (550s every
recipient).
"""
from __future__ import annotations

import argparse
import base64
import email
import email.policy
import re
import socketserver
import ssl
import threading
import time
from dataclasses import dataclass, field

CODE_RE = re.compile(r"\b([A-Z2-9]{5})-([A-Z2-9]{5})\b")


@dataclass
class Received:
    mail_from: str
    rcpt_to: list = field(default_factory=list)
    message: object = None
    raw: bytes = b""
    tls: bool = False

    @property
    def subject(self) -> str:
        return str(self.message["Subject"])

    @property
    def body(self) -> str:
        return self.message.get_body(("plain",)).get_content()

    @property
    def code(self) -> str | None:
        m = CODE_RE.search(self.body)
        return m.group(1) + m.group(2) if m else None


def _addr(arg: str) -> str:
    m = re.search(r"<([^>]*)>", arg)
    return m.group(1) if m else arg.split(":", 1)[-1].strip()


class _Handler(socketserver.StreamRequestHandler):
    def setup(self):
        self.tls = self.server.sink.tls_context is not None
        if self.tls:
            self.request = self.server.sink.tls_context.wrap_socket(self.request, server_side=True)
        super().setup()

    def finish(self):
        try:
            super().finish()
        finally:
            if isinstance(self.request, ssl.SSLSocket):   # the server only closes the plain socket it handed us
                try:
                    self.request.close()
                except OSError:
                    pass

    def _send(self, line: str) -> None:
        self.connection.sendall((line + "\r\n").encode())

    def _line(self) -> str | None:
        raw = self.rfile.readline(65536)
        return raw.decode("utf-8", "replace").rstrip("\r\n") if raw else None

    def handle(self):
        sink = self.server.sink
        self._send("220 bz-test-sink ESMTP")
        mail_from, rcpts = None, []
        while True:
            cmd = self._line()
            if cmd is None:
                return
            verb, _, arg = cmd.partition(" ")
            verb = verb.upper()
            if verb == "EHLO":
                ext = ["bz-test-sink", "8BITMIME"]
                if sink.starttls_context is not None and not self.tls:
                    ext.append("STARTTLS")
                if sink.auth and self.tls:
                    ext.append("AUTH PLAIN LOGIN")
                for i, x in enumerate(ext):
                    self._send(("250 " if i == len(ext) - 1 else "250-") + x)
            elif verb == "HELO":
                self._send("250 bz-test-sink")
            elif verb == "STARTTLS" and sink.starttls_context is not None and not self.tls:
                self._send("220 ready to start TLS")
                self.request = sink.starttls_context.wrap_socket(self.request, server_side=True)
                self.connection = self.request
                self.rfile = self.connection.makefile("rb")
                self.tls, mail_from, rcpts = True, None, []
            elif verb == "AUTH" and sink.auth and self.tls:
                mech, _, first = arg.partition(" ")
                if mech.upper() == "PLAIN":
                    if not first:
                        self._send("334 ")
                        first = self._line() or ""
                    parts = base64.b64decode(first).split(b"\0")
                    user, pw = parts[-2].decode(), parts[-1].decode()
                elif mech.upper() == "LOGIN":
                    if not first:
                        self._send("334 VXNlcm5hbWU6")
                        first = self._line() or ""
                    user = base64.b64decode(first).decode()
                    self._send("334 UGFzc3dvcmQ6")
                    pw = base64.b64decode(self._line() or "").decode()
                else:
                    self._send("504 unknown mechanism")
                    continue
                with sink.lock:
                    sink.logins.append((user, pw))
                self._send("235 2.7.0 accepted" if (user, pw) == tuple(sink.auth) else "535 5.7.8 authentication failed")
            elif verb == "MAIL":
                mail_from, rcpts = _addr(arg), []
                self._send("250 OK")
            elif verb == "RCPT":
                if sink.refuse_rcpt:
                    self._send("550 no such user here")
                else:
                    rcpts.append(_addr(arg))
                    self._send("250 OK")
            elif verb == "DATA":
                if not rcpts:
                    self._send("503 need RCPT first")
                    continue
                self._send("354 end data with <CR><LF>.<CR><LF>")
                chunks = []
                while True:
                    line = self.rfile.readline(1 << 20)
                    if not line:
                        return
                    if line in (b".\r\n", b".\n"):
                        break
                    chunks.append(line[1:] if line.startswith(b"..") else line)
                raw = b"".join(chunks)
                got = Received(mail_from, rcpts, email.message_from_bytes(raw, policy=email.policy.default), raw, self.tls)
                with sink.lock:
                    sink.messages.append(got)
                if sink.echo:
                    print(f"\n----- mail to {', '.join(rcpts)} · {got.subject}\n{got.body}", flush=True)
                self._send("250 OK: queued")
                mail_from, rcpts = None, []
            elif verb == "RSET":
                mail_from, rcpts = None, []
                self._send("250 OK")
            elif verb == "NOOP":
                self._send("250 OK")
            elif verb == "QUIT":
                self._send("221 bye")
                return
            else:
                self._send("502 command not implemented")


class _Server(socketserver.ThreadingTCPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        pass   # a client that rejects our certificate is part of the tests; stay quiet


class SmtpSink:
    def __init__(self, host: str = "127.0.0.1", port: int = 0, *, tls_context: ssl.SSLContext | None = None,
                 starttls_context: ssl.SSLContext | None = None, auth: tuple[str, str] | None = None,
                 refuse_rcpt: bool = False, echo: bool = False):
        self.host, self.port = host, port
        self.tls_context, self.starttls_context = tls_context, starttls_context
        self.auth, self.refuse_rcpt, self.echo = auth, refuse_rcpt, echo
        self.messages: list[Received] = []
        self.logins: list[tuple[str, str]] = []
        self.lock = threading.Lock()
        self._server: _Server | None = None

    def start(self) -> "SmtpSink":
        self._server = _Server((self.host, self.port), _Handler)
        self._server.sink = self
        self.port = self._server.server_address[1]
        threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        return self

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None

    def to(self, address: str) -> list[Received]:
        with self.lock:
            return [m for m in self.messages if address in m.rcpt_to]

    def last_code(self, address: str | None = None) -> str | None:
        with self.lock:
            msgs = [m for m in self.messages if address is None or address in m.rcpt_to]
        for m in reversed(msgs):
            if m.code:
                return m.code
        return None


def server_tls(cert_file, key_file) -> ssl.SSLContext:
    """A server-side TLS context for the sink, e.g. from launcher.main.make_cert()."""
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(str(cert_file), str(key_file))
    return ctx


def main() -> None:
    ap = argparse.ArgumentParser(description="TEST mail server: prints every message it receives.")
    ap.add_argument("--host", default="127.0.0.1", help="address to listen on (default 127.0.0.1)")
    ap.add_argument("--port", type=int, default=2525)
    args = ap.parse_args()
    sink = SmtpSink(args.host, args.port, echo=True).start()
    print(f"TEST mail server on {args.host}:{sink.port}. It prints every message instead of delivering it.\n"
          "TEST ONLY: whoever can read this window can verify any address. Ctrl+C to stop.", flush=True)
    try:
        while True:
            time.sleep(0.5)   # Ctrl+C works during sleep on Windows (not during Event.wait)
    except KeyboardInterrupt:
        sink.stop()


if __name__ == "__main__":
    main()
