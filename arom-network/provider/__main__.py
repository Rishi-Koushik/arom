"""python -m provider --coordinator http://<C-ip>:8000 --port 9001 --data-dir data/providers/p1 [options]

First run creates the host account (asks for the device's usage hours); later runs reuse provider.json.
Standard library only.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import socket
import sys
import time
from pathlib import Path

from placement import validate_schedule
from provider.agent import Agent, api, auto_host

ROOT = Path(__file__).resolve().parent.parent
DEVICES = ("laptop", "desktop", "phone", "server")


def lan_ip() -> str:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))  # no packet is sent; this only picks the outgoing interface
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def presets(coordinator: str) -> dict:
    try:
        code, body = api(coordinator, "GET", "/api/presets", timeout=3.0)
        if code == 200 and body:
            return body
    except Exception:
        pass
    path = ROOT / "shared" / "presets.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def ask(prompt: str, default: str | None = None) -> str:
    sfx = f" [{default}]" if default else ""
    while True:
        try:
            v = input(f"{prompt}{sfx}: ").strip()
        except EOFError:
            v = ""
        if v or default is not None:
            return v or default
        print("  (needed)")


def parse_schedule(spec: str, coordinator: str) -> dict:
    """preset key | JSON | 'text:<plain words>'"""
    spec = spec.strip()
    pre = presets(coordinator)
    if spec in pre:
        return validate_schedule(pre[spec])
    if spec.startswith("{"):
        return validate_schedule(json.loads(spec))
    if spec.lower().startswith("text:"):
        code, body = api(coordinator, "POST", "/api/ai/parse-schedule", {"text": spec[5:]}, timeout=20.0)
        if code == 501:
            raise ValueError("the coordinator has no AI module; pick a preset or give JSON")
        if code != 200:
            raise ValueError(body.get("error", {}).get("message", f"HTTP {code}"))
        return validate_schedule(body["schedule"])
    raise ValueError(f"unknown schedule {spec!r}: use a preset ({', '.join(pre)}), JSON, or 'text:...'")


def ask_schedule(coordinator: str) -> dict:
    pre = presets(coordinator)
    keys = list(pre)
    print("\nWhen is this device usually ON and connected?")
    for i, k in enumerate(keys, 1):
        print(f"  {i}. {pre[k]['label']}  ({k})")
    print(f"  {len(keys) + 1}. Custom hours")
    print(f"  {len(keys) + 2}. Describe in words (AI)")
    while True:
        choice = ask("Choose", "1")
        try:
            n = int(choice)
        except ValueError:
            n = keys.index(choice) + 1 if choice in keys else -1
        try:
            if 1 <= n <= len(keys):
                return validate_schedule(pre[keys[n - 1]])
            if n == len(keys) + 1:
                days = ask("Days (e.g. mon,tue,wed or *)", "*")
                start = ask("Start (HH:MM)", "09:00")
                end = ask("End (HH:MM; earlier than start = overnight)", "18:00")
                d = ["*"] if days.strip() == "*" else [x.strip() for x in days.split(",") if x.strip()]
                return validate_schedule({"windows": [{"days": d, "start": start, "end": end}]})
            if n == len(keys) + 2:
                s = parse_schedule("text:" + ask("Describe your hours"), coordinator)
                if ask(f"Understood: {s['label']}. OK? (y/n)", "y").lower().startswith("y"):
                    return s
                continue
        except ValueError as e:
            print(f"  {e}")
            continue
        print("  pick a number from the list")


def create_account(args, data_dir: Path) -> dict:
    interactive = not args.yes
    name = args.name or (ask("Device name", socket.gethostname()) if interactive else socket.gethostname())
    owner = args.owner or (ask("Owner name", name) if interactive else name)
    device = args.device or (ask(f"Device type ({'/'.join(DEVICES)})", "laptop") if interactive else "laptop")
    if device not in DEVICES:
        sys.exit(f"device must be one of {', '.join(DEVICES)}")
    cap_gb = args.capacity_gb if args.capacity_gb is not None else (
        float(ask("Space to offer (GB)", "10")) if interactive else 10.0)
    if args.schedule:
        try:
            schedule = parse_schedule(args.schedule, args.coordinator)
        except ValueError as e:
            sys.exit(f"schedule: {e}")
    elif interactive:
        schedule = ask_schedule(args.coordinator)
    else:
        sys.exit("--schedule is required with --yes")
    adv = args.advertise_host or "auto"
    if adv == "relay":  # CONTRACT-CHANGES #11: no address; the network reaches this device through its relay
        url = "relay"
    else:
        host = (auto_host(args.coordinator) or lan_ip()) if adv == "auto" else adv
        url = (f"http://[{host}]:{args.port}" if ":" in host and not host.startswith("[")
               else f"http://{host}:{args.port}")
    # CONTRACT-CHANGES #10 (I3): a network that needs a key gets it from env BZ_NETWORK_KEY (never a flag, so it
    # doesn't show in the process list). It's only sent to register and never saved in provider.json.
    key = os.environ.get("BZ_NETWORK_KEY", "")
    code, body = api(args.coordinator, "POST", "/api/providers/register", {
        "name": name, "owner_name": owner, "device_type": device, "url": url,
        "capacity_bytes": int(cap_gb * 1e9), "schedule": schedule}, timeout=10.0,
        headers={"X-Network-Key": key} if key else None)
    if code == 403 and ((body or {}).get("error") or {}).get("code") == "BAD_NETWORK_KEY":
        sys.exit("registration failed: this network needs its network key. Set env BZ_NETWORK_KEY to the key "
                 "the network's owner gave you" + (" (the one set now is wrong)." if key else "."))
    if code != 201:
        sys.exit(f"registration failed: HTTP {code} {body}")
    url = body.get("url") or url  # relay hosts get relay://<id> back
    identity = {"provider_id": body["provider_id"], "provider_token": body["provider_token"], "name": name,
                "owner_name": owner, "device_type": device, "coordinator": args.coordinator, "url": url,
                "port": args.port, "schedule": body["schedule"], "capacity_bytes": int(cap_gb * 1e9)}
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "provider.json").write_text(json.dumps(identity, indent=2), encoding="utf-8")
    print(f"Registered '{name}' as host {body['provider_id']} ({body['schedule']['label']}). Reachable at {url}")
    return identity


def apply_changes(args, identity: dict, ident_path: Path, data_dir: Path) -> dict:
    """A restart with a new --schedule or --capacity-gb updates this host instead of ignoring it.
    Hours go to the network first (PUT /api/providers/{id}/schedule) and are saved here only if it accepts
    them, so the agent and the coordinator never disagree about when this device should be on.
    Space is saved here; the next heartbeat reports it. Space below what's already stored is refused."""
    changed = False
    if args.schedule:
        try:
            want = parse_schedule(args.schedule, args.coordinator)
        except ValueError as e:
            sys.exit(f"schedule: {e}")
        if want != identity.get("schedule"):
            try:
                code, body = api(args.coordinator, "PUT", f"/api/providers/{identity['provider_id']}/schedule",
                                 {"schedule": want}, token=identity["provider_token"], timeout=10.0)
            except (OSError, ValueError) as e:
                code, body = 0, {"error": {"message": f"network unreachable ({type(e).__name__})"}}
            if code == 200 and isinstance(body, dict) and isinstance(body.get("schedule"), dict):
                identity["schedule"] = body["schedule"]
                changed = True
                print(f"Hours changed to: {body['schedule'].get('label') or 'custom hours'}")
            else:
                why = ((body or {}).get("error") or {}).get("message") if isinstance(body, dict) else None
                old = (identity.get("schedule") or {}).get("label") or "the old hours"
                print(f"Hours NOT changed (HTTP {code}{': ' + why if why else ''}). Still using {old}.")
    if args.capacity_gb is not None:
        cap = int(args.capacity_gb * 1e9)
        if cap != int(identity.get("capacity_bytes") or 0):
            replicas = data_dir / "replicas"
            used = sum(p.stat().st_size for p in replicas.glob("*.bz1")) if replicas.is_dir() else 0
            if cap <= 0 or cap < used:
                print(f"Space NOT changed: {args.capacity_gb:g} GB is less than the {used / 1e9:.3g} GB "
                      "already stored here.")
            else:
                identity["capacity_bytes"] = cap
                changed = True
                print(f"Space offered changed to {args.capacity_gb:g} GB.")
    if changed:
        ident_path.write_text(json.dumps(identity, indent=2), encoding="utf-8")
    return identity


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="python -m provider", description="Backslash Zero host agent")
    ap.add_argument("--coordinator", default=None, help="e.g. http://192.168.1.10:8000")
    ap.add_argument("--port", type=int, default=None)
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--name")
    ap.add_argument("--owner")
    ap.add_argument("--device", choices=DEVICES)
    ap.add_argument("--capacity-gb", type=float)
    ap.add_argument("--schedule", help="preset key, schedule JSON, or 'text:weekdays 9 to 6'")
    ap.add_argument("--advertise-host", default="auto",
                    help="address the coordinator and owners use to reach this device. Default 'auto': the IP this "
                         "device uses to reach the coordinator, checked again before every heartbeat, so a new "
                         "Wi-Fi address is picked up by itself. Give an IP to pin it. 'relay': nothing can reach "
                         "this device (home Wi-Fi, mobile data, a different network from the coordinator), so it "
                         "connects out to the coordinator and fetches its work; nothing listens to the outside.")
    ap.add_argument("--no-enforce-schedule", action="store_true", help="stay on 24 h (testing only)")
    ap.add_argument("--yes", action="store_true", help="non-interactive (all values from flags)")
    ap.add_argument("--exit", action="store_true", help="leave the network gracefully")
    ap.add_argument("--heartbeat-s", type=float, default=3.0)
    ap.add_argument("--insecure-tls", action="store_true",
                    help="accept the coordinator's self-signed HTTPS certificate (python run.py --https)")
    args = ap.parse_args(argv)
    if args.insecure_tls:
        import ssl

        from provider import agent as agent_mod
        agent_mod.SSL_CONTEXT = ssl._create_unverified_context()

    data_dir = Path(args.data_dir)
    if not data_dir.is_absolute():
        data_dir = Path.cwd() / data_dir
    data_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s: %(message)s",
                        handlers=[logging.StreamHandler(), logging.FileHandler(data_dir / "provider.log",
                                                                               encoding="utf-8")])
    ident_path = data_dir / "provider.json"
    identity = json.loads(ident_path.read_text(encoding="utf-8")) if ident_path.exists() else None
    args.coordinator = (args.coordinator or (identity or {}).get("coordinator") or "").rstrip("/")
    if not args.coordinator:
        sys.exit("--coordinator is required the first time")

    if args.exit:
        if not identity:
            sys.exit("this data folder has no host account")
        code, body = api(args.coordinator, "POST", f"/api/providers/{identity['provider_id']}/exit",
                         token=identity["provider_token"])
        print("Leaving the network: the coordinator is moving your copies to other devices." if code == 200
              else f"exit failed: HTTP {code} {body}")
        return

    if identity is None:
        if args.port is None:
            sys.exit("--port is required the first time")
        identity = create_account(args, data_dir)
    else:
        identity = apply_changes(args, identity, ident_path, data_dir)
    port = args.port or int(identity.get("port") or identity["url"].rsplit(":", 1)[-1])
    if args.coordinator != identity.get("coordinator") or port != identity.get("port"):
        identity["coordinator"] = args.coordinator
        identity["port"] = port  # a restart on another --port is an address change too (#9): keep it
        ident_path.write_text(json.dumps(identity, indent=2), encoding="utf-8")

    agent = Agent(data_dir, identity, args.coordinator, port, enforce_schedule=not args.no_enforce_schedule,
                  heartbeat_s=args.heartbeat_s, advertise=args.advertise_host or "auto")
    agent.start()
    print(f"Host '{identity['name']}' running. Status page: http://localhost:{port}/  (Ctrl+C to stop)")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        agent.stop()


if __name__ == "__main__":
    main()
