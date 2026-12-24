"""Attacks and accidents the Robot API must survive."""
import asyncio
import json
import threading
import time

import httpx
import pytest
from test_api import MAP, env  # noqa: F401

from robot_api.robot import Robot


def start_driving(call):
    assert call("staff", "POST", "drive/arm", minutes=5).status_code == 200
    assert call("driver", "POST", "drive/start").status_code == 200


def slow(robot, name, seconds, before=None):
    """Make one robot call slow, as a busy robot would be."""
    real = getattr(robot, name)

    async def f(*a):
        if before:
            before.set()
        await asyncio.sleep(seconds)
        return await real(*a)
    setattr(robot, name, f)


@pytest.mark.parametrize("path,body", [("goto", {"x": 50, "y": 50}), ("zone", {"x1": 1, "y1": 1, "x2": 9, "y2": 9})])
def test_stop_beats_a_move_that_is_still_being_checked(env, path, body):  # noqa: F811
    call, robots, *_ = env
    r, seen, out = robots["r"], threading.Event(), {}
    slow(r, "status", 0.4, seen)
    t = threading.Thread(target=lambda: out.update(code=call("builder", "POST", path, **body).status_code))
    t.start()
    seen.wait(2)
    assert call("reader", "POST", "stop").status_code == 200
    t.join()
    assert out["code"] == 409 and path not in [c[0] for c in r.calls], r.calls


def test_stop_repeats_when_the_move_was_already_on_its_way(env):  # noqa: F811
    call, robots, *_ = env
    r, seen = robots["r"], threading.Event()
    slow(r, "goto", 0.4, seen)
    t = threading.Thread(target=lambda: call("builder", "POST", "goto", x=50, y=50))
    t.start()
    seen.wait(2)
    call("reader", "POST", "stop")
    t.join()
    names = [c for c in r.calls]
    assert names[-1] == ("basic", "stop") and ("goto", 50, 50) in names, names


def test_stop_beats_a_drive_start(env):  # noqa: F811
    call, robots, *_ = env
    r, seen, out = robots["r"], threading.Event(), {}
    call("staff", "POST", "drive/arm", minutes=5)
    slow(r, "status", 0.4, seen)
    t = threading.Thread(target=lambda: out.update(code=call("driver", "POST", "drive/start").status_code))
    t.start()
    seen.wait(2)
    call("reader", "POST", "stop")
    t.join()
    assert out["code"] == 409 and ("drive_enable", True) not in r.calls


def test_stop_still_ends_driving_when_the_robot_refuses_plain_stop(env):  # noqa: F811
    call, robots, *_ = env
    r = robots["r"]
    start_driving(call)

    async def refuse(*_a):
        raise httpx.HTTPStatusError("no", request=httpx.Request("PUT", "http://x"), response=httpx.Response(400))
    r.basic = refuse
    call("reader", "POST", "stop")
    assert ("drive_enable", False) in r.calls


def test_a_failed_drive_end_is_retried(env):  # noqa: F811
    call, robots, *_ = env
    r = robots["r"]
    start_driving(call)
    r.down = True
    time.sleep(0.8)
    assert ("drive_enable", False) not in r.calls
    r.down = False
    time.sleep(0.5)
    assert ("drive_enable", False) in r.calls


def test_watchdog_survives_a_garbled_answer(env):  # noqa: F811
    call, robots, *_ = env
    r = robots["r"]
    start_driving(call)
    real, n = r.drive_enable if hasattr(r, "drive_enable") else None, {"i": 0}

    async def garbled(on):
        n["i"] += 1
        if n["i"] == 1:
            raise ValueError("not JSON")
        await real(on)
    r.drive_enable = garbled
    time.sleep(1.0)
    assert r.calls[-1] == ("drive_enable", False)
    start_driving(call)
    time.sleep(0.8)
    assert r.calls[-1] == ("drive_enable", False)  # and it still guards the next session


def test_one_dead_robot_does_not_delay_the_others(env):  # noqa: F811
    call, robots, cfg, *_ = env
    slow(robots["still"], "map", 5)
    units = call.__closure__ and next(c.cell_contents for c in call.__closure__ if hasattr(c.cell_contents, "app")).app.state.units
    u = units["still"]
    u.lease.arm(5); u.lease.start("ghost"); u.lease.idle = 100  # noqa: E702
    u.fence_checked = 0.0
    time.sleep(0.2)
    start_driving(call)
    time.sleep(0.9)
    assert robots["r"].calls[-1] == ("drive_enable", False)


def test_a_driver_cannot_reset_the_session_clock(env):  # noqa: F811
    call, robots, *_ = env
    start_driving(call)
    assert call("driver", "POST", "drive/start").status_code == 409


@pytest.mark.parametrize("raw", ['{"velocity": NaN, "angle": 0}', '{"velocity": 0.1, "angle": Infinity}', '{"velocity": 0.1, "angle": NaN}'])
def test_nan_and_infinity_never_reach_the_robot(env, raw):  # noqa: F811
    call, robots, *_ = env
    c = next(c.cell_contents for c in call.__closure__ if hasattr(c.cell_contents, "app"))
    start_driving(call)
    n = len(robots["r"].calls)
    x = c.post("/v1/robots/r/drive/move", headers={"X-Robot-Key": "driver", "Content-Type": "application/json"}, content=raw)
    assert x.status_code == 422 and not [k for k in robots["r"].calls[n:] if k[0] == "drive"]


def test_strangers_cannot_fill_the_disk(env):  # noqa: F811
    call, _, _, af, _ = env
    for _i in range(200):
        call("bad", "POST", "locate", robot="x" * 3000)
    assert af.stat().st_size < 40_000
    assert call("reader", "GET", "status").status_code == 200  # and real keys still work


def test_big_bodies_are_refused_before_the_key_check(env):  # noqa: F811
    call, *_ = env
    c = next(c.cell_contents for c in call.__closure__ if hasattr(c.cell_contents, "app"))
    assert c.post("/v1/robots/r/goto", content=b"x" * 200_000).status_code == 413

    def chunks():
        for _i in range(50):
            yield b"x" * 1000
    assert c.post("/v1/robots/r/goto", content=chunks()).status_code in (411, 413)


def test_robot_password_never_goes_to_a_proxy(monkeypatch):
    monkeypatch.setenv("HTTP_PROXY", "http://proxy.invalid:1")
    assert Robot("http://robot.invalid", ("u", "p")).http.trust_env is False


def test_broken_key_file_or_keys_fail_closed(env):  # noqa: F811  (already safe)
    call, robots, _, _, kf = env
    good = json.loads(kf.read_text())
    for bad in ("", "[]", "null", json.dumps({k: {**v, "expires": None} for k, v in good.items()}),
                json.dumps({k: {**v, "level": "root"} for k, v in good.items()}), json.dumps({k: "x" for k in good})):
        kf.write_text(bad)
        assert call("staff", "POST", "goto", x=5, y=5).status_code in (401, 403, 503), bad[:60]
    assert not robots["r"].calls
