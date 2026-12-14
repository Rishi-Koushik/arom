"""python -m coordinator [--host 0.0.0.0] [--port 8000] [--config path] [--ssl-certfile f --ssl-keyfile f]"""
from __future__ import annotations

import argparse
import logging
import os
import re
import socket

_NAME_Q = re.compile(r"([?&](?:name|t)=)[^&\s]*")


class HideAccountNames(logging.Filter):
    """Access-log lines must never carry account names: AROM uses the user's e-mail address as the name
    (GET /api/users/salt?name=...). Share-link tokens (GET /api/share/...?t=..., CONTRACT-CHANGES #13) are hidden
    the same way. The query value is replaced; everything else in the line is kept."""

    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if isinstance(args, tuple) and len(args) >= 3 and isinstance(args[2], str) and ("name=" in args[2] or "t=" in args[2]):
            record.args = (*args[:2], _NAME_Q.sub(lambda m: m.group(1) + "<hidden>", args[2]), *args[3:])
        return True


def lan_ip() -> str:
    """This machine's LAN IP. A UDP 'connect' sends no packet; it only picks the outgoing interface."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def main() -> None:
    ap = argparse.ArgumentParser(prog="python -m coordinator", description="Backslash Zero coordinator")
    ap.add_argument("--host", default=None)
    ap.add_argument("--port", type=int, default=None)
    ap.add_argument("--config", default=None, help="extra config JSON (same as env BZ_CONFIG)")
    ap.add_argument("--ssl-certfile", default=None)
    ap.add_argument("--ssl-keyfile", default=None)
    args = ap.parse_args()

    if args.config:
        os.environ["BZ_CONFIG"] = args.config
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    import uvicorn

    from coordinator.app import create_app
    from shared.config import load_config

    cfg = load_config()
    host = args.host or cfg["coordinator"]["host"]
    port = args.port or int(cfg["coordinator"]["port"])
    https = bool(args.ssl_certfile and args.ssl_keyfile)
    scheme = "https" if https else "http"

    app = create_app(cfg)
    print(f"\n  Backslash Zero coordinator")
    print(f"  This laptop : {scheme}://localhost:{port}/")
    print(f"  On the LAN  : {scheme}://{lan_ip()}:{port}/")
    print(f"  API status  : {scheme}://localhost:{port}/api/status")
    if not https:
        print("  Note: browsers only allow encryption on https or localhost. Use --ssl-certfile/--ssl-keyfile")
        print("        for other laptops' browsers.\n")
    logging.getLogger("uvicorn.access").addFilter(HideAccountNames())
    uvicorn.run(app, host=host, port=port, ssl_certfile=args.ssl_certfile, ssl_keyfile=args.ssl_keyfile,
                log_level="info")


if __name__ == "__main__":
    main()
