"""Checks a Reachy routine and plays it on the pretend robot.

    python projects/reachy/routine.py projects/reachy/routines/hello.json
    python projects/reachy/routine.py --list          every emotion and dance

A routine is a list of steps in a .json file. It can only move him and play his built-in emotions and dances,
so staff can play it on the real Reachy without running anyone's code. See README.md for the steps.
"""
import json
import math
import re
import sys
import time
import urllib.error
import urllib.request

ROBOT = "http://127.0.0.1:8000"
LIBRARY = "pollen-robotics/reachy-mini-{}s-library"
HEAD = {"yaw": 0.8, "pitch": 0.5, "roll": 0.5, "x": 0.02, "y": 0.02, "z": 0.02}  # furthest allowed: radians, then meters
EARS, BODY, TWIST = 2.0, 1.0, 1.1  # antennas, base, and head turned against base, in radians
STEPS, TOTAL = 60, 120             # most steps, and most seconds of moves and waits you set yourself
NAME = re.compile(r"[a-z0-9_-]{1,40}")


class Bad(ValueError):
    pass


def number(step, name, low, high, default=None):
    value = step.get(name, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
        raise Bad(f"{name} must be a number from {low} to {high}")
    return value


def check_move(step):
    extra = set(step) - {"move", "seconds", *HEAD, "body", "antennas"}
    if extra:
        raise Bad("move doesn't know " + ", ".join(sorted(map(str, extra))))
    if step["move"] is not True:
        raise Bad('write "move": true')
    head = {k: number(step, k, -far, far, 0) for k, far in HEAD.items()}
    ears = step.get("antennas", [0, 0])
    if not isinstance(ears, list) or len(ears) != 2:
        raise Bad("antennas takes two numbers, right then left")
    ears = [number({"antennas": e}, "antennas", -EARS, EARS) for e in ears]
    body = number(step, "body", -BODY, BODY, 0)
    if abs(head["yaw"] - body) > TWIST:
        raise Bad(f"yaw and body may differ by {TWIST} at most")
    return {"duration": number(step, "seconds", 0.3, 5, 0.8), "head_pose": head, "antennas": ears, "body_yaw": body}


def check(routine, known):
    """Returns the steps ready to play, or raises Bad. known is {"emotion": [names], "dance": [names]}."""
    if not isinstance(routine, list) or not 1 <= len(routine) <= STEPS:
        raise Bad(f"a routine is a list of 1 to {STEPS} steps")
    ready, total = [], 0
    for n, step in enumerate(routine, 1):
        try:
            kind = [k for k in ("move", "emotion", "dance", "wait") if isinstance(step, dict) and k in step]
            if len(kind) != 1:
                raise Bad("needs one of: move, emotion, dance, wait")
            kind = kind[0]
            if kind == "move":
                body = check_move(step)
                total += body["duration"]
                ready.append((kind, body))
                continue
            if len(step) != 1:
                raise Bad(f"{kind} takes nothing else")
            if kind == "wait":
                ready.append((kind, number(step, "wait", 0, 10)))
                total += step["wait"]
            else:
                name = step[kind]
                if not isinstance(name, str) or not NAME.fullmatch(name) or name not in known[kind]:
                    raise Bad(f"no {kind} called {name!r}. See --list")
                ready.append((kind, name))
        except Bad as problem:
            raise Bad(f"step {n}: {problem}") from None
    if total > TOTAL:
        raise Bad(f"moves and waits add up to {total:.0f} seconds, the most is {TOTAL}")
    return ready


def call(method, path, body=None):
    data = json.dumps(body or {}).encode() if method == "POST" else None
    request = urllib.request.Request(ROBOT + path, data=data, method=method, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=20) as answer:
        return json.load(answer)


def known_moves(call=call):
    return {kind: call("GET", "/api/move/recorded-move-datasets/list/" + LIBRARY.format(kind)) for kind in ("emotion", "dance")}


def settle(call, seconds=30):
    """Waits for the running move to end. He ignores a move that arrives while another one is running."""
    end = time.monotonic() + seconds
    time.sleep(0.2)
    while call("GET", "/api/move/running"):
        if time.monotonic() > end:
            raise RuntimeError("a move did not end")
        time.sleep(0.1)


def missed(call, asked):
    """Which parts did not get to where the move asked. Combined turns can be out of reach."""
    now = call("GET", "/api/state/full")
    off = [k for k, v in asked["head_pose"].items() if abs(now["head_pose"][k] - v) > (0.1 if k in ("yaw", "pitch", "roll") else 0.01)]
    return off + (["body"] if abs(now["body_yaw"] - asked["body_yaw"]) > 0.1 else [])


def play(steps, call=call, tell=print):
    """Wakes him, plays the steps, and always puts him back to sleep with the motors off."""
    call("POST", "/api/motors/set_mode/enabled")
    try:
        call("POST", "/api/move/play/wake_up")
        settle(call)
        for n, (kind, what) in enumerate(steps, 1):
            tell(f"{n}. {kind} {json.dumps(what) if kind == 'move' else what}")
            if kind == "wait":
                time.sleep(what)
            elif kind == "move":
                call("POST", "/api/move/goto", what)
                settle(call)
                off = missed(call, what)
                if off:
                    tell(f"   he could not get all the way there: {', '.join(off)}. Try a smaller move.")
            else:
                call("POST", f"/api/move/play/recorded-move-dataset/{LIBRARY.format(kind)}/{what}")
                settle(call)
    finally:
        for running in call("GET", "/api/move/running"):
            call("POST", "/api/move/stop", {"uuid": running["uuid"]})
        call("POST", "/api/move/play/goto_sleep")
        settle(call)
        call("POST", "/api/motors/set_mode/disabled")


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    try:
        known = known_moves()
        if sys.argv[1] == "--list":
            for kind, names in known.items():
                print(f"\n{kind}s:", " ".join(sorted(names)))
            return
        with open(sys.argv[1], encoding="utf-8") as f:
            steps = check(json.load(f), known)
        play(steps)
        print("Done.")
    except (Bad, json.JSONDecodeError) as problem:
        sys.exit(f"Not a routine he can play: {problem}")
    except urllib.error.URLError as problem:
        sys.exit(f"Reachy is not answering ({problem}). If the sandbox just started, wait a minute and try again.")


if __name__ == "__main__":
    main()
