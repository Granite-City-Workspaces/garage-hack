"""Robot API: the only way Garage builders reach a robot.

Run:  ROBOT_API_CONFIG=config.json uvicorn robot_api.app:create_app --factory --host 127.0.0.1 --port 8790
Motion is refused unless the robot's config says "motion": true AND an allowed area is set.
"""
import asyncio
import contextlib
import json
import logging
import os

import httpx
from fastapi import Depends, FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from . import policy as p
from .robot import BUSY, Robot, svg

log = logging.getLogger("robot-api")
MAX_BODY = 4096


class Point(BaseModel):
    x: int  # Valetudo only takes whole centimeters
    y: int


class Zone(BaseModel):
    x1: int
    y1: int
    x2: int
    y2: int


class Move(BaseModel):
    velocity: float = Field(ge=-1, le=1, allow_inf_nan=False)
    angle: float = Field(ge=-180, le=180, allow_inf_nan=False)


class Arm(BaseModel):
    minutes: int = Field(ge=1, le=60)


class BodyLimit:
    """Refuse large or unsized bodies before anything reads them, key or no key."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            h = dict(scope["headers"])
            n = h.get(b"content-length", b"0")
            code = 411 if b"transfer-encoding" in h else 413 if not n.isdigit() or int(n) > MAX_BODY else None
            if code:
                return await JSONResponse({"error": "request body refused"}, code)(scope, receive, send)
        await self.app(scope, receive, send)


class Unit:
    def __init__(self, name, cfg, robot=None):
        auth = None
        if cfg.get("password_env"):
            auth = (cfg.get("username", "valetudo"), os.environ[cfg["password_env"]])  # missing = refuse to start
        self.name, self.cfg = name, cfg
        self.robot = robot or Robot(cfg["url"], auth)
        self.fence = cfg.get("allowed_area") or []
        self.lease = p.DriveLease(idle=cfg.get("drive_idle_seconds", 3.0))
        self.lock = asyncio.Lock()
        self.fence_checked = 0.0
        self.stops = 0             # goes up on every stop; a command that started before a stop must not win
        self.end_pending = False   # ending a drive failed: keep trying


def create_app(config=None, robots=None, watchdog_seconds=0.5):
    if config is None:
        with open(os.environ.get("ROBOT_API_CONFIG", "config.json"), encoding="utf-8") as f:
            config = json.load(f)
    keys, rate, audit = p.Keys(config["keys_file"]), p.RateLimit(), p.Audit(config["audit_file"])
    if "quiet_hours" not in config:
        raise ValueError('set quiet_hours in the config ("" means none)')  # never drop it by accident
    units = {n: Unit(n, c, (robots or {}).get(n)) for n, c in config["robots"].items()}

    async def end_drive(u, why):
        who = u.lease.who
        u.lease.release()
        try:
            await u.robot.drive_enable(False)
            u.end_pending = False
            audit.write(who, u.name, "drive_end", True, why)
        except Exception as e:  # noqa: BLE001 - any failure means the robot may still be in driving mode
            if not u.end_pending:
                audit.write(who, u.name, "drive_end", False, type(e).__name__)
            u.end_pending = True

    async def watchdog(u):
        """One per robot, so a robot that doesn't answer can't hold up the others. Must never die."""
        while True:
            await asyncio.sleep(watchdog_seconds)
            try:
                if u.end_pending and u.lease.who is None:
                    async with u.lock:
                        if u.end_pending and u.lease.who is None:
                            await end_drive(u, "retry")
                elif u.lease.expired():
                    async with u.lock:
                        if u.lease.expired():
                            await end_drive(u, "idle or time limit")
                elif u.lease.who and u.lease._now() - u.fence_checked >= u.cfg.get("fence_check_seconds", 2.0):
                    # Backup only: the map lags, so a driving area still needs a physical edge and staff.
                    u.fence_checked = u.lease._now()
                    try:
                        pos = (await u.robot.map())["robot"]
                        ok = pos is not None and p.in_fence(u.fence, pos["x"], pos["y"])
                    except Exception:  # noqa: BLE001 - no position means no driving
                        ok = False
                    if not ok:
                        async with u.lock:
                            if u.lease.who:
                                await end_drive(u, "left the allowed area or position unknown")
            except Exception:  # noqa: BLE001
                log.exception("watchdog check failed for %s", u.name)

    @contextlib.asynccontextmanager
    async def life(_app):
        tasks = [asyncio.create_task(watchdog(u)) for u in units.values()]
        yield
        for t in tasks:
            t.cancel()
        for u in units.values():
            if u.lease.who:
                await end_drive(u, "server stopping")

    app = FastAPI(title="Garage Robot API", version="0.1", lifespan=life)
    app.state.units = units
    app.add_middleware(BodyLimit)

    @app.exception_handler(RequestValidationError)
    async def _invalid(_r, _e):
        return JSONResponse({"error": "the request values are not valid"}, 422)  # never echo the input

    @app.exception_handler(p.Refused)
    async def _refused(_r, e):
        return JSONResponse({"error": e.reason}, e.status)

    @app.exception_handler(httpx.HTTPError)
    async def _down(_r, e):
        refused = isinstance(e, httpx.HTTPStatusError)
        return JSONResponse({"error": "the robot refused the command" if refused else "the robot did not answer"}, 502)

    @app.exception_handler(RuntimeError)
    async def _unsupported(_r, e):
        return JSONResponse({"error": str(e)}, 501)

    def need(level, action, limit=30, window=60):
        """Checks key, robot, level and rate, and records refusals."""
        def dep(request: Request, robot: str, x_robot_key: str = Header(default="")):
            who = "unknown"
            try:
                rec = keys.check(x_robot_key, level, robot)
                who = rec["name"]
                if robot not in units:
                    raise p.Refused(404, "no such robot")
                if limit:
                    rate.hit(who, action, limit, window)
            except p.Refused as e:
                try:
                    if who == "unknown":
                        rate.hit("unknown", "audit", 20, 60)  # strangers must not fill the disk
                    audit.write(who, robot, action, False, e.reason)
                except p.Refused:
                    pass
                raise e
            return units[robot], who
        return dep

    async def motion_ok(u, driving=False):
        if not u.cfg.get("motion"):
            raise p.Refused(403, "motion is turned off for this robot")
        if not u.fence:
            raise p.Refused(403, "no allowed area is set for this robot")
        if p.in_quiet(config["quiet_hours"]):
            raise p.Refused(403, "quiet hours: the robot has its own work to do")
        st = await u.robot.status()
        if st["state"] == "error":
            raise p.Refused(409, "the robot reports an error")
        if st["state"] in BUSY:
            raise p.Refused(409, f"the robot is busy ({st['state']})")
        if st["battery"] is None or st["battery"] < u.cfg.get("min_battery", 30):
            raise p.Refused(409, "battery too low")
        if u.lease.who and not driving:
            raise p.Refused(409, "someone is driving")

    async def still_stopped(u):
        """A stop came in while a command was on its way to the robot: stop it again, now that it has arrived."""
        for halt in (lambda: u.robot.basic("stop"), lambda: u.robot.drive_enable(False)):
            with contextlib.suppress(Exception):
                await halt()
                break
        raise p.Refused(409, "stopped")

    async def act(u, who, action, detail, check, call):
        stops = u.stops
        async with u.lock:
            try:
                await motion_ok(u)
                check()
                if u.stops != stops:
                    raise p.Refused(409, "stopped")
                await call()
                if u.stops != stops:
                    await still_stopped(u)
            except Exception as e:
                audit.write(who, u.name, action, False, getattr(e, "reason", type(e).__name__))
                raise
        audit.write(who, u.name, action, True, detail)
        return {"ok": True}

    @app.get("/v1/robots")
    async def list_robots(x_robot_key: str = Header(default="")):
        rec = keys.check(x_robot_key, "read")
        rate.hit(rec["name"], "list", 60, 60)
        mine = rec.get("robots", [])
        return [{"name": n, "motion": bool(u.cfg.get("motion") and u.fence)} for n, u in units.items()
                if "*" in mine or n in mine]

    @app.get("/v1/robots/{robot}/status")
    async def status(a=Depends(need("read", "status", 60))):
        u, _ = a
        return {**await u.robot.status(), "driver_active": u.lease.who is not None}

    @app.get("/v1/robots/{robot}/map")
    async def get_map(a=Depends(need("read", "map", 20))):
        return {**await a[0].robot.map(), "allowed_area": a[0].fence}

    @app.get("/v1/robots/{robot}/map.svg")
    async def get_svg(a=Depends(need("read", "map", 20))):
        return Response(svg(await a[0].robot.map(), a[0].fence), media_type="image/svg+xml")

    @app.post("/v1/robots/{robot}/locate")
    async def locate(a=Depends(need("api", "locate", 6))):
        await a[0].robot.locate()
        audit.write(a[1], a[0].name, "locate", True)
        return {"ok": True}

    @app.post("/v1/robots/{robot}/goto")
    async def goto(b: Point, a=Depends(need("api", "goto", 10))):
        u, who = a
        return await act(u, who, "goto", f"{b.x},{b.y}", lambda: p.check_point(u.fence, b.x, b.y),
                         lambda: u.robot.goto(b.x, b.y))

    @app.post("/v1/robots/{robot}/zone")
    async def zone(b: Zone, a=Depends(need("api", "zone", 4))):
        u, who = a
        z = (b.x1, b.y1, b.x2, b.y2)
        return await act(u, who, "zone", z, lambda: p.check_zone(u.fence, *z), lambda: u.robot.zone(*z))

    @app.post("/v1/robots/{robot}/home")
    async def home(a=Depends(need("api", "home", 10))):
        u, who = a
        async with u.lock:
            if u.lease.who not in (None, who):
                raise p.Refused(409, "someone is driving")
            if u.lease.who:
                await end_drive(u, "home")
            await u.robot.basic("home")
        audit.write(who, u.name, "home", True)
        return {"ok": True}

    @app.post("/v1/robots/{robot}/stop")
    async def stop(a=Depends(need("read", "stop", limit=0))):
        """Any valid key can stop a robot, with no rate limit and without waiting for other commands."""
        u, who = a
        u.stops += 1
        driving = u.lease.who is not None or u.end_pending
        u.lease.release()
        failed = None
        try:
            await u.robot.basic("stop")
        except Exception as e:  # noqa: BLE001
            failed = e
        if driving:  # always tried, even if the plain stop was refused; retried by the watchdog
            try:
                await u.robot.drive_enable(False)
                u.end_pending = False
                failed = None
            except Exception as e:  # noqa: BLE001
                u.end_pending, failed = True, failed or e
        if failed:
            audit.write(who, u.name, "stop", False, type(failed).__name__)
            raise failed
        audit.write(who, u.name, "stop", True)
        return {"ok": True}

    @app.post("/v1/robots/{robot}/drive/arm")
    async def arm(b: Arm, a=Depends(need("staff", "drive_arm"))):
        u, who = a
        if not u.cfg.get("motion") or not u.fence:
            raise p.Refused(403, "motion is turned off for this robot")
        u.lease.arm(b.minutes)
        audit.write(who, u.name, "drive_arm", True, b.minutes)
        return {"ok": True, "minutes": b.minutes}

    @app.post("/v1/robots/{robot}/drive/disarm")
    async def disarm(a=Depends(need("staff", "drive_disarm"))):
        u, who = a
        async with u.lock:
            if u.lease.who:
                await end_drive(u, "disarmed")
            u.lease.disarm()
        audit.write(who, u.name, "drive_disarm", True)
        return {"ok": True}

    @app.post("/v1/robots/{robot}/drive/start")
    async def drive_start(a=Depends(need("drive", "drive_start", 10))):
        u, who = a
        stops = u.stops
        async with u.lock:
            await motion_ok(u, driving=True)
            if u.stops != stops:
                raise p.Refused(409, "stopped")
            u.lease.start(who)
            try:
                await u.robot.drive_enable(True)
            except Exception:
                u.lease.release()
                u.end_pending = True  # it may have switched on anyway
                raise
            if u.stops != stops:
                u.lease.release()
                u.end_pending = True
                raise p.Refused(409, "stopped")
            u.lease.last = u.lease._now()
        audit.write(who, u.name, "drive_start", True)
        return {"ok": True, "max_speed": u.cfg.get("max_drive_speed", 0.4)}

    @app.post("/v1/robots/{robot}/drive/move")
    async def drive_move(b: Move, a=Depends(need("drive", "drive_move", 15, 1))):
        u, who = a
        cap = u.cfg.get("max_drive_speed", 0.4)
        async with u.lock:
            u.lease.move(who)  # checked inside the lock: a stop that came first wins
            stops = u.stops
            await u.robot.drive(max(-cap, min(cap, b.velocity)), max(-90.0, min(90.0, b.angle)))
            if u.stops != stops:
                u.end_pending = True  # the stop may have reached the robot before this move
                raise p.Refused(409, "stopped")
        return {"ok": True}

    @app.post("/v1/robots/{robot}/drive/stop")
    async def drive_stop(a=Depends(need("drive", "drive_stop", limit=0))):
        u, who = a
        async with u.lock:
            if u.lease.who != who:
                raise p.Refused(409, "you are not the driver")
            await end_drive(u, "driver stopped")
        return {"ok": True}

    return app
