"""Sets up your sandbox login and keys. Safe to run again: it keeps what already works.

Run inside the workspace: python scripts/bootstrap.py
Writes .env (never committed) with your Home Assistant login and token, and your Robot API key.
"""
import json
import os
import pathlib
import secrets
import subprocess
import sys
import time


def wait_for_tools(marker=pathlib.Path("/tmp/tools-ready"), seconds=300):
    """The workspace installs its Python tools when it starts (see compose.yaml)."""
    end = time.time() + seconds
    if not marker.exists():
        print("Installing your Python tools...", flush=True)
    while not marker.exists():
        if time.time() > end:
            sys.exit("Your Python tools did not install. Check your internet connection, then see docs/help.md.")
        time.sleep(1)


wait_for_tools()
import httpx  # noqa: E402
from websockets.sync.client import connect  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENV, KEYS = ROOT / ".env", ROOT / ".sandbox" / "keys.json"
HA, ROBOT = "http://127.0.0.1:8123", "http://127.0.0.1:8790"
CLIENT = HA + "/"
USER = "builder"


def read_env():
    if not ENV.exists():
        return {}
    try:
        text = ENV.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        sys.exit("Your .env file was saved in a format this can't read. Delete it and make it again in VS Code.")
    lines = (x.split("=", 1) for x in text.splitlines() if "=" in x and not x.startswith("#"))
    return {k.strip(): v.strip() for k, v in lines}


def write_env(env):
    fd = os.open(ENV, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.fchmod(fd, 0o600)  # also when you made the file yourself
    with os.fdopen(fd, "w") as f:
        f.write("# Your own sandbox login and keys. Never commit or share this file.\n")
        f.writelines(f"{k}={v}\n" for k, v in env.items())
    give_back(ENV)


def give_back(path):
    """If this ran as root, hand the file to whoever owns the project folder."""
    o = ROOT.stat()
    if os.getuid() == 0 and o.st_uid != 0:
        os.chown(path, o.st_uid, o.st_gid)


def wait(url, name, seconds=300):
    end, told = time.time() + seconds, False
    while time.time() < end:
        try:
            if httpx.get(url, timeout=5).status_code < 500:
                return
        except httpx.HTTPError:
            pass
        if not told:
            print(f"Waiting for {name} to start. The first time takes a minute or two...", flush=True)
            told = True
        time.sleep(2)
    sys.exit(f"{name} did not start. See docs/help.md, 'Something did not start'.")


def token_ok(token):
    return bool(token) and httpx.get(HA + "/api/", headers={"Authorization": f"Bearer {token}"}, timeout=10).is_success


def exchange(code):
    r = httpx.post(HA + "/auth/token", data={"grant_type": "authorization_code", "code": code, "client_id": CLIENT})
    r.raise_for_status()
    return r.json()["access_token"]


def onboard(password):
    r = httpx.post(HA + "/api/onboarding/users", timeout=30, json={
        "client_id": CLIENT, "name": "Builder", "username": USER, "password": password, "language": "en"})
    r.raise_for_status()
    return exchange(r.json()["auth_code"])


def sign_in(password):
    flow = httpx.post(HA + "/auth/login_flow", json={
        "client_id": CLIENT, "handler": ["homeassistant", None], "redirect_uri": CLIENT}).json()
    r = httpx.post(f"{HA}/auth/login_flow/{flow['flow_id']}", json={
        "client_id": CLIENT, "username": USER, "password": password}).json()
    return exchange(r["result"]) if r.get("type") == "create_entry" else None


def finish_onboarding(access):
    head = {"Authorization": f"Bearer {access}"}
    for step in httpx.get(HA + "/api/onboarding").json():
        if not step["done"] and step["step"] != "user":
            body = {"client_id": CLIENT, "redirect_uri": CLIENT} if step["step"] == "integration" else {}
            httpx.post(f"{HA}/api/onboarding/{step['step']}", headers=head, json=body, timeout=60).raise_for_status()


def long_lived_token(access):
    with connect("ws://127.0.0.1:8123/api/websocket") as ws:
        ws.recv()
        ws.send(json.dumps({"type": "auth", "access_token": access}))
        if json.loads(ws.recv())["type"] != "auth_ok":
            sys.exit("Home Assistant refused the sign-in.")
        ws.send(json.dumps({"id": 1, "type": "auth/long_lived_access_token", "lifespan": 365,
                            "client_name": f"sandbox {secrets.token_hex(3)}"}))
        return json.loads(ws.recv())["result"]


def wait_running(token):
    """The page answers before the room is ready. Wait until Home Assistant says it has finished starting."""
    for _ in range(60):
        r = httpx.get(HA + "/api/config", headers={"Authorization": f"Bearer {token}"}, timeout=10)
        if r.is_success and r.json()["state"] == "RUNNING":
            return
        time.sleep(2)
    sys.exit("Home Assistant is still starting. Wait a minute and run this again.")


def home_assistant(env):
    wait(HA + "/manifest.json", "Home Assistant")
    if token_ok(env.get("HA_TOKEN")):
        return wait_running(env["HA_TOKEN"])
    steps = httpx.get(HA + "/api/onboarding")
    fresh = steps.is_success and not next(s["done"] for s in steps.json() if s["step"] == "user")
    if fresh:
        env["HA_USERNAME"], env["HA_PASSWORD"] = USER, secrets.token_urlsafe(12)
        write_env(env)  # saved before use, so a crash can't lock you out
        access = onboard(env["HA_PASSWORD"])
    else:
        access = env.get("HA_PASSWORD") and sign_in(env["HA_PASSWORD"])
        if not access:
            sys.exit("This sandbox was already set up, but .env is missing or out of date. Run: bash scripts/reset.sh")
    if steps.is_success:
        finish_onboarding(access)
    env["HA_URL"], env["HA_TOKEN"] = HA, long_lived_token(access)
    write_env(env)
    wait_running(env["HA_TOKEN"])


def robot(env):
    wait(ROBOT + "/docs", "the Robot API")
    if env.get("ROBOT_API_KEY"):
        r = httpx.get(ROBOT + "/v1/robots", headers={"X-Robot-Key": env["ROBOT_API_KEY"]})
        if r.status_code not in (401, 403, 503):  # only replace a key the API turns down
            return
    tool = [sys.executable, "keys_tool.py"]
    subprocess.run([*tool, "revoke", str(KEYS), USER], cwd=ROOT / "robots", check=True, stdout=subprocess.DEVNULL)
    out = subprocess.run([*tool, "add", str(KEYS), USER, "--level", "staff", "--robots", "sim", "--days", "365"],
                         cwd=ROOT / "robots", check=True, capture_output=True, text=True)
    give_back(KEYS)
    env["ROBOT_API_URL"], env["ROBOT_API_KEY"] = ROBOT, out.stdout.strip()
    write_env(env)


def main():
    env = read_env()
    home_assistant(env)
    robot(env)
    port = env.get("HA_PORT", "8123")
    name, domain = os.environ.get("CODESPACE_NAME"), os.environ.get("GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN")
    where = f"https://{name}-8123.{domain}" if name and domain else f"http://localhost:{port}"
    print(f"\nYour sandbox is ready.\n\n  Open:     {where}\n  Username: {env['HA_USERNAME']}"
          f"\n  Password: {env['HA_PASSWORD']}\n\nTry it:  python examples/toggle_light.py\n")


if __name__ == "__main__":
    main()
