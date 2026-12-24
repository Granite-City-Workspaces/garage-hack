"""Tiny Robot API client. Set ROBOT_API_URL and ROBOT_API_KEY first."""
import os

import httpx


class Garage:
    def __init__(self, robot="sim"):
        self.robot = robot
        self.http = httpx.Client(base_url=os.environ.get("ROBOT_API_URL", "http://127.0.0.1:8790"),
                                 headers={"X-Robot-Key": os.environ["ROBOT_API_KEY"]}, timeout=10)

    def _do(self, method, path, **kw):
        r = self.http.request(method, f"/v1/robots/{self.robot}/{path}", **kw)
        if r.is_error:
            raise SystemExit(f"{path}: {r.status_code} {r.json().get('error', r.text)}")
        return r

    def get(self, path):
        return self._do("GET", path)

    def post(self, path, **body):
        return self._do("POST", path, json=body or None).json()
