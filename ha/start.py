"""Starts Home Assistant in the sandbox container.

Two jobs before handing over:
1. Let it answer through the Codespaces web address. That proxy adds X-Forwarded-For, and Home Assistant
   replies "400 Bad Request" unless its settings trust the proxy. Those settings now live in .storage/http.
2. Run as the owner of the ha/config folder, so files it saves can still be edited and committed by you.
"""
import json
import os
import pathlib

CONFIG = pathlib.Path("/config")
STORE = CONFIG / ".storage"
HTTP = STORE / "http"


def seed():
    # Start from this version's own defaults, because a partial file stops Home Assistant from starting.
    from homeassistant.components.http import config as c
    stable = {**c._DEFAULT_CONFIG, "use_x_forwarded_for": True,
              "trusted_proxies": ["127.0.0.0/8", "::1/128", "172.16.0.0/12"]}
    return {"version": c.STORAGE_VERSION, "minor_version": c.STORAGE_MINOR_VERSION, "key": c.STORAGE_KEY,
            "data": {"stable": stable, "pending": None, "yaml_migration_done": True}}


owner = CONFIG.stat()
STORE.mkdir(exist_ok=True)
if not HTTP.exists():
    HTTP.write_text(json.dumps(seed()))
if os.getuid() == 0 and owner.st_uid != 0:
    for p in (STORE, *STORE.rglob("*")):
        os.chown(p, owner.st_uid, owner.st_gid)
    os.setgroups([])
    os.setgid(owner.st_gid)
    os.setuid(owner.st_uid)
    os.environ["HOME"] = "/tmp"
os.execvp("python3", ["python3", "-m", "homeassistant", "--config", str(CONFIG)])
