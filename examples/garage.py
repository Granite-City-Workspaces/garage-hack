"""Small helper for talking to the sandbox Home Assistant. Reads your token from .env."""
import os
import pathlib

import httpx


def load_env():
    path = pathlib.Path(__file__).resolve().parent.parent / ".env"
    if path.exists():
        for line in path.read_text().splitlines():
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


load_env()
if "HA_TOKEN" not in os.environ:
    raise SystemExit("No token yet. Run: python scripts/bootstrap.py")
_http = httpx.Client(base_url=os.environ["HA_URL"], timeout=20,
                     headers={"Authorization": "Bearer " + os.environ["HA_TOKEN"]})


def state(entity):
    """state('light.garage_vibe') -> {'state': 'on', 'attributes': {...}}"""
    r = _http.get(f"/api/states/{entity}")
    r.raise_for_status()
    return r.json()


def do(action, entity, **data):
    """do('light.turn_on', 'light.garage_vibe', brightness=200)"""
    domain, name = action.split(".")
    r = _http.post(f"/api/services/{domain}/{name}", json={"entity_id": entity, **data})
    if r.is_error:
        raise SystemExit(f"{action} on {entity} failed: {r.status_code} {r.text}")


def fire(event, **data):
    """fire('sandbox_all_off')"""
    _http.post(f"/api/events/{event}", json=data).raise_for_status()
