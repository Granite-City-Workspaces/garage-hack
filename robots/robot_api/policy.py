"""Rules for the Robot API: keys, levels, rate limits, fences, quiet hours, driver lease, audit log.

No network code here, so every rule can be tested on its own.
"""
import datetime as dt
import hashlib
import hmac
import json
import threading
import time
from collections import defaultdict, deque
from zoneinfo import ZoneInfo

LEVELS = {"read": 1, "api": 2, "drive": 3, "staff": 4}


class Refused(Exception):
    def __init__(self, status, reason):
        super().__init__(reason)
        self.status, self.reason = status, reason


def hash_key(key):
    return hashlib.sha256(key.encode()).hexdigest()


class Keys:
    """keys file: {"<sha256 of key>": {"name", "level", "robots": ["*"], "expires": "YYYY-MM-DD", "revoked": false}}

    Re-read on every check, so removing or revoking a key works at once.
    """

    def __init__(self, path, today=None):
        self.path = path
        self._today = today or (lambda: dt.date.today())

    def check(self, key, level, robot=None):
        try:
            with open(self.path, encoding="utf-8") as f:
                table = json.load(f)
        except (OSError, ValueError):
            table = None
        if not isinstance(table, dict) or not all(isinstance(v, dict) for v in table.values()):
            raise Refused(503, "key list unavailable")
        digest = hash_key(key or "")
        rec = next((v for k, v in table.items() if hmac.compare_digest(k, digest)), None)
        if not key or rec is None or rec.get("revoked"):
            raise Refused(401, "unknown or revoked key")
        try:
            expired = dt.date.fromisoformat(rec["expires"]) < self._today()
        except (KeyError, TypeError, ValueError):
            expired = True  # every key must have a valid end date
        if expired:
            raise Refused(401, "key expired")
        if LEVELS.get(rec.get("level"), 0) < LEVELS[level]:
            raise Refused(403, f"this needs a '{level}' key")
        allowed = rec.get("robots", [])
        if robot is not None and "*" not in allowed and robot not in allowed:
            raise Refused(403, "this key does not cover that robot")
        return rec


class RateLimit:
    def __init__(self, now=time.monotonic):
        self._now, self._hits, self._lock = now, defaultdict(deque), threading.Lock()

    def hit(self, who, bucket, limit, window):
        with self._lock:
            q, n = self._hits[(who, bucket)], self._now()
            while q and n - q[0] >= window:
                q.popleft()
            if len(q) >= limit:
                raise Refused(429, "slow down: rate limit reached")
            q.append(n)


def in_fence(fence, x, y):
    return bool(fence) and any(a["x1"] <= x <= a["x2"] and a["y1"] <= y <= a["y2"] for a in fence)


def check_point(fence, x, y):
    if not fence:
        raise Refused(403, "no allowed area is set for this robot")
    if not in_fence(fence, x, y):
        raise Refused(403, "that point is outside the allowed area")


def check_zone(fence, x1, y1, x2, y2):
    if x2 <= x1 or y2 <= y1:
        raise Refused(422, "zone needs x1 < x2 and y1 < y2")
    if not fence:
        raise Refused(403, "no allowed area is set for this robot")
    # the whole zone must sit inside ONE allowed rectangle
    if not any(a["x1"] <= x1 and x2 <= a["x2"] and a["y1"] <= y1 and y2 <= a["y2"] for a in fence):
        raise Refused(403, "that zone is outside the allowed area")


def in_quiet(window, now=None, tz="America/Los_Angeles"):
    """window 'HH:MM-HH:MM' (may cross midnight). Keeps builders off the robot while it does its own cleaning."""
    if not window:
        return False
    a, b = window.split("-")
    t = (now or dt.datetime.now(ZoneInfo(tz))).strftime("%H:%M")
    return a <= t < b if a <= b else (t >= a or t < b)


class DriveLease:
    """One driver at a time. Staff arm the robot first; the lease dies when moves stop or time runs out."""

    def __init__(self, now=time.monotonic, idle=3.0, max_session=300.0):
        self._now, self.idle, self.max_session = now, idle, max_session
        self.armed_until = 0.0
        self.who = None
        self.started = self.last = 0.0

    def arm(self, minutes):
        self.armed_until = self._now() + minutes * 60

    def disarm(self):
        self.armed_until, self.who = 0.0, None

    def start(self, who):
        n = self._now()
        if n >= self.armed_until:
            raise Refused(403, "driving is not armed: ask staff in the room")
        if self.who not in (None, who):
            raise Refused(409, "someone else is driving")
        if self.who == who:
            raise Refused(409, "you are already driving")  # a restart would reset the time limit
        self.who, self.started, self.last = who, n, n

    def move(self, who):
        n = self._now()
        if self.who != who:
            raise Refused(409, "you are not the driver")
        if self.expired():
            raise Refused(409, "driving session ended")
        self.last = n

    def expired(self):
        n = self._now()
        return self.who is not None and (
            n - self.last > self.idle or n - self.started > self.max_session or n >= self.armed_until)

    def release(self):
        self.who = None


class Audit:
    def __init__(self, path):
        self.path, self._lock = path, threading.Lock()

    def write(self, who, robot, action, ok, detail=""):
        row = {"t": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
               "who": str(who)[:80], "robot": str(robot)[:40], "action": action, "ok": ok, "detail": str(detail)[:200]}
        with self._lock, open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")
