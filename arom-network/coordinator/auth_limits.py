"""Login and sign-up limits (CONTRACT-CHANGES #10, I2). Standard library only.

- Wrong passwords: after `login_fails_per_name` failures for one account name, or `login_fails_per_source` from one
  client address, within `login_window_min` minutes, logins for that name / from that address answer 429
  RATE_LIMITED until the oldest of those failures is `login_window_min` old. Unknown names count exactly like known
  ones, so the limit never shows which accounts exist. A successful login clears that name's failures.
- Sign-ups: at most `signups_per_source_per_hour` from one client address per hour.
- 0 turns a limit off. Everything is kept in memory only: names and addresses are stored as a keyed hash whose key
  changes on every restart, nothing is written to disk, and a restart starts every count again.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
import time
from collections import deque

from coordinator.errors import APIError

MAX_KEYS = 50_000   # memory bound: beyond this, the oldest entries are forgotten


def _wait_text(s: int) -> str:
    return f"{s} s" if s < 90 else f"{-(-s // 60)} min"


class AuthLimits:
    def __init__(self, config: dict):
        self.config = config           # the coordinator's live config; limits are read on every call
        self.now = time.monotonic      # tests replace it to move time forward
        self._key = secrets.token_bytes(32)
        self._hits: dict[str, deque] = {}
        self._lock = threading.Lock()

    # ------------------------------------------------------------ internals
    def _cfg(self) -> dict:
        return self.config.get("auth_limits") or {}

    def _id(self, kind: str, value: str) -> str:
        return kind + ":" + hmac.new(self._key, (value or "").encode("utf-8"), hashlib.sha256).hexdigest()[:32]

    def _wait(self, key: str, limit: int, window_s: float, now: float) -> int:
        """Seconds until this key may try again (0 = now). Call with the lock held."""
        q = self._hits.get(key)
        if limit <= 0 or not q or len(q) < limit:
            return 0
        frees_at = q[-limit] + window_s
        return max(1, int(frees_at - now) + 1) if frees_at > now else 0

    def _hit(self, key: str, limit: int, now: float) -> None:
        if limit <= 0:
            return
        q = self._hits.get(key)
        if q is None or q.maxlen != limit:
            q = self._hits[key] = deque(q or (), maxlen=limit)
        q.append(now)
        if len(self._hits) > MAX_KEYS:
            for k in list(self._hits)[: len(self._hits) - MAX_KEYS + MAX_KEYS // 10]:
                del self._hits[k]

    # ------------------------------------------------------------ logins
    def _login_rules(self, name: str, source: str):
        c = self._cfg()
        win = float(c.get("login_window_min", 15)) * 60
        return [(self._id("name", name), int(c.get("login_fails_per_name", 10)), win,
                 "Too many wrong passwords for this account."),
                (self._id("src", source), int(c.get("login_fails_per_source", 10)), win,
                 "Too many wrong passwords from this device.")]

    def check_login(self, name: str, source: str) -> None:
        """Raises 429 RATE_LIMITED before the password is even checked, while either limit is reached."""
        now = self.now()
        with self._lock:
            wait, why = max((self._wait(k, lim, win, now), why) for k, lim, win, why in self._login_rules(name, source))
        if wait:
            raise APIError(429, "RATE_LIMITED", f"{why} Try again in {_wait_text(wait)}.", retry_after_s=wait)

    def login_failed(self, name: str, source: str) -> None:
        now = self.now()
        with self._lock:
            for k, lim, _win, _why in self._login_rules(name, source):
                self._hit(k, lim, now)

    def login_ok(self, name: str) -> None:
        with self._lock:
            self._hits.pop(self._id("name", name), None)

    # ------------------------------------------------------------ sign-ups
    def signup(self, source: str) -> None:
        """Counts one sign-up from this address, or raises 429 RATE_LIMITED if it already made too many."""
        limit = int(self._cfg().get("signups_per_source_per_hour", 10))
        key, now = self._id("signup", source), self.now()
        with self._lock:
            wait = self._wait(key, limit, 3600, now)
            if not wait:
                self._hit(key, limit, now)
        if wait:
            raise APIError(429, "RATE_LIMITED",
                           f"Too many sign-ups from this device in the last hour. Try again in {_wait_text(wait)}.",
                           retry_after_s=wait)


def limits_of(ctx) -> AuthLimits:
    lim = getattr(ctx, "auth_limits", None)
    if lim is None:
        lim = ctx.auth_limits = AuthLimits(ctx.config)
    return lim


def client_address(request) -> str:
    return request.client.host if request.client else ""
