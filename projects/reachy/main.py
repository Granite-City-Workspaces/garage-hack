"""Say hello in Python: wake up, look around, wiggle, bow, sleep. Change the moves in hello()."""
import json
import time
import urllib.error
import urllib.request

ROBOT = "http://127.0.0.1:8000"  # the pretend robot


def call(path, body=None):
    request = urllib.request.Request(ROBOT + path, data=json.dumps(body or {}).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
    urllib.request.urlopen(request, timeout=10).close()


def play(name, seconds=3):
    call(f"/api/move/play/{name}")
    time.sleep(seconds)  # the call returns at once, and he ignores a new move until this one ends


def move(seconds=0.8, antennas=None, **head):
    """Head angles are in radians: yaw turns, pitch nods, roll tilts. Antennas are radians too."""
    body = {"duration": seconds}
    if head:
        body["head_pose"] = head
    if antennas:
        body["antennas"] = antennas
    call("/api/move/goto", body)
    time.sleep(seconds + 0.1)


def hello():
    call("/api/motors/set_mode/enabled")  # without this he stays limp
    play("wake_up")
    for yaw in (0.4, -0.4, 0):
        move(yaw=yaw)
    for ear in (0.7, -0.7, 0):
        move(0.4, antennas=[ear, -ear])
    move(pitch=0.35)
    move(pitch=0)
    play("goto_sleep")
    call("/api/motors/set_mode/disabled")


if __name__ == "__main__":
    try:
        hello()
    except urllib.error.HTTPError as e:
        print("The robot refused that:", e.read().decode())
    except urllib.error.URLError:
        print("Reachy is not answering. If the sandbox just started, wait a minute and try again.")
