"""python -m pytest -q   (no robot needed). Set ROBOT_MOCK_URL to also run against Valetudo's simulated robot."""
import datetime as dt
import json
import os
import sys
import time

import httpx
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from robot_api import policy as p  # noqa: E402
from robot_api.app import create_app  # noqa: E402
from robot_api.robot import Robot, simplify, svg  # noqa: E402

FENCE = [{"x1": 0, "y1": 0, "x2": 100, "y2": 100}]
MAP = {"size": {"x": 500, "y": 500}, "pixelSize": 5,
       "layers": [{"type": "segment", "metaData": {"segmentId": "1", "name": "<b>Lab</b>", "area": 100},
                   "compressedPixels": [0, 0, 20, 0, 1, 20]},
                  {"type": "wall", "metaData": {"area": 5}, "compressedPixels": [0, 2, 20]}],
       "entities": [{"type": "robot_position", "points": [50, 50], "metaData": {"angle": 90}},
                    {"type": "charger_location", "points": [10, 10], "metaData": {}},
                    {"type": "obstacle", "points": [70, 70], "metaData": {"label": "Shoes", "id": "x"}}]}


class Fake:
    """Pretend robot: records calls."""

    def __init__(self):
        self.calls, self.state, self.battery, self.down = [], "docked", 90, False
        self.map_ = simplify(MAP)

    async def status(self):
        if self.down:
            raise httpx.ConnectError("down")
        return {"state": self.state, "flag": "none", "battery": self.battery, "dock": {}, "attachments": {}}

    async def map(self):
        return self.map_

    def __getattr__(self, name):
        async def call(*a):
            if self.down:
                raise httpx.ConnectError("down")
            self.calls.append((name, *a))
        return call


@pytest.fixture
def env(tmp_path):
    keys = {p.hash_key(k): {"name": k, "level": lv, "robots": rb, "expires": ex, "revoked": rv} for k, lv, rb, ex, rv in [
        ("reader", "read", ["*"], "2099-01-01", False), ("builder", "api", ["*"], "2099-01-01", False),
        ("driver", "drive", ["*"], "2099-01-01", False), ("driver2", "drive", ["*"], "2099-01-01", False),
        ("staff", "staff", ["*"], "2099-01-01", False), ("other", "api", ["elsewhere"], "2099-01-01", False),
        ("old", "staff", ["*"], "2020-01-01", False), ("gone", "staff", ["*"], "2099-01-01", True)]}
    kf, af = tmp_path / "keys.json", tmp_path / "audit.jsonl"
    kf.write_text(json.dumps(keys))
    cfg = {"keys_file": str(kf), "audit_file": str(af), "quiet_hours": "",
           "robots": {"r": {"url": "http://x", "motion": True, "allowed_area": FENCE, "drive_idle_seconds": 0.4,
                            "fence_check_seconds": 0.1},
                      "still": {"url": "http://x", "motion": False, "allowed_area": FENCE},
                      "nofence": {"url": "http://x", "motion": True}}}
    robots = {n: Fake() for n in cfg["robots"]}
    app = create_app(cfg, robots, watchdog_seconds=0.05)
    with TestClient(app) as c:
        def call(key, method, path, robot="r", **body):
            return c.request(method, f"/v1/robots/{robot}/{path}", headers={"X-Robot-Key": key}, json=body or None)
        yield call, robots, cfg, af, kf


def test_keys(env):
    call, *_ = env
    assert call("", "GET", "status").status_code == 401
    assert call("nope", "GET", "status").status_code == 401
    assert call("old", "GET", "status").status_code == 401
    assert call("gone", "GET", "status").status_code == 401
    assert call("other", "GET", "status").status_code == 403
    assert call("reader", "GET", "status").json()["battery"] == 90
    assert call("reader", "POST", "goto", x=5, y=5).status_code == 403
    assert call("reader", "GET", "status", robot="zzz").status_code == 404


def test_revoke_is_immediate(env):
    call, _, _, _, kf = env
    assert call("reader", "GET", "status").status_code == 200
    kf.write_text("{}")
    assert call("reader", "GET", "status").status_code == 401


def test_motion_rules(env):
    call, robots, cfg, *_ = env
    assert call("builder", "POST", "goto", x=50, y=50).status_code == 200
    assert robots["r"].calls == [("goto", 50, 50)]
    assert call("builder", "POST", "goto", x=500, y=50).status_code == 403
    assert call("builder", "POST", "goto", x=50.5, y=50).status_code == 422
    assert call("builder", "POST", "goto", robot="still", x=50, y=50).status_code == 403
    assert call("builder", "POST", "goto", robot="nofence", x=50, y=50).status_code == 403
    assert call("builder", "POST", "zone", x1=10, y1=10, x2=60, y2=60).status_code == 200
    assert call("builder", "POST", "zone", x1=10, y1=10, x2=160, y2=60).status_code == 403
    assert call("builder", "POST", "zone", x1=60, y1=10, x2=10, y2=60).status_code == 422
    robots["r"].state = "cleaning"
    assert call("builder", "POST", "goto", x=50, y=50).status_code == 409
    robots["r"].state, robots["r"].battery = "docked", 10
    assert call("builder", "POST", "goto", x=50, y=50).status_code == 409
    robots["r"].battery, cfg["quiet_hours"] = 90, "00:00-23:59"
    assert call("builder", "POST", "goto", x=50, y=50).status_code == 403
    assert len(robots["r"].calls) == 2 and not robots["still"].calls and not robots["nofence"].calls


def test_driving(env):
    call, robots, *_ = env
    r = robots["r"]
    assert call("driver", "POST", "drive/start").status_code == 403          # not armed
    assert call("driver", "POST", "drive/arm", minutes=5).status_code == 403  # drivers cannot arm
    assert call("staff", "POST", "drive/arm", minutes=5).status_code == 200
    assert call("builder", "POST", "drive/start").status_code == 403
    assert call("driver", "POST", "drive/start").status_code == 200
    assert call("driver2", "POST", "drive/start").status_code == 409
    assert call("driver2", "POST", "drive/move", velocity=0.1, angle=0).status_code == 409
    assert call("driver", "POST", "drive/move", velocity=1, angle=170).status_code == 200
    assert ("drive", 0.4, 90.0) in r.calls                                    # speed and turn are capped
    assert call("driver", "POST", "drive/move", velocity=9, angle=0).status_code == 422
    assert call("builder", "POST", "goto", x=5, y=5).status_code == 409
    assert call("reader", "POST", "stop").status_code == 200                  # anyone can stop
    assert r.calls[-2:] == [("basic", "stop"), ("drive_enable", False)]
    assert call("driver", "POST", "drive/move", velocity=0.1, angle=0).status_code == 409


def test_deadman_and_fence(env):
    call, robots, *_ = env
    r = robots["r"]
    call("staff", "POST", "drive/arm", minutes=5)
    call("driver", "POST", "drive/start")
    time.sleep(0.8)                                                            # driver goes silent
    assert r.calls[-1] == ("drive_enable", False)
    assert call("driver", "POST", "drive/move", velocity=0.1, angle=0).status_code == 409
    call("driver", "POST", "drive/start")
    r.map_ = {**r.map_, "robot": {"x": 900, "y": 900, "angle": 0}}             # robot left the area
    time.sleep(0.3)
    assert r.calls[-1] == ("drive_enable", False)
    r.map_ = simplify(MAP)
    call("driver", "POST", "drive/start")
    assert call("staff", "POST", "drive/disarm").status_code == 200
    assert call("driver", "POST", "drive/start").status_code == 403


def test_rate_audit_and_down(env):
    call, robots, _, af, _ = env
    codes = [call("builder", "POST", "locate").status_code for _ in range(8)]
    assert codes.count(429) == 2
    assert all(call("reader", "POST", "stop").status_code == 200 for _ in range(40))
    robots["r"].down = True
    assert call("reader", "GET", "status").status_code == 502
    assert call("reader", "POST", "stop").status_code == 502
    text = af.read_text()
    assert '"rate limit' not in text and "slow down" in text and '"who": "builder"' in text
    assert p.hash_key("builder") not in text


def test_map_hides_obstacles():
    m = simplify(MAP)
    assert "Shoes" not in json.dumps(m)
    s = svg(m, FENCE)
    assert "&lt;b&gt;Lab" in s and "<b>" not in s and s.count("<path") == 2


def test_quiet_hours():
    t = lambda h, m: dt.datetime(2026, 12, 22, h, m)  # noqa: E731
    assert p.in_quiet("03:00-04:00", t(3, 0)) and not p.in_quiet("03:00-04:00", t(4, 0))
    assert p.in_quiet("22:00-05:00", t(23, 0)) and p.in_quiet("22:00-05:00", t(1, 0)) and not p.in_quiet("22:00-05:00", t(12, 0))


@pytest.mark.skipif(not os.environ.get("ROBOT_MOCK_URL"), reason="simulated robot not running")
def test_against_simulated_robot(tmp_path):
    kf = tmp_path / "k.json"
    kf.write_text(json.dumps({p.hash_key("s"): {"name": "s", "level": "staff", "robots": ["*"], "expires": "2099-01-01"}}))
    cfg = {"keys_file": str(kf), "audit_file": str(tmp_path / "a.jsonl"), "quiet_hours": "", "robots": {"sim": {
        "url": os.environ["ROBOT_MOCK_URL"], "motion": True, "min_battery": 0,
        "allowed_area": [{"x1": 0, "y1": 0, "x2": 5000, "y2": 5000}]}}}
    with TestClient(create_app(cfg)) as c:
        def do(method, path, **b):
            return c.request(method, "/v1/robots/sim/" + path, headers={"X-Robot-Key": "s"}, json=b or None)
        do("POST", "stop")
        assert do("GET", "status").json()["state"] != "unknown"
        m = do("GET", "map").json()
        assert m["robot"] and m["dock"] and m["layers"]
        assert do("GET", "map.svg").text.startswith("<svg")
        assert do("POST", "locate").status_code == 200
        # go-to first: after manual driving the simulator's own position is fractional and it refuses go-to
        r = do("POST", "goto", x=1200, y=1200)
        assert r.status_code == 200, r.text
        time.sleep(2.5)
        assert do("GET", "map").json()["robot"]["x"] == 1200
        assert do("POST", "drive/arm", minutes=1).status_code == 200
        assert do("POST", "drive/start").status_code == 200
        before = do("GET", "map").json()["robot"]
        assert do("POST", "drive/move", velocity=0.3, angle=0).status_code == 200
        assert do("POST", "drive/move", velocity=0, angle=60).status_code == 200
        time.sleep(0.6)  # the simulator applies a move after 250 ms
        after = do("GET", "map").json()["robot"]
        assert before != after, (before, after)
        assert do("POST", "drive/stop").status_code == 200
        assert do("POST", "home").status_code == 200
