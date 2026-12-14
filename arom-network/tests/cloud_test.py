"""The live cloud network, end to end: a sender and a host on this laptop, plus the Oracle host.

  python tests\\cloud_test.py [--big]        (from ROOT, on the laptop that has ~/.ssh/arom_oracle)

Run it against https://129-203-105-94.sslip.io with two hosts joined: arom-host-1 (Oracle VM) and laptop-host
(this laptop, reached by the network through an SSH reverse tunnel; see ORACLE-SETUP.md). It makes throwaway
accounts named cloudtest-xxxxxx and deletes every file it uploads. It briefly stops and restarts each host,
the tunnel and the network service, so don't run it while real people are using the network.

1. File types: empty, 1 byte, text (UTF-8, emoji), CSV, JSON, PNG, WAV, PDF, ZIP, a real JPEG and a real .exe
   from Windows, incompressible random data, 5 MB of zeros, 20 MB random (and 95 MB with --big). Each one:
   upload, copies on both hosts, download, bytes and name identical, verify, signed receipt.
2. Names: Hindi, Chinese, emoji, spaces, 200 characters, "../../etc/passwd"; same name twice; same bytes twice.
3. Failover: laptop host off (served by Oracle; new files get 1 copy and catch up when it's back), Oracle host
   off (served by the laptop), both off (upload 503 NO_PROVIDERS; old files from staging or 503), the tunnel cut
   while the laptop agent still heartbeats, and a network restart (files and hosts come back).
4. Security: wrong password, no token, another user's file, bad id, bad hash, oversize (413), duplicate name,
   a host with no or a wrong network key, the demo switches, a direct host read with a wrong read key,
   delete (gone from the network and from the laptop host's disk).
"""
from __future__ import annotations

import hashlib
import http.client
import io
import json
import os
import shutil
import struct
import subprocess
import sys
import time
import wave
import zipfile
import zlib
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import Client, unique, wait_until  # noqa: E402
from webcrypto.reference import bz_reference as bz  # noqa: E402

BASE = "https://129-203-105-94.sslip.io"
NET = "ubuntu@129.203.105.94"
HOST1 = "ubuntu@129.225.110.61"
SSH_KEY = str(Path.home() / ".ssh" / "arom_oracle")
LAPTOP_SCRIPT = os.environ.get("AROM_LAPTOP_HOST_SCRIPT", "")  # start/stop the laptop host and tunnel
LAPTOP_DATA = Path(os.environ.get("AROM_LAPTOP_HOST_DATA", r"D:\Claude\cloud-laptop-host"))
LAPTOP_AGENT = "http://127.0.0.1:9101"
BIG = "--big" in sys.argv
RESULTS: list[bool] = []
UPLOADED: list[tuple[Client, str]] = []


def check(ok, what, detail=""):
    RESULTS.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {what}" + (f"  ({detail})" if detail else ""), flush=True)


def ssh(target: str, cmd: str) -> str:
    r = subprocess.run(["ssh", "-i", SSH_KEY, "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", target, cmd],
                       capture_output=True, text=True, timeout=120)
    return (r.stdout + r.stderr).strip()


def laptop(action: str) -> str:
    # No captured pipes: start-agent leaves a background process that would hold them open and hang run().
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", LAPTOP_SCRIPT, action],
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
    return str(r.returncode)


def hosts() -> dict[str, dict]:
    d = httpx.get(f"{BASE}/api/providers", timeout=30).json()
    return {p["name"]: p for p in d.get("providers", d)}


def status(name: str) -> str:
    try:
        return hosts().get(name, {}).get("status", "?")
    except httpx.HTTPError:
        return "?"


def wait_status(name: str, want: str, timeout: float = 90) -> bool:
    try:
        # the network reports offline_unexpected / offline_expected, never plain "offline"
        wait_until(lambda: status(name).startswith(want), timeout=timeout, every=2, what=f"{name} {want}")
        return True
    except Exception:
        return False


def holders(c: Client, fid: str, kind: str = "stored") -> set[str]:
    return {r["name"] for r in c.file(fid).get("replicas", []) if r["status"] == kind}


def wait_holders(c: Client, fid: str, want: set[str], timeout: float = 90) -> set[str]:
    end = time.time() + timeout
    got = set()
    while time.time() < end:
        got = holders(c, fid)
        if want <= got:
            return got
        time.sleep(2)
    return got


def upload(c: Client, data: bytes, name: str) -> tuple[str, dict]:
    res = c.upload(data, name)
    UPLOADED.append((c, res["file_id"]))
    return res["file_id"], res


def round_trip(c: Client, fid: str, data: bytes, name: str) -> tuple[bool, str]:
    got, gname, served = c.download(fid, c.file(fid)["enc_name"])
    return got == data and gname == name, served


# ---------------------------------------------------------------- sample files

def png(w=64, h=48) -> bytes:
    raw = b"".join(b"\x00" + bytes(v for x in range(w) for v in (x * 4 % 256, y * 5 % 256, (x + y) % 256)) for y in range(h))
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def wav(seconds=1.0) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(8000)
        w.writeframes(b"".join(struct.pack("<h", int(8000 * ((i // 10) % 2 * 2 - 1))) for i in range(int(8000 * seconds))))
    return buf.getvalue()


def pdf() -> bytes:
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 100] /Contents 4 0 R >>"]
    stream = b"BT /F1 12 Tf 20 50 Td (AROM cloud test) Tj ET"
    objs.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
    out, offs = bytearray(b"%PDF-1.4\n"), []
    for i, o in enumerate(objs, 1):
        offs.append(len(out)); out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    x = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1) + b"".join(b"%010d 00000 n \n" % o for o in offs)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, x)
    return bytes(out)


def zipped() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("readme.txt", "hello from AROM\n" * 50)
        z.writestr("data/numbers.csv", "\n".join(f"{i},{i * i}" for i in range(500)))
    return buf.getvalue()


def first_file(pattern_dirs: list[str], exts: tuple[str, ...], max_mb: float = 15) -> Path | None:
    for d in pattern_dirs:
        p = Path(d)
        if p.is_dir():
            for f in sorted(p.rglob("*")):
                try:
                    if f.suffix.lower() in exts and f.is_file() and 0 < f.stat().st_size < max_mb * 2**20:
                        return f
                except OSError:
                    continue
    return None


def samples() -> list[tuple[str, bytes]]:
    s = [("empty.txt", b""), ("one-byte.bin", b"\x00"),
         ("notes.txt", "Hello AROM. नमस्ते. 你好. 🚀✅\nLine 2\r\nLine 3\n".encode()),
         ("table.csv", "\n".join(f"{i},name {i},{i * 3.5}" for i in range(2000)).encode()),
         ("data.json", json.dumps({"files": [{"id": i, "ok": i % 2 == 0} for i in range(300)]}, indent=1).encode()),
         ("picture.png", png()), ("sound.wav", wav()), ("document.pdf", pdf()), ("archive.zip", zipped()),
         ("random-1MB.bin", os.urandom(2**20)), ("zeros-5MB.bin", bytes(5 * 2**20)),
         ("random-20MB.bin", os.urandom(20 * 2**20))]
    jpg = first_file([r"C:\Windows\Web\Wallpaper", r"C:\Windows\Web"], (".jpg", ".jpeg"))
    if jpg:
        s.append((jpg.name, jpg.read_bytes()))
    exe = Path(r"C:\Windows\System32\notepad.exe")
    if exe.exists():
        s.append(("notepad.exe", exe.read_bytes()))
    if BIG:
        s.append(("random-95MB.bin", os.urandom(95 * 2**20)))
    return s


# ---------------------------------------------------------------- the tests

def file_types(c: Client) -> None:
    print("\n== 1. file types (both hosts on)")
    for name, data in samples():
        if not data:
            # BZ1 needs at least one chunk? An empty file is still a valid upload of zero bytes of plaintext.
            pass
        t0 = time.time()
        try:
            fid, res = upload(c, data, name)
        except Exception as e:
            check(False, f"{name}: upload", str(e)[:160])
            continue
        up_s = time.time() - t0
        got = wait_holders(c, fid, {"arom-host-1", "laptop-host"}, timeout=120)
        ok, served = round_trip(c, fid, data, name)
        v = c.verify(fid)
        check(ok and got >= {"arom-host-1", "laptop-host"} and c.receipt_ok(fid),
              f"{name}: {len(data):,} B up {up_s:.1f}s, copies on {sorted(got)}, bytes+name identical, receipt ok",
              f"served by {hosts_by_id().get(served, served)}; verify {v.get('ok', v)}")


_IDS: dict[str, str] = {}


def hosts_by_id() -> dict[str, str]:
    if not _IDS:
        _IDS.update({p["provider_id"]: n for n, p in hosts().items()})
    return _IDS


def names(c: Client) -> None:
    print("\n== 2. names and duplicates")
    for name in ["रिपोर्ट २०२६.txt", "报告 最终版.docx", "🎉 party 🎂.jpg", "with   spaces .txt", "x" * 196 + ".txt",
                 "../../etc/passwd", "CON.txt", "name.with.many.dots.tar.gz"]:
        data = os.urandom(3000)
        fid, _ = upload(c, data, name)
        ok, _ = round_trip(c, fid, data, name)
        check(ok, f"name kept exactly: {name[:40]!r}{'…' if len(name) > 40 else ''}")
    a, _ = upload(c, b"same name, first", "dup.txt")
    b, _ = upload(c, b"same name, second", "dup.txt")
    check(a != b and round_trip(c, a, b"same name, first", "dup.txt")[0]
          and round_trip(c, b, b"same name, second", "dup.txt")[0], "same name twice: two separate files")
    same = os.urandom(5000)
    a, _ = upload(c, same, "copy-a.bin")
    b, _ = upload(c, same, "copy-b.bin")
    sa, sb = c.file(a).get("sha256"), c.file(b).get("sha256")
    check(a != b and sa != sb and round_trip(c, a, same, "copy-a.bin")[0] and round_trip(c, b, same, "copy-b.bin")[0],
          "same bytes twice: separate files, different ciphertext (no dedup leak)")
    listed = {f["file_id"] for f in c.files()}
    check(all(fid in listed for _, fid in UPLOADED if _ is c), f"list shows all {len(listed)} files")


def failover(c: Client) -> None:
    print("\n== 3. failover")
    data = os.urandom(300_000)
    fid, _ = upload(c, data, "failover.bin")
    check(wait_holders(c, fid, {"arom-host-1", "laptop-host"}) >= {"arom-host-1", "laptop-host"}, "baseline: 2 copies")

    # 3a. laptop host off
    laptop("stop-agent")
    check(wait_status("laptop-host", "offline"), "laptop host stopped: network marks it offline")
    ok, served = round_trip(c, fid, data, "failover.bin")
    check(ok and hosts_by_id().get(served) == "arom-host-1", "download still works, served by arom-host-1",
          hosts_by_id().get(served, served))
    d2 = os.urandom(100_000)
    f2, res = upload(c, d2, "while-laptop-off.bin")
    check(set(holders(c, f2, "stored")) | set(holders(c, f2, "pending")) <= {"arom-host-1"}
          and round_trip(c, f2, d2, "while-laptop-off.bin")[0],
          "upload while laptop off: stored on arom-host-1 only, downloads fine",
          f"warnings: {res.get('warnings') or res.get('warning') or '-'}")
    laptop("start-agent")
    check(wait_status("laptop-host", "online"), "laptop host back online")
    got = wait_holders(c, f2, {"arom-host-1", "laptop-host"}, timeout=180)
    check(got >= {"arom-host-1", "laptop-host"}, "file uploaded while it was off is copied to it afterwards",
          str(sorted(got)))

    # 3b. Oracle host off
    ssh(HOST1, "sudo systemctl stop arom-host")
    check(wait_status("arom-host-1", "offline"), "arom-host-1 stopped: network marks it offline")
    ok, served = round_trip(c, fid, data, "failover.bin")
    check(ok and hosts_by_id().get(served) == "laptop-host", "download served by laptop-host",
          hosts_by_id().get(served, served))
    d3 = os.urandom(100_000)
    f3, _ = upload(c, d3, "while-oracle-off.bin")
    check(round_trip(c, f3, d3, "while-oracle-off.bin")[0], "upload while Oracle host off works (laptop only)",
          str(sorted(holders(c, f3) | holders(c, f3, "pending"))))

    # 3c. both off
    laptop("stop-agent")
    check(wait_status("laptop-host", "offline"), "both hosts off")
    try:
        upload(c, os.urandom(1000), "nowhere.bin")
        check(False, "upload with no host online is refused")
    except RuntimeError as e:
        check("503" in str(e) and "NO_PROVIDERS" in str(e), "upload with no host online: 503 NO_PROVIDERS")
    r = c.http.get(f"/api/files/{fid}/blob", headers=c._h())
    check(r.status_code == 503 and "NO_HOLDER_ONLINE" in r.text
          or (r.status_code == 200 and r.headers.get("X-Served-By") == "staging"),
          "download with no host online: clear 503 NO_HOLDER_ONLINE (or the network's staging copy)",
          f"{r.status_code} {r.headers.get('X-Served-By', '')}")
    ssh(HOST1, "sudo systemctl start arom-host")
    laptop("start-agent")
    check(wait_status("arom-host-1", "online") and wait_status("laptop-host", "online"), "both hosts back")
    check(round_trip(c, fid, data, "failover.bin")[0], "file intact after both came back")

    # 3d. tunnel cut: the laptop agent still heartbeats out, but the network can't reach it
    laptop("stop-tunnel")
    ok, served = round_trip(c, fid, data, "failover.bin")
    check(ok, "tunnel cut: download still works", f"served by {hosts_by_id().get(served, served)}")
    d4 = os.urandom(50_000)
    try:
        f4, _ = upload(c, d4, "tunnel-cut.bin")
        ok4 = round_trip(c, f4, d4, "tunnel-cut.bin")[0]
        check(ok4, "tunnel cut: upload still works and downloads",
              f"stored {sorted(holders(c, f4))}, pending {sorted(holders(c, f4, 'pending'))}")
    except Exception as e:
        check(False, "tunnel cut: upload still works", str(e)[:160])
    laptop("start-tunnel")
    time.sleep(5)

    # 3e. network restart
    ssh(NET, "sudo systemctl restart arom-coordinator")
    try:
        wait_until(lambda: httpx.get(f"{BASE}/api/clock", timeout=5).status_code == 200, timeout=60, every=2)
        up = True
    except Exception:
        up = False
    check(up, "network restarted and answering")
    check(wait_status("arom-host-1", "online") and wait_status("laptop-host", "online"), "both hosts reconnect")
    check(round_trip(c, fid, data, "failover.bin")[0], "files survive a network restart (same token still valid)")


def security(c: Client, pw: str, name: str) -> None:
    print("\n== 4. security and edge cases")
    other, opw = Client(BASE), os.urandom(12).hex()
    other.signup(unique("cloudtest"), opw)
    fid, _ = upload(c, b"private data", "private.txt")
    r1 = other.http.get(f"/api/files/{fid}/blob", headers=other._h())
    r2 = other.http.delete(f"/api/files/{fid}", headers=other._h())
    r3 = other.http.get(f"/api/files/{fid}", headers=other._h())
    check(r1.status_code in (403, 404) and r2.status_code in (403, 404) and r3.status_code in (403, 404)
          and fid not in {f["file_id"] for f in other.files()},
          "another user can't see, download or delete my file", f"{r1.status_code}/{r2.status_code}/{r3.status_code}")
    check(c.http.get("/api/files").status_code == 401, "no token: 401")
    check(httpx.get(f"{BASE}/api/files", headers={"Authorization": "Bearer nonsense"}).status_code == 401,
          "made-up token: 401")
    bad = Client(BASE)
    try:
        bad.login(name, pw + "x")
        check(False, "wrong password refused")
    except httpx.HTTPStatusError as e:
        check(e.response.status_code == 401, "wrong password: 401", str(e.response.status_code))
    good = Client(BASE)
    good.login(name, pw)
    check(good.token and round_trip(good, fid, b"private data", "private.txt")[0],
          "right password from a second session: same files, decrypts")
    try:
        Client(BASE).signup(name, "another password")
        check(False, "taken name refused")
    except httpx.HTTPStatusError as e:
        check(e.response.status_code == 409, "sign-up with a taken name: 409", str(e.response.status_code))
    check(c.http.get("/api/files/NOT-AN-ID/blob", headers=c._h()).status_code == 400, "bad file id: 400")
    fid2 = bz.new_file_id()
    res = bz.encrypt(b"tamper", c.enc_key, fid2, "t.txt")
    r = c.http.put(f"/api/files/{fid2}", content=res["container"], headers={
        **c._h(), "Content-Type": "application/octet-stream", "X-Enc-Name": res["enc_name"], "X-SHA256": "0" * 64})
    check(r.status_code == 400 and "BAD_HASH" in r.text, "body that doesn't match its hash: 400 BAD_HASH")
    r = c.http.put(f"/api/files/{bz.new_file_id()}", content=os.urandom(500), headers={
        **c._h(), "Content-Type": "application/octet-stream", "X-Enc-Name": res["enc_name"],
        "X-SHA256": hashlib.sha256(b"x").hexdigest()})
    check(r.status_code == 400, "not an encrypted container: refused", f"{r.status_code} {r.text[:60]}")
    conn = http.client.HTTPSConnection(BASE.split("//")[1], timeout=30)
    conn.putrequest("PUT", f"/api/files/{bz.new_file_id()}")
    for k, v in {**c._h(), "Content-Type": "application/octet-stream", "X-Enc-Name": res["enc_name"],
                 "X-SHA256": "a" * 64, "Content-Length": str(101 * 2**20)}.items():
        conn.putheader(k, v)
    conn.endheaders()
    resp = conn.getresponse()
    check(resp.status == 413, "file over 100 MB: 413 before it's sent", str(resp.status))
    conn.close()
    reg = {"name": "x", "owner_name": "x", "device_type": "laptop", "url": "http://10.9.9.9:9001",
           "capacity_bytes": 10**9, "schedule": {"preset": "always"}}
    r1 = httpx.post(f"{BASE}/api/providers/register", json=reg, timeout=30)
    r2 = httpx.post(f"{BASE}/api/providers/register", json=reg, headers={"X-Network-Key": "wrong"}, timeout=30)
    check(r1.status_code == 403 and r2.status_code == 403, "host with no key / wrong key can't join: 403",
          f"{r1.status_code}/{r2.status_code}")
    pid = hosts()["laptop-host"]["provider_id"]
    r = httpx.post(f"{BASE}/api/demo/providers/{pid}/wipe", timeout=30)
    check(r.status_code == 409, "demo wipe switch on the real network: 409", str(r.status_code))
    r = httpx.get(f"{LAPTOP_AGENT}/replicas/{fid}", headers={"X-Read-Key": "00" * 32}, timeout=10)
    check(r.status_code in (401, 403, 404), "direct read from a host with a wrong read key: refused", str(r.status_code))
    got, _, _ = c.download_direct(fid, [{"name": "laptop-host", "url": LAPTOP_AGENT}], c.file(fid)["enc_name"])
    check(got == b"private data", "direct read from the laptop host with the right key (network bypassed)")
    for port in (9001, 9101):
        try:
            httpx.get(f"http://129.203.105.94:{port}/health", timeout=6)
            check(False, f"port {port} closed to the internet")
        except httpx.HTTPError:
            check(True, f"port {port} closed to the internet")
    # delete: gone from the network and from the laptop host's disk
    check(c.delete(fid) in (200, 204), "delete")
    r = c.http.get(f"/api/files/{fid}/blob", headers=c._h())
    check(r.status_code == 404, "download after delete: 404", str(r.status_code))
    time.sleep(5)
    left = [p for p in LAPTOP_DATA.rglob(f"*{fid}*")]
    check(not left, "deleted file's copy is gone from the laptop host's disk", str(left[:2]))


def main() -> int:
    if not LAPTOP_SCRIPT:
        sys.exit("set AROM_LAPTOP_HOST_SCRIPT to the script that starts/stops the laptop host and tunnel")
    hs = hosts()
    check(hs.get("arom-host-1", {}).get("status") == "online" and hs.get("laptop-host", {}).get("status") == "online",
          "both hosts online at the start", ", ".join(f"{n}: {p['status']}" for n, p in hs.items()))
    c, pw = Client(BASE), os.urandom(12).hex()
    name = unique("cloudtest")
    c.signup(name, pw)
    try:
        file_types(c)
        names(c)
        failover(c)
        security(c, pw, name)
    finally:
        laptop("start-tunnel"); laptop("start-agent")  # whatever happened, leave both hosts running
        ssh(HOST1, "sudo systemctl start arom-host")
        n = 0
        for cl, fid in UPLOADED:
            try:
                n += cl.delete(fid) in (200, 204)
            except Exception:
                pass
        print(f"\ncleaned up: deleted {n} test file(s)")
    passed = sum(RESULTS)
    print(f"\n{passed}/{len(RESULTS)} passed")
    return 0 if passed == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
