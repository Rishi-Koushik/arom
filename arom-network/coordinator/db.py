"""SQLite schema (CONTRACT §7, verbatim) and connection helper."""
from __future__ import annotations

import json
import logging
import pathlib
import secrets
import sqlite3
import threading

from shared.clock import iso_real
from shared.privacy import mask_name

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id TEXT PRIMARY KEY, name TEXT UNIQUE NOT NULL, kdf_salt TEXT NOT NULL,   -- base64
  auth_hash TEXT NOT NULL,                                                  -- hex sha256(auth_key)
  created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions(
  token TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS providers(
  id TEXT PRIMARY KEY, name TEXT NOT NULL, owner_name TEXT NOT NULL,
  device_type TEXT NOT NULL,                 -- laptop | desktop | phone | server
  url TEXT NOT NULL, token TEXT NOT NULL,
  capacity_bytes INTEGER NOT NULL, used_bytes INTEGER NOT NULL DEFAULT 0,
  schedule_json TEXT NOT NULL, schedule_text TEXT,
  state TEXT NOT NULL DEFAULT 'vetting',     -- vetting | active | suspended | exited     (03 writes, 01 sets exited)
  reputation REAL NOT NULL DEFAULT 0.5,      -- 0..1                                       (03 writes)
  audits_ok INTEGER NOT NULL DEFAULT 0, audits_fail INTEGER NOT NULL DEFAULT 0,         -- (03 writes)
  bad_proofs INTEGER NOT NULL DEFAULT 0,                                                  -- (03 writes)
  last_seen_real TEXT,                       -- updated by heartbeat route (01)
  unexpected_since_sim TEXT,                 -- (03 writes)
  created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS files(
  id TEXT PRIMARY KEY, owner_id TEXT NOT NULL REFERENCES users(id),
  enc_name TEXT NOT NULL, size_cipher INTEGER NOT NULL, sha256 TEXT NOT NULL,
  merkle_root TEXT NOT NULL, leaf_count INTEGER NOT NULL,
  in_staging INTEGER NOT NULL DEFAULT 1,     -- 1 while data/staging/<id>.bz1 exists       (03 clears)
  receipt_json TEXT, receipt_sig TEXT,
  created_sim TEXT NOT NULL, deleted INTEGER NOT NULL DEFAULT 0,
  read_hash TEXT);                           -- sha256 of the owner's read key (CONTRACT-CHANGES #5); NULL if none
CREATE TABLE IF NOT EXISTS replicas(
  file_id TEXT NOT NULL REFERENCES files(id), provider_id TEXT NOT NULL REFERENCES providers(id),
  status TEXT NOT NULL,                      -- pending | stored | suspect | corrupt | lost | to_remove | removed   (03 writes)
  updated_real TEXT NOT NULL, last_audit_real TEXT,
  PRIMARY KEY(file_id, provider_id));
CREATE TABLE IF NOT EXISTS audits(
  id INTEGER PRIMARY KEY AUTOINCREMENT, file_id TEXT, provider_id TEXT, leaves TEXT,   -- JSON list of leaf indexes
  ok INTEGER, latency_ms INTEGER, reason TEXT, sim_time TEXT, real_time TEXT);         -- (03 writes)
CREATE TABLE IF NOT EXISTS ledger(
  id INTEGER PRIMARY KEY AUTOINCREMENT, sim_time TEXT NOT NULL,
  party TEXT NOT NULL,                       -- user | provider | platform
  party_id TEXT NOT NULL,
  kind TEXT NOT NULL,                        -- charge | earn | hold | release | forfeit
  amount_paise REAL NOT NULL, memo TEXT);                                              -- (07 writes)
CREATE TABLE IF NOT EXISTS events(
  id INTEGER PRIMARY KEY AUTOINCREMENT, type TEXT NOT NULL, sim_time TEXT, real_time TEXT, data_json TEXT);  -- (01 via ctx.emit)
-- Email verification (CONTRACT-CHANGES #7). Additive: older databases get these tables on the next start.
CREATE TABLE IF NOT EXISTS email_addr(
  user_id TEXT PRIMARY KEY REFERENCES users(id),
  email_norm TEXT UNIQUE,                    -- the verified address, lowercased; NULL until verified
  verified_real TEXT,                        -- when it was verified; NULL until then
  must_verify INTEGER NOT NULL DEFAULT 0,    -- 1 = made while verification was on: no uploads until verified
  created_real TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS email_tokens(
  token_hash TEXT PRIMARY KEY,               -- hex sha256 of the code; the code itself is never stored
  user_id TEXT NOT NULL REFERENCES users(id),
  email_norm TEXT NOT NULL,                  -- the address the code was sent to
  created_real TEXT NOT NULL, expires_real TEXT NOT NULL,
  tries INTEGER NOT NULL DEFAULT 0,          -- wrong codes entered while this one was open
  used_real TEXT);                           -- set once used; a used code never works again
CREATE TABLE IF NOT EXISTS email_attempts(   -- rate limits only; rows older than a day are deleted
  id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL,   -- send | try
  user_id TEXT NOT NULL, source_hash TEXT NOT NULL,           -- keyed hash of the client address, never the address
  at_real TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS email_tokens_user ON email_tokens(user_id);
CREATE INDEX IF NOT EXISTS email_attempts_at ON email_attempts(kind, at_real);
-- CONTRACT-CHANGES #8: the coordinator's own settings. fake_salt_key = random hex key for /api/users/salt
-- stand-ins (never sent anywhere); event_names_masked = when stored events had account names masked.
CREATE TABLE IF NOT EXISTS coordinator_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
-- CONTRACT-CHANGES #13: share links. Only a hash of each link's token is kept; the file key never reaches us.
CREATE TABLE IF NOT EXISTS shares(
  token_hash TEXT PRIMARY KEY, file_id TEXT NOT NULL REFERENCES files(id), user_id TEXT NOT NULL,
  created_real TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS shares_file ON shares(file_id);
CREATE INDEX IF NOT EXISTS replicas_status ON replicas(status);
CREATE INDEX IF NOT EXISTS replicas_provider ON replicas(provider_id, status);
CREATE INDEX IF NOT EXISTS files_owner ON files(owner_id, deleted);
"""

# Replica statuses that still count as "this host is meant to hold the file".
ACTIVE_REPLICA = ("pending", "stored", "suspect")
# Replica statuses shown as holders in FileInfo (everything not on its way out).
SHOWN_REPLICA = ("pending", "stored", "suspect", "corrupt", "lost")


def connect(path: pathlib.Path, factory=sqlite3.Connection) -> sqlite3.Connection:
    conn = sqlite3.connect(str(path), timeout=5.0, check_same_thread=False, factory=factory)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


class _Pooled(sqlite3.Connection):
    """close() hands the connection back to its pool (uncommitted work is rolled back, as a real close would)."""
    pool: "Pool | None" = None
    idle = False   # already back in the pool: a second close() must not put it there twice

    def close(self) -> None:
        if self.pool is None:
            return super().close()
        if self.idle:
            return
        if self.in_transaction:
            self.rollback()
        self.pool.give(self)


class Pool:
    """Reuses connections. Two callers never share one, so transactions behave exactly as with new connections."""

    def __init__(self, path: pathlib.Path, keep: int = 16):
        self.path, self.keep = path, keep
        self._free: list[_Pooled] = []
        self._lock = threading.Lock()
        self._open = True

    def take(self) -> sqlite3.Connection:
        with self._lock:
            if self._free:
                conn = self._free.pop()
                conn.idle = False
                return conn
        conn = connect(self.path, _Pooled)
        conn.pool = self
        return conn

    def give(self, conn: _Pooled) -> None:
        with self._lock:
            if self._open and len(self._free) < self.keep:
                conn.idle = True
                self._free.append(conn)
                return
        conn.pool = None
        conn.close()

    def close(self) -> None:
        with self._lock:
            self._open, free, self._free = False, self._free, []
        for c in free:
            c.pool = None
            c.close()


def init_db(path: pathlib.Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = connect(path)
    try:
        conn.executescript(SCHEMA)
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(files)")}
        if "read_hash" not in cols:  # databases made before CONTRACT-CHANGES #5
            conn.execute("ALTER TABLE files ADD COLUMN read_hash TEXT")
        conn.execute("INSERT OR IGNORE INTO coordinator_meta(key, value) VALUES ('fake_salt_key', ?)",
                     (secrets.token_hex(32),))
        masked = _mask_names_in_old_events(conn)
        conn.commit()
    finally:
        conn.close()
    if masked:
        logging.getLogger("coordinator").info("masked account names in %d stored ledger events (CONTRACT-CHANGES #8)",
                                              masked)


def _mask_names_in_old_events(conn) -> int:
    """Hourly ledger events stored before CONTRACT-CHANGES #8 began with the user's full account name (in AROM, the
    email), and /api/events, which needs no login, replays stored events. Rewrite those memos once. New ones are
    masked when they're made. Runs once per database; returns how many events changed."""
    if conn.execute("SELECT 1 FROM coordinator_meta WHERE key='event_names_masked'").fetchone():
        return 0
    names = {r["id"]: r["name"] for r in conn.execute("SELECT id, name FROM users")}
    changed = 0
    for row in conn.execute("SELECT id, data_json FROM events WHERE type='ledger.entry'").fetchall():
        try:
            data = json.loads(row["data_json"] or "{}")
        except ValueError:
            continue
        name = names.get(data.get("party_id")) if isinstance(data, dict) and data.get("party") == "user" else None
        memo = data.get("memo") if name else None
        if isinstance(memo, str) and memo.startswith(name + ":"):
            data["memo"] = mask_name(name) + memo[len(name):]
            conn.execute("UPDATE events SET data_json=? WHERE id=?",
                         (json.dumps(data, ensure_ascii=False, default=str), row["id"]))
            changed += 1
    conn.execute("INSERT INTO coordinator_meta(key, value) VALUES ('event_names_masked', ?)",
                 (f"{iso_real()} ({changed} events)",))
    return changed
