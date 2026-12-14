"""Operator commands for the network's owner, run on the coordinator's machine.

    python -m coordinator.admin --config /etc/arom/config.json show
    python -m coordinator.admin --config /etc/arom/config.json reinstate <host name or id> --why "<reason>"

`reinstate` lifts a suspension that was the network's own fault (for example spot-checks that timed out in the
relay, 14 Dec 2026). The host goes back to `active` with the starting reputation (not `vetting`: promotion out of
vetting needs a host that never failed a check, which a host hit by the network's own timeouts can't show). Its
failure counts are kept, and the next real failures push it under the suspension line again as usual. A host with bad proofs
(wrong data) is refused: that is real evidence, not a timing problem. Copies already marked lost stay lost;
repair puts new copies wherever placement chooses, this host included.
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from shared.clock import iso_real
from shared.config import data_dir, load_config


def _db(cfg) -> sqlite3.Connection:
    path = data_dir(cfg) / "coordinator.db"
    if not path.exists():
        sys.exit(f"no database at {path}")
    conn = sqlite3.connect(str(path), timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=10000")
    return conn


def _find(conn, who: str):
    rows = conn.execute("SELECT * FROM providers WHERE id=? OR name=?", (who, who)).fetchall()
    if not rows:
        sys.exit(f"no host called {who!r}")
    if len(rows) > 1:
        sys.exit(f"{len(rows)} hosts are called {who!r}: use the host id")
    return rows[0]


def show(cfg) -> None:
    conn = _db(cfg)
    try:
        for r in conn.execute("SELECT id, name, state, reputation, audits_ok, audits_fail, bad_proofs FROM providers"):
            print(f"{r['id'][:8]}  {r['name'][:20]:20}  {r['state']:9}  rep {r['reputation']:.2f}  "
                  f"checks {r['audits_ok']}/{r['audits_fail']}  bad proofs {r['bad_proofs']}")
    finally:
        conn.close()


def reinstate(cfg, who: str, why: str) -> int:
    conn = _db(cfg)
    try:
        p = _find(conn, who)
        if p["state"] != "suspended":
            print(f"{p['name']} isn't suspended (it is {p['state']}); nothing to do.")
            return 1
        if p["bad_proofs"] > 0:
            print(f"{p['name']} has {p['bad_proofs']} bad proof(s): it returned wrong data. Not reinstated.")
            return 2
        start = float(cfg["reputation"]["start"])
        now = iso_real()
        conn.execute("UPDATE providers SET state='active', reputation=? WHERE id=? AND state='suspended'",
                     (start, p["id"]))
        conn.execute("INSERT INTO events(type, sim_time, real_time, data_json) VALUES (?,?,?,?)",
                     ("provider.state", None, now, json.dumps({"provider_id": p["id"], "state": "active",
                                                              "reason": f"reinstated by the owner: {why}"})))
        conn.commit()
        print(f"{p['name']} reinstated: active, reputation {start:.2f} (was {p['reputation']:.2f}). "
              f"Passing spot-checks raise it from here.")
        return 0
    finally:
        conn.close()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m coordinator.admin", description=__doc__.split("\n\n")[0])
    ap.add_argument("--config", default=None, help="the coordinator's config JSON (same as env BZ_CONFIG)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("show", help="list hosts with their state and reputation")
    r = sub.add_parser("reinstate", help="lift a suspension that was the network's fault")
    r.add_argument("host", help="host name or id")
    r.add_argument("--why", required=True, help="why (kept in the network's event log)")
    a = ap.parse_args(argv)
    if a.config:
        os.environ["BZ_CONFIG"] = a.config
    cfg = load_config()
    if a.cmd == "show":
        show(cfg)
        return 0
    return reinstate(cfg, a.host, a.why)


if __name__ == "__main__":
    sys.exit(main())
