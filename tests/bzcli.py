"""bzcli: a command-line user app (role A) until the real front end is wired up.

It encrypts on THIS device with the same keys and BZ1 format as the browser (webcrypto/reference), so the
coordinator and hosts only ever see ciphertext. It keeps a local location record of where each file is stored
(CONTRACT-CHANGES #1/#2) in ~/.bz-cli/locations.json.

  python tests\\bzcli.py --server http://192.168.1.10:8000 signup asha
  python tests\\bzcli.py login asha
  python tests\\bzcli.py upload report.pdf photo.jpg
  python tests\\bzcli.py list
  python tests\\bzcli.py where <file_id>          which devices hold it (from the server + your local record)
  python tests\\bzcli.py download <file_id> [--out folder]
  python tests\\bzcli.py verify <file_id>
  python tests\\bzcli.py changes                  what moved while you were away
  python tests\\bzcli.py delete <file_id>
  python tests\\bzcli.py hosts                    every host: hours, status, copies
  python tests\\bzcli.py recovery-kit [--out f]    save your keys to a file: your way back in if you forget the password
  python tests\\bzcli.py recover <kit.json>        log in with a recovery kit instead of the password

If the coordinator is down, `download` fetches the copy straight from a host in your location record
(proving it's yours with the file's read key) and decrypts it here. `download --direct` forces that.

The password is asked each time it's needed (or set env BZ_PASSWORD for scripts). It is never stored or sent.
"""
from __future__ import annotations

import argparse
import base64
import getpass
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import httpx  # noqa: E402

from helpers import Client, bz  # noqa: E402

HOME = Path(os.environ.get("BZ_CLI_HOME", Path.home() / ".bz-cli"))
SESSION = HOME / "session.json"
LOCATIONS = HOME / "locations.json"


def load(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def save(path: Path, data) -> None:
    HOME.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def password(prompt="Password: ") -> str:
    return os.environ.get("BZ_PASSWORD") or getpass.getpass(prompt)


def record_locations(infos: list[dict], last_id: int | None = None) -> None:
    """Location record on device A: per file, which devices hold it and their addresses."""
    rec = load(LOCATIONS, {"files": {}, "since": None})
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    for f in infos:
        rec["files"][f["file_id"]] = {"updated": now, "enc_name": f.get("enc_name"), "sha256": f.get("sha256"),
                                      "holders": [
            {k: h.get(k) for k in ("provider_id", "name", "device_type", "url", "replica_status")}
            for h in f["holders"]]}
    if last_id is not None:
        rec["since"] = last_id
    save(LOCATIONS, rec)


def keys_for(sess: dict, c: Client) -> tuple[str, bytes]:
    """(auth_key_b64, enc_key): from the recovery kit if one is in use, else from the password + salt."""
    if sess.get("kit"):
        kit = load(Path(sess["kit"]), None)
        if not kit:
            sys.exit(f"recovery kit {sess['kit']} is missing")
        return kit["auth_key_b64"], base64.b64decode(kit["enc_key_b64"])
    salt = sess.get("salt")
    if not salt:
        try:
            salt = c.http.get("/api/users/salt", params={"name": sess["name"]}).json()["salt"]
        except httpx.HTTPError:
            sys.exit("the coordinator is unreachable and this device has no saved salt: log in once while it's up")
    c.salt = salt
    keys = bz.derive_user_keys(password(f"Password for {sess['name']}: "), salt)
    return keys["auth_key_b64"], keys["enc_key"]


def client(args, need_keys: bool) -> Client:
    sess = load(SESSION, {})
    server = args.server or sess.get("server")
    if not server:
        sys.exit("give --server http://<coordinator-ip>:8000 the first time")
    c = Client(server, verify_tls=not args.insecure)
    c.offline = False
    if args.cmd in ("signup", "login", "recover"):
        return c
    if not sess.get("token"):
        sys.exit("log in first: bzcli login <name>")
    c.token, c.user_id = sess["token"], sess["user_id"]
    if need_keys:
        auth, enc = keys_for(sess, c)
        try:
            c.login_with_keys(sess["name"], auth, enc)  # re-derives enc_key locally
        except httpx.HTTPStatusError:
            sys.exit("wrong password (or recovery kit)")
        except httpx.HTTPError:
            if args.cmd != "download":
                sys.exit("the coordinator is unreachable; only `download` works without it")
            c.enc_key, c.offline = enc, True
    return c


def catch_up(c: Client) -> None:
    """Fetch location changes since the last check; save locations FIRST, then the marker."""
    rec = load(LOCATIONS, {"files": {}, "since": None})
    moved = []
    while True:
        ch = c.location_changes(rec.get("since"))
        if ch["files"]:
            record_locations(ch["files"])
        for x in ch["changes"]:
            if x["type"] == "repair.done":
                moved.append(x["data"]["file_id"])
        rec = load(LOCATIONS, {"files": {}, "since": None})
        rec["since"] = ch["last_id"]
        save(LOCATIONS, rec)
        if not ch.get("more"):
            break
    if moved:
        print(f"While you were away: {len(moved)} cop{'y' if len(moved) == 1 else 'ies'} moved to another "
              f"device (files: {', '.join(m[:8] for m in moved)})")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="bzcli", description="Backslash Zero command-line user app")
    ap.add_argument("--server", help="coordinator URL, e.g. http://192.168.1.10:8000 (remembered)")
    ap.add_argument("--insecure", action="store_true", help="accept a self-signed HTTPS certificate")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("signup", "login"):
        sub.add_parser(name).add_argument("name")
    kit = sub.add_parser("recovery-kit")
    kit.add_argument("--out", default=None)
    sub.add_parser("recover").add_argument("kit")
    up = sub.add_parser("upload")
    up.add_argument("files", nargs="+")
    sub.add_parser("list")
    for name in ("where", "verify", "delete"):
        sub.add_parser(name).add_argument("file_id")
    dl = sub.add_parser("download")
    dl.add_argument("file_id")
    dl.add_argument("--out", default=".")
    dl.add_argument("--direct", action="store_true", help="skip the coordinator; fetch straight from a host")
    sub.add_parser("changes")
    sub.add_parser("hosts")
    args = ap.parse_args(argv)

    if args.cmd in ("signup", "login"):
        c = client(args, False)
        pw = password("Choose a password: " if args.cmd == "signup" else "Password: ")
        try:
            (c.signup if args.cmd == "signup" else c.login)(args.name, pw)
        except httpx.HTTPStatusError as e:
            # One message for an unknown name and a wrong password: the coordinator doesn't say which (#8)
            known = {401: "wrong name or password", 409: f"the name {args.name} is taken: log in instead"}
            if e.response.status_code in known:
                sys.exit(known[e.response.status_code])
            raise
        save(SESSION, {"server": str(c.http.base_url).rstrip("/"), "name": args.name, "token": c.token,
                       "user_id": c.user_id, "salt": c.salt})
        print(f"{'Signed up' if args.cmd == 'signup' else 'Logged in'} as {args.name}. Keys stay on this device.")
        catch_up(c)
        return

    if args.cmd == "recover":
        k = load(Path(args.kit), None)
        if not k or "enc_key_b64" not in k:
            sys.exit(f"{args.kit} isn't a recovery kit")
        c = Client(args.server or k["server"], verify_tls=not args.insecure)
        try:
            c.login_with_keys(k["name"], k["auth_key_b64"], base64.b64decode(k["enc_key_b64"]))
        except httpx.HTTPStatusError:
            sys.exit("this recovery kit doesn't match the account")
        save(SESSION, {"server": str(c.http.base_url).rstrip("/"), "name": k["name"], "token": c.token,
                       "user_id": c.user_id, "salt": k.get("salt"), "kit": str(Path(args.kit).resolve())})
        print(f"Logged in as {k['name']} with the recovery kit. All your files are readable again.")
        catch_up(c)
        return

    if args.cmd == "hosts":
        c = client(args, False)
        for p in c.http.get("/api/providers").json()["providers"]:
            print(f"{p['name']:<20} {p['schedule_label']:<30} {p['status']:<18} copies {p['replicas']:<3} "
                  f"{p['url']}")
        return

    need_keys = args.cmd in ("upload", "list", "download", "where", "recovery-kit")
    c = client(args, need_keys)
    if args.cmd == "download" and args.direct:
        c.offline = True
    if not c.offline:
        catch_up(c)

    if args.cmd == "upload":
        infos = []
        for f in args.files:
            data = Path(f).read_bytes()
            t = time.perf_counter()
            info = c.upload(data, Path(f).name)
            infos.append(info)
            where = ", ".join(f"{h['name']} ({h['status']})" for h in info["holders"])
            print(f"✓ {Path(f).name}: {len(data):,} bytes → id {info['file_id']}  [{time.perf_counter() - t:.2f} s]\n"
                  f"   copies on: {where}\n   coverage of the day: {info['coverage']['c1']:.0%}")
        record_locations(infos)
    elif args.cmd == "list":
        files = c.files()
        record_locations(files)
        if not files:
            print("No files yet.")
        for f in files:
            print(f"{f['file_id']}  {c.name_of(f):<28} {f['size_cipher']:>12,} B  {f['status']:<9} "
                  f"{f['good_copies']} copies, {f['online_copies_now']} on now")
    elif args.cmd == "where":
        info = c.file(args.file_id)
        if "error" in info:
            sys.exit(info["error"]["message"])
        record_locations([info])
        print(f"{c.name_of(info)}  ({info['status']}, coverage {info['coverage']['c1']:.0%})")
        for h in info["holders"]:
            print(f"  {h['name']:<20} {h['device_type']:<8} {h['url']:<28} copy {h['replica_status']:<8} "
                  f"device {h['status']}")
        print(f"Saved in your local location record: {LOCATIONS}")
    elif args.cmd == "download":
        if c.offline:
            rec = load(LOCATIONS, {"files": {}})["files"].get(args.file_id)
            if not rec:
                sys.exit("this file isn't in your location record, so there's no host to ask directly")
            try:
                data, name, served = c.download_direct(args.file_id, rec["holders"], rec.get("enc_name"),
                                                       rec.get("sha256"))
            except RuntimeError as e:
                sys.exit(str(e))
            served = f"{served}, directly (coordinator not used)"
        else:
            data, name, served = c.download(args.file_id, c.file(args.file_id).get("enc_name"))
        out = Path(args.out) / (name or args.file_id)
        out.write_bytes(data)
        print(f"✓ saved {out} ({len(data):,} bytes, decrypted on this device; served by {served})")
    elif args.cmd == "recovery-kit":
        sess = load(SESSION, {})
        out = Path(args.out or f"bz-recovery-{sess['name']}.json")
        kit = {"what": "Backslash Zero recovery kit: whoever has this file can read all your files. Keep it offline "
                       "(USB stick, printout), never on a storage host.",
               "name": sess["name"], "server": sess["server"], "user_id": c.user_id, "salt": c.salt,
               "auth_key_b64": c.auth_key_b64, "enc_key_b64": base64.b64encode(c.enc_key).decode()}
        out.write_text(json.dumps(kit, indent=2), encoding="utf-8")
        print(f"✓ recovery kit saved to {out.resolve()}\n  Forgot the password? bzcli recover {out.name}")
    elif args.cmd == "verify":
        v = c.verify(args.file_id)
        if "error" in v:
            sys.exit(v["error"]["message"])
        for h in v["holders"]:
            print(f"  {h['name']:<20} {h['result']}" + (f" ({h['latency_ms']} ms)" if h.get("latency_ms") else ""))
        print("✓ receipt signature valid" if c.receipt_ok(args.file_id) else "✗ receipt signature INVALID")
    elif args.cmd == "delete":
        code = c.delete(args.file_id)
        rec = load(LOCATIONS, {"files": {}, "since": None})
        rec["files"].pop(args.file_id, None)
        save(LOCATIONS, rec)
        print("✓ deleted" if code == 204 else f"✗ HTTP {code}")
    elif args.cmd == "changes":
        print(f"Location record up to date: {LOCATIONS}")


if __name__ == "__main__":
    main()
