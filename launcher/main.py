"""Module 09: one command to start, stop or reset the demo (launcher README). Stdlib only
(`cryptography` only for --https)."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import socket
import ssl
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
PORT = 8000

# The demo hosts. A/B/C are the three shifts that cover 24 h; the rest are spares for repairs.
# No always-on host: it would grab a copy of every file and hide the "different hours" idea.
PROFILES = [
    {"port": 9001, "name": "Lab-PC-A", "owner": "Ravi", "device": "desktop", "schedule": "morning", "gb": 20},
    {"port": 9002, "name": "Hostel-Laptop-B", "owner": "Sana", "device": "laptop", "schedule": "evening", "gb": 10},
    {"port": 9003, "name": "Library-Desktop-C", "owner": "Arjun", "device": "desktop", "schedule": "night", "gb": 20},
    {"port": 9004, "name": "Faculty-PC-D", "owner": "Meera", "device": "desktop", "schedule": "office", "gb": 15},
    {"port": 9005, "name": "Student-Laptop-E", "owner": "Kiran", "device": "laptop", "schedule": "student", "gb": 8},
    {"port": 9006, "name": "Old-Phone-F", "owner": "Divya", "device": "phone", "schedule": "night", "gb": 4},
    {"port": 9007, "name": "Lab-PC-G", "owner": "Farhan", "device": "desktop", "schedule": "lab", "gb": 20},
    {"port": 9008, "name": "Spare-Laptop-H", "owner": "Hima", "device": "laptop", "schedule": "morning", "gb": 10},
    {"port": 9009, "name": "Spare-Desktop-I", "owner": "Isha", "device": "desktop", "schedule": "evening", "gb": 10},
]

IS_WIN = os.name == "nt"


def lan_ip() -> str:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))  # picks the outgoing interface; no packet is sent
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


# ---------------------------------------------------------------- reset

def safe_reset(path: Path, root: Path = ROOT) -> Path:
    """Delete and recreate `path`, but ONLY if it is exactly ROOT/data."""
    target = Path(path).resolve()
    allowed = (Path(root) / "data").resolve()
    if target != allowed:
        raise ValueError(f"refusing to reset {target}: only {allowed} may be reset")
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)
    return target


# ---------------------------------------------------------------- TLS

def make_cert(tls_dir: Path, ip: str) -> tuple[Path, Path]:
    import datetime
    import ipaddress

    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    tls_dir.mkdir(parents=True, exist_ok=True)
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Backslash Zero coordinator")])
    sans = [x509.DNSName("localhost"), x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]
    if ip != "127.0.0.1":
        sans.append(x509.IPAddress(ipaddress.ip_address(ip)))
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now - datetime.timedelta(minutes=5))
            .not_valid_after(now + datetime.timedelta(days=30))
            .add_extension(x509.SubjectAlternativeName(sans), critical=False)
            .sign(key, hashes.SHA256()))
    cert_p, key_p = tls_dir / "cert.pem", tls_dir / "key.pem"
    cert_p.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_p.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                        serialization.NoEncryption()))
    return cert_p, key_p


# ---------------------------------------------------------------- commands

def coordinator_cmd(args, cert=None) -> list[str]:
    cmd = [sys.executable, "-m", "coordinator", "--port", str(args.port)]
    if cert:
        cmd += ["--ssl-certfile", str(cert[0]), "--ssl-keyfile", str(cert[1])]
    return cmd


def provider_cmd(p: dict, coord_url: str, insecure_tls: bool = False, advertise: str = "127.0.0.1") -> list[str]:
    n = p["port"] - 9000
    cmd = [sys.executable, "-m", "provider", "--coordinator", coord_url, "--port", str(p["port"]),
           "--data-dir", str(Path("data") / "providers" / f"p{n}"), "--name", p["name"], "--owner", p["owner"],
           "--device", p["device"], "--capacity-gb", str(p["gb"]), "--schedule", p["schedule"],
           "--advertise-host", advertise, "--yes"]
    if insecure_tls:
        cmd.append("--insecure-tls")
    return cmd


def teammate_cmd(coord_url: str, https: bool) -> str:
    return (f"python -m provider --coordinator {coord_url} --port 9001 --data-dir data/providers/mine"
            + (" --insecure-tls" if https else ""))


# ---------------------------------------------------------------- process management

class Children:
    def __init__(self):
        self.procs: list[tuple[str, subprocess.Popen, object]] = []

    def start(self, name: str, cmd: list[str], env: dict) -> subprocess.Popen:
        logs = DATA / "logs"
        logs.mkdir(parents=True, exist_ok=True)
        log = open(logs / f"{name}.log", "ab")
        flags = subprocess.CREATE_NEW_PROCESS_GROUP if IS_WIN else 0
        proc = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT, creationflags=flags,
                                start_new_session=not IS_WIN)
        self.procs.append((name, proc, log))
        return proc

    def stop(self) -> None:
        for _, p, _ in self.procs:
            if p.poll() is None:
                try:
                    p.terminate()
                except OSError:
                    pass
        deadline = time.time() + 5
        for _, p, log in self.procs:
            try:
                p.wait(timeout=max(0.1, deadline - time.time()))
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
            log.close()
        self.procs.clear()


def get_json(url: str, ctx: ssl.SSLContext | None = None, timeout: float = 2.0):
    with urllib.request.urlopen(url, timeout=timeout, context=ctx) as r:
        return json.loads(r.read())


def wait_for(fn, timeout: float, every: float = 0.3) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        try:
            if fn():
                return True
        except Exception:
            pass
        time.sleep(every)
    return False


def tail(path: Path, n: int = 20) -> str:
    try:
        return "\n".join(path.read_text(encoding="utf-8", errors="replace").splitlines()[-n:])
    except OSError:
        return "(no log)"


def status_line(base: str, ctx) -> str:
    net = get_json(f"{base}/api/network", ctx)
    provs = net["providers"]
    online = sum(1 for p in provs if p["status"] == "online")
    c = net["counters"]
    sim = net["clock"]["sim_now"][:16].replace("T", " ")
    return (f"[{time.strftime('%H:%M:%S')}] sim {sim} | hosts on {online}/{len(provs)} | files {c['files']} | "
            f"repairs {c['repairs_done']} | audits ok {c['audits_passed']} fail {c['audits_failed']}")


# ---------------------------------------------------------------- main

def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="python run.py", description="Backslash Zero: start everything")
    ap.add_argument("--providers", type=int, default=6, help="demo hosts to start locally (1–9)")
    ap.add_argument("--speed", type=float, default=None, help="clock speed override (sim seconds per real second)")
    ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--lan", action="store_true", help="coordinator only; prints the command for teammates")
    ap.add_argument("--https", action="store_true", help="self-signed HTTPS (browsers on other laptops can encrypt)")
    ap.add_argument("--real", action="store_true",
                    help="real mode: demo_mode off, so the clock is real IST time and demo buttons are refused")
    ap.add_argument("--reset", action="store_true", help="delete ROOT/data")
    ap.add_argument("--yes", action="store_true", help="don't ask before --reset")
    ap.add_argument("--dry-run", action="store_true", help="print the commands only")
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(line_buffering=True)  # status lines show up immediately, even when redirected
    except (AttributeError, ValueError):
        pass
    if not 1 <= args.providers <= len(PROFILES):
        sys.exit(f"--providers must be 1–{len(PROFILES)}")

    if args.reset:
        if not args.yes and input(f"Delete everything in {DATA}? (y/n) ").strip().lower() != "y":
            print("Nothing deleted.")
            return
        try:
            print(f"Reset {safe_reset(DATA)}")
        except PermissionError:
            sys.exit("Couldn't delete: a running run.py or coordinator is still using data/. Stop it first.")
        return

    ip = lan_ip()
    scheme = "https" if args.https else "http"
    local_url = f"{scheme}://127.0.0.1:{args.port}"
    lan_url = f"{scheme}://{ip}:{args.port}"
    env = dict(os.environ)
    env["PYTHONUNBUFFERED"] = "1"
    if args.speed is not None or args.real:
        run_cfg = DATA / "run-config.json"
        over = {"clock": {"speed": args.speed}} if args.speed is not None else {}
        if args.real:
            over["demo_mode"] = False  # the coordinator then forces speed 1 (CONTRACT §3)
        if not args.dry_run:
            DATA.mkdir(parents=True, exist_ok=True)
            run_cfg.write_text(json.dumps(over), encoding="utf-8")
        env["BZ_CONFIG"] = str(run_cfg)

    cert = (DATA / "tls" / "cert.pem", DATA / "tls" / "key.pem") if args.https else None
    coord = coordinator_cmd(args, cert)
    provs = [] if args.lan else [provider_cmd(p, local_url, args.https) for p in PROFILES[:args.providers]]

    if args.dry_run:
        if args.speed is not None:
            print(f"(set BZ_CONFIG={env['BZ_CONFIG']} with clock.speed={args.speed})")
        if args.real:
            print(f"(set BZ_CONFIG={env['BZ_CONFIG']} with demo_mode=false: real IST clock, no demo buttons)")
        print(" ".join(coord))
        for c in provs:
            print(" ".join(c))
        if args.lan:
            print(f"\nTeammates run:\n  {teammate_cmd(lan_url, args.https)}")
        return

    if args.https:
        cert = make_cert(DATA / "tls", ip)
        coord = coordinator_cmd(args, cert)
        print("HTTPS on: browsers will warn about the self-signed certificate once; accept it to continue.")
    tls_ctx = ssl._create_unverified_context() if args.https else None

    kids = Children()

    def shutdown(*_):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, shutdown)
    if IS_WIN and hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, shutdown)  # Ctrl+Break, or a test harness stopping us cleanly
    try:
        print("Starting coordinator…")
        kids.start("coordinator", coord, env)
        if not wait_for(lambda: get_json(f"{local_url}/api/clock", tls_ctx), 20):
            print("The coordinator didn't start. Last log lines:\n" + tail(DATA / "logs" / "coordinator.log"))
            return
        if provs:
            print(f"Starting {len(provs)} demo hosts…")
            for p, cmd in zip(PROFILES, provs):
                kids.start(p["name"], cmd, env)
            want = {p["name"] for p in PROFILES[:args.providers]}
            if not wait_for(lambda: want <= {p["name"] for p in get_json(f"{local_url}/api/providers",
                                                                           tls_ctx)["providers"]}, 20):
                print("Not every host registered in 20 s; see data/logs/<host>.log")
        print(f"\n  Coordinator : {local_url}/   (LAN: {lan_url}/)")
        print(f"  API docs    : {local_url}/api/docs")
        print(f"  Logs        : {DATA / 'logs'}")
        print("  Mode        : " + ("REAL (real IST clock, demo buttons refused)" if args.real
                                   else "demo (simulated clock; add --real for a real network)"))
        if args.lan:
            print(f"\n  On each teammate laptop (same Wi-Fi), from the project folder run:\n"
                  f"    {teammate_cmd(lan_url, args.https)}\n"
                  "  Allow Python through Windows Firewall on PRIVATE networks when asked.\n"
                  "  Prefer a phone hotspot over venue Wi-Fi (venue Wi-Fi often blocks device-to-device traffic).")
        if not args.no_browser:
            for page in ("", "dashboard/"):
                folder = ROOT / ("webapp" if page == "" else "dashboard")
                if (folder / "index.html").exists():
                    webbrowser.open(f"{scheme}://localhost:{args.port}/{page}")
        print("\nRunning. Ctrl+C stops everything.\n")
        while True:
            for name, p, _ in kids.procs:
                if p.poll() is not None and name == "coordinator":
                    print("The coordinator stopped. Last log lines:\n" + tail(DATA / "logs" / "coordinator.log"))
                    return
            try:
                print(status_line(local_url, tls_ctx))
            except Exception as e:
                print(f"(status unavailable: {type(e).__name__})")
            time.sleep(10)
    except KeyboardInterrupt:
        print("\nStopping…")
    finally:
        kids.stop()
        print("All stopped.")
