"""Small Valetudo client plus map helpers. Works with a real robot or Valetudo's own simulated robot."""
import html

import httpx

CAP = "/api/v2/robot/capabilities/"
BUSY = {"cleaning", "moving", "returning", "manual_control"}


class Robot:
    def __init__(self, url, auth=None, transport=None):
        self.http = httpx.AsyncClient(base_url=url, auth=auth, timeout=6, transport=transport,
                                      trust_env=False)  # never send the robot's password to a proxy
        self._caps = None

    async def _get(self, path):
        r = await self.http.get(path)
        r.raise_for_status()
        return r.json()

    async def _put(self, cap, body):
        r = await self.http.put(CAP + cap, json=body)
        r.raise_for_status()

    async def caps(self):
        if self._caps is None:
            self._caps = set(await self._get("/api/v2/robot/capabilities"))
        return self._caps

    async def status(self):
        out = {"state": "unknown", "flag": None, "battery": None, "dock": {}, "attachments": {}}
        for a in await self._get("/api/v2/robot/state/attributes"):
            c = a.get("__class")
            if c == "StatusStateAttribute":
                out["state"], out["flag"] = a.get("value"), a.get("flag")
            elif c == "BatteryStateAttribute":
                out["battery"] = a.get("level")
            elif c == "DockComponentStateAttribute":
                out["dock"][a.get("type")] = a.get("value")
            elif c == "AttachmentStateAttribute":
                out["attachments"][a.get("type")] = a.get("attached")
        return out

    async def map(self):
        return simplify(await self._get("/api/v2/robot/state/map"))

    async def basic(self, action):
        await self._put("BasicControlCapability", {"action": action})

    async def locate(self):
        await self._put("LocateCapability", {"action": "locate"})

    async def goto(self, x, y):
        await self._put("GoToLocationCapability", {"action": "goto", "coordinates": {"x": x, "y": y}})

    async def zone(self, x1, y1, x2, y2):
        pts = {"pA": {"x": x1, "y": y1}, "pB": {"x": x2, "y": y1}, "pC": {"x": x2, "y": y2}, "pD": {"x": x1, "y": y2}}
        await self._put("ZoneCleaningCapability", {"action": "clean", "zones": [{"points": pts}], "iterations": 1})

    async def _drive_cap(self):
        c = await self.caps()
        for name in ("HighResolutionManualControlCapability", "ManualControlCapability"):
            if name in c:
                return name
        raise RuntimeError("this robot has no manual driving")

    async def drive_enable(self, on):
        await self._put(await self._drive_cap(), {"action": "enable" if on else "disable"})

    async def drive(self, velocity, angle):
        """velocity -1..1, angle -180..180. Simulated and older robots only take four step commands."""
        cap = await self._drive_cap()
        if cap.startswith("High"):
            return await self._put(cap, {"action": "move", "vector": {"velocity": velocity, "angle": angle}})
        if abs(angle) > 20:
            step = "rotate_clockwise" if angle > 0 else "rotate_counterclockwise"
        elif abs(velocity) > 0.05:
            step = "forward" if velocity > 0 else "backward"
        else:
            return
        await self._put(cap, {"action": "move", "movementCommand": step})


def simplify(m):
    """Floor plan, rooms, robot and dock only. Obstacles, photos and paths are left out on purpose."""
    out = {"unit": "cm", "pixel": m["pixelSize"], "size": m["size"], "layers": [], "robot": None, "dock": None}
    for la in m.get("layers", []):
        p = la.get("compressedPixels") or []
        out["layers"].append({"type": la["type"], "name": la["metaData"].get("name"),
                              "id": la["metaData"].get("segmentId"), "area_cm2": la["metaData"].get("area"),
                              "runs": [p[i:i + 3] for i in range(0, len(p) - 2, 3)]})
    for e in m.get("entities", []):
        if e["type"] == "robot_position":
            out["robot"] = {"x": e["points"][0], "y": e["points"][1], "angle": e["metaData"].get("angle")}
        elif e["type"] == "charger_location":
            out["dock"] = {"x": e["points"][0], "y": e["points"][1]}
    return out


COLORS = ["#8ecae6", "#ffd166", "#a7c957", "#f4a261", "#cdb4db", "#90be6d"]


def svg(m, fence=()):
    px = m["pixel"]
    runs = [r for la in m["layers"] for r in la["runs"]]
    if not runs:
        return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"/>'
    x0, y0 = min(r[0] for r in runs), min(r[1] for r in runs)
    x1, y1 = max(r[0] + r[2] for r in runs), max(r[1] + 1 for r in runs)
    pad = 4
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0 - pad} {y0 - pad} {x1 - x0 + 2 * pad} {y1 - y0 + 2 * pad}">']
    n = 0
    for la in sorted(m["layers"], key=lambda la: la["type"] == "wall"):
        if la["type"] == "wall":
            color = "#333333"
        elif la["type"] == "segment":
            color, n = COLORS[n % len(COLORS)], n + 1
        else:
            color = "#dddddd"
        d = "".join(f"M{x} {y}h{w}v1h-{w}z" for x, y, w in la["runs"])
        title = f"<title>{html.escape(str(la['name']))}</title>" if la["name"] else ""
        s.append(f'<path fill="{color}" d="{d}">{title}</path>')
    for a in fence:
        s.append(f'<rect x="{a["x1"] / px}" y="{a["y1"] / px}" width="{(a["x2"] - a["x1"]) / px}" '
                 f'height="{(a["y2"] - a["y1"]) / px}" fill="none" stroke="#d62828" stroke-dasharray="3 2"/>')
    r = max(3, (x1 - x0) / 60)
    if m["dock"]:
        s.append(f'<rect x="{m["dock"]["x"] / px - r}" y="{m["dock"]["y"] / px - r}" width="{2 * r}" height="{2 * r}" fill="#2a9d8f"/>')
    if m["robot"]:
        s.append(f'<circle cx="{m["robot"]["x"] / px}" cy="{m["robot"]["y"] / px}" r="{r}" fill="#d62828"/>')
    return "".join(s) + "</svg>"
