"""Checks the running sandbox. Run inside the workspace, after bootstrap: python -m pytest -q tests"""
import pathlib
import socket
import subprocess
import sys
import time

import httpx
import pytest
from websockets.sync.client import connect

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "examples"))
from garage import _http, do, fire, state  # noqa: E402


def attr(entity, name):
    return state(entity)["attributes"].get(name)


def until(check, seconds=20):
    end = time.time() + seconds
    while time.time() < end:
        if check():
            return True
        time.sleep(0.5)
    return False


@pytest.mark.parametrize("entity", [
    "media_player.garage", "media_player.garage_cave", "media_player.garage_lobby",
    "light.garage_vibe", "sensor.garage_now_playing", "vacuum.garage"])
def test_every_entity_is_ready(entity):
    assert state(entity)["state"] not in ("unknown", "unavailable")


def test_works_behind_the_codespaces_address():
    r = httpx.get("http://127.0.0.1:8123/manifest.json", headers={"X-Forwarded-For": "203.0.113.9"})
    assert r.status_code == 200


def test_live_updates_work_behind_the_codespaces_address():
    with connect("ws://127.0.0.1:8123/api/websocket", origin="https://example.app.github.dev",
                 additional_headers={"X-Forwarded-For": "203.0.113.9", "X-Forwarded-Proto": "https"}) as ws:
        assert "auth_required" in ws.recv()


def test_login_is_needed():
    assert httpx.get("http://127.0.0.1:8123/api/states").status_code == 401
    assert httpx.get("http://127.0.0.1:8790/v1/robots").status_code == 401


@pytest.mark.parametrize("address", ["192.168.1.1", "10.0.0.1", "172.31.255.254", "169.254.169.254", "100.64.0.1"])
def test_the_sandbox_cannot_reach_a_local_network(address):
    """Refused at once. A slow timeout would mean the block in docker/net.sh is missing."""
    began = time.time()
    with pytest.raises(OSError) as e:
        socket.create_connection((address, 80), timeout=5)
    assert not isinstance(e.value, TimeoutError) and time.time() - began < 2


def test_nobody_in_the_workspace_can_lift_the_block():
    r = subprocess.run("sudo iptables -F OUTPUT || iptables -F OUTPUT", shell=True, capture_output=True)
    assert r.returncode


def test_the_internet_still_works():
    assert httpx.get("https://pypi.org/simple/httpx/", timeout=20).is_success


def test_no_device_discovery():
    loaded = set(_http.get("/api/config").json()["components"])
    assert not loaded & {"zeroconf", "ssdp", "dhcp", "bluetooth", "usb", "default_config", "cloud"}


def test_music_plays_skips_and_is_capped():
    do("media_player.media_play", "media_player.garage")
    assert state("media_player.garage")["state"] == "playing"
    before = attr("media_player.garage", "media_title")
    do("media_player.media_next_track", "media_player.garage")
    assert until(lambda: attr("media_player.garage", "media_title") != before)
    do("media_player.volume_set", "media_player.garage", volume_level=1.0)
    assert until(lambda: attr("media_player.garage", "volume_level") == 0.75)


def test_mute():
    for tv in ("media_player.garage", "media_player.garage_cave", "media_player.garage_lobby"):
        if tv != "media_player.garage":
            do("media_player.turn_on", tv)  # mute is hidden while a TV is off
        for want in (True, False):
            do("media_player.volume_mute", tv, is_volume_muted=want)
            assert until(lambda: attr(tv, "is_volume_muted") is want)


def test_cave_tv():
    do("media_player.turn_on", "media_player.garage_cave")
    assert until(lambda: state("media_player.garage_cave")["state"] == "on")
    do("media_player.volume_set", "media_player.garage_cave", volume_level=0.9)
    do("media_player.select_source", "media_player.garage_cave", source="HDMI 3")
    assert until(lambda: attr("media_player.garage_cave", "volume_level") == 0.4)
    assert attr("media_player.garage_cave", "source") == "HDMI 3"


def test_lobby_tv_only_steps():
    do("media_player.turn_on", "media_player.garage_lobby")
    loud = float(state("input_number.sim_lobby_volume")["state"])
    do("media_player.volume_up", "media_player.garage_lobby")
    assert until(lambda: float(state("input_number.sim_lobby_volume")["state"]) > loud)
    r = _http.post("/api/services/media_player/volume_set",
                   json={"entity_id": "media_player.garage_lobby", "volume_level": 0.3})
    assert r.is_error
    was = attr("media_player.garage_lobby", "source")
    do("script.garage_lobby_next_input", "script.garage_lobby_next_input")
    assert until(lambda: attr("media_player.garage_lobby", "source") != was)


def test_board_brightness():
    do("light.turn_on", "light.garage_vibe", brightness=200)
    assert until(lambda: attr("light.garage_vibe", "brightness") == 200)


def test_all_off():
    do("media_player.turn_on", "media_player.garage_cave")
    fire("sandbox_all_off")
    assert until(lambda: state("media_player.garage_cave")["state"] == "off"
                 and state("light.garage_vibe")["state"] == "off"
                 and state("media_player.garage")["state"] == "paused")


def test_one_robot_seen_from_both_sides():
    do("vacuum.start", "vacuum.garage")
    assert until(lambda: state("vacuum.garage")["state"] == "cleaning")
    from client_path import robot
    assert robot().get("status").json()["state"] == "cleaning"
    do("vacuum.set_fan_speed", "vacuum.garage", fan_speed="high")
    assert until(lambda: attr("vacuum.garage", "fan_speed") == "high")
    do("vacuum.return_to_base", "vacuum.garage")
    assert until(lambda: state("vacuum.garage")["state"] == "docked", 60)


@pytest.mark.parametrize("name", ["toggle_light", "now_playing", "mood", "robot_trip"])
def test_examples_run(name):
    until(lambda: state("vacuum.garage")["state"] == "docked", 60)
    subprocess.run([sys.executable, f"examples/{name}.py"], cwd=ROOT, check=True, timeout=90)


def test_setup_twice_changes_nothing():
    before = (ROOT / ".env").read_text()
    subprocess.run([sys.executable, "scripts/bootstrap.py"], cwd=ROOT, check=True, timeout=120)
    assert (ROOT / ".env").read_text() == before
