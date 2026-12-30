"""A pretend Reachy Mini. It answers a few of the real robot's web calls and prints what it would do.

    python projects/reachy/sim.py
"""
import json
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ADDRESS = ("127.0.0.1", 8000)  # this computer only
PLAY = {"/api/move/play/wake_up": "wakes up", "/api/move/play/goto_sleep": "goes to sleep"}
HEAD = ("x", "y", "z", "roll", "pitch", "yaw")


def describe(body):
    """Turns a goto request into words. Raises ValueError if the real robot would refuse it."""
    if not isinstance(body, dict) or not isinstance(body.get("duration"), (int, float)):
        raise ValueError("duration (seconds) is required")
    said = []
    head = body.get("head_pose")
    if head is not None:
        if not isinstance(head, dict) or not all(isinstance(v, (int, float)) for v in head.values()) or set(head) - set(HEAD):
            raise ValueError("head_pose takes numbers named " + ", ".join(HEAD))
        said.append("head " + (" ".join(f"{k}={v:+.2f}" for k, v in head.items() if v) or "straight"))
    ears = body.get("antennas")
    if ears is not None:
        if not isinstance(ears, list) or len(ears) != 2 or not all(isinstance(v, (int, float)) for v in ears):
            raise ValueError("antennas takes two numbers")
        said.append(f"antennas {ears[0]:+.2f} {ears[1]:+.2f}")
    if not said:
        raise ValueError("send head_pose or antennas")
    return f"{', '.join(said)} over {body['duration']} s"


class Robot(BaseHTTPRequestHandler):
    def reply(self, code, data):
        raw = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        # A web page you visit must not be able to drive the robot.
        if self.headers.get("Origin"):
            return self.reply(403, {"detail": "not from a web page"})
        try:
            if self.path in PLAY:
                said = PLAY[self.path]
            elif self.path == "/api/move/goto":
                said = describe(json.loads(raw))
            else:
                return self.reply(404, {"detail": "the pretend robot doesn't know this call"})
        except ValueError as e:
            return self.reply(422, {"detail": str(e)})
        print("Reachy", said, flush=True)
        self.reply(200, {"uuid": str(uuid.uuid4())})

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    print("Pretend Reachy is listening. Ctrl+C to stop.", flush=True)
    ThreadingHTTPServer(ADDRESS, Robot).serve_forever()
