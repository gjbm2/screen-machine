"""Routes for the smart plugs (adapters/plugs.py; docs/PLUGS.md): find, add and remove them in Light setup › Smart
plugs. A plug exists once it's added: its entry in the deployment's room/plugs.json, its secret (if its driver has one)
in ~/.config/screen-machine/plugs/<id>.json, a card in its room in rooms.json. Switching one is an ordinary target
(PUT the room's targets {"plug.<id>": "on"}), so the room's belief follows it. Open, like the rest of the AV stack
(owner, 14 Oct). Registered from api.py.

  GET    /api/v1/plugs           every plug (its room, driver, address, last problem, what the room believes), the
                                 drivers (what each asks for, whether this machine can drive it) and the rooms
  POST   /api/v1/plugs           {"label", "room", "driver", "fields": {...}} add one. 409 with the capability off
  DELETE /api/v1/plugs/{id}      remove it (entry, secret, card). 409 while a mode still sets it
  POST   /api/v1/plugs/scan      look for plugs on the house network (tools/plugs/scan.py on Windows Python, ~15 s):
                                 {"homekit": [...], "tuya": [...], "tapo": [...], "problems": [...]}, each found one
                                 marked with the plug already added for it, and named from its app where the room can
                                 (a Tapo plug once the account is saved; a Tuya plug once Smart Life gave its key)
  POST   /api/v1/plugs/account/{driver}   {"fields": {...}}: keep a driver's account (the Tapo login) before any
                                 plug is added, so Find plugs can name them. 200 {"saved": true}
  POST   /api/v1/plugs/smartlife          {"user_code"}: start Get keys from Smart Life (smartlife.py): {"qr", "token"}
  POST   /api/v1/plugs/smartlife/{token}  {"user_code"}: has the app approved it? {"done": false} or {"done": true,
                                 "devices": [...]}: every Tuya device's local key kept, the plugs re-made with them
"""

from __future__ import annotations

import asyncio
import json
import logging
import subprocess
from pathlib import Path
from typing import TYPE_CHECKING

from aiohttp import web

import smconfig

from .adapters import plug_drivers, plugs as plugs_mod, smartlife

if TYPE_CHECKING:
    from .service import RoomService

log = logging.getLogger("room_service.plugs_api")
SCAN = Path(__file__).resolve().parents[1] / "tools" / "plugs" / "scan.py"


def _err(status: int, code: str, detail: str = "") -> web.Response:
    return web.json_response({"error": code, "detail": detail}, status=status)


async def run_scan(seconds: float = 6.0) -> dict:
    """tools/plugs/scan.py as Windows Python (WSL's NAT never sees the LAN's mDNS or broadcasts)."""
    try:
        win = subprocess.run(["wslpath", "-w", str(SCAN)], capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError) as e:
        return {"homekit": [], "tuya": [], "problems": [f"not on WSL ({e}): run tools/plugs/scan.py by hand"]}
    proc = await asyncio.create_subprocess_exec(
        "powershell.exe", "-NoProfile", "-NonInteractive", "-Command", f"py -3.12 '{win}' --seconds {seconds:g}",
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    try:
        out, err = await asyncio.wait_for(proc.communicate(), timeout=seconds + 30)
    except asyncio.TimeoutError:
        proc.kill()
        return {"homekit": [], "tuya": [], "tapo": [], "problems": ["the scan didn't finish"]}
    text = out.decode("utf-8", "replace").strip().splitlines()
    try:
        return json.loads(text[-1]) if text else {"homekit": [], "tuya": [], "problems": [err.decode()[-300:]]}
    except ValueError:
        return {"homekit": [], "tuya": [], "problems": [(text[-1] if text else "")[-300:]]}


def register(app: web.Application, svc: "RoomService") -> None:
    def zones() -> list:
        zs = getattr(svc, "zones", None)
        return zs.all() if zs is not None else []

    def adapter():
        return next((a for a in (getattr(svc, "adapters", None) or ()) if getattr(a, "subsystem", None) == "plug"), None)

    def rooms_path() -> Path | None:
        return getattr(getattr(svc, "room_config", None), "rooms_path", None)

    def rooms() -> dict:
        p = rooms_path()
        try:
            return json.loads(p.read_text()) if p else {}
        except (OSError, ValueError):
            return {}

    def edit_rooms(fn) -> None:
        p = rooms_path()
        if not p:
            return
        raw = json.loads(p.read_text())
        fn(raw)
        tmp = p.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(raw, indent=2, ensure_ascii=False) + "\n")
        tmp.replace(p)

    def room_of(target: str) -> str | None:
        for rid, room in rooms().items():
            for e in (room.get("effects") or []) if isinstance(room, dict) else []:
                if (e.get("power") if isinstance(e, dict) else e) == target:
                    return rid
        return None

    def believed(target: str):
        try:
            co = svc.zones.for_target(target).coordinator
        except Exception:
            return None
        return ((co.s.get("believed") or {}).get(target) or {}).get("value")

    def rebuild() -> None:
        """plugs.json changed: the plug subsystem is rebuilt from it and swapped in."""
        state_dir = getattr(getattr(svc, "cfg", None), "state_dir", None)
        new = plugs_mod.from_config(state_dir=Path(state_dir) if state_dir else None)
        svc.swap_adapters([new] if new is not None else [], {"plug"}, cause="plugs changed in Light setup")

    async def body(request: web.Request) -> dict:
        try:
            b = await request.json()
        except Exception:
            b = None
        return b if isinstance(b, dict) else {}

    async def list_plugs(request: web.Request) -> web.Response:
        a = adapter()
        try:
            entries = plugs_mod.read_file()["plugs"]
        except ValueError as x:
            return _err(500, "bad_file", str(x))
        rows = []
        for pid, e in entries.items():
            v = a.view(pid) if isinstance(a, plugs_mod.PlugAdapter) and pid in a.entries else {
                "id": pid, "label": e.get("label") or pid, "driver": e.get("driver"), "host": e.get("host"),
                "target": f"plug.{pid}", "error": None, "unavailable": "the plugs capability is off"}
            rows.append({**v, "room": room_of(f"plug.{pid}"), "value": believed(f"plug.{pid}"),
                         "device_id": e.get("device_id")})
        rooms_list = [{"id": k, "name": str(v.get("name") or k)} for k, v in rooms().items()
                      if not k.startswith("_") and isinstance(v, dict)]
        return web.json_response({"enabled": smconfig.enabled("plugs"), "plugs": rows,
                                  "drivers": plug_drivers.catalog(), "rooms": rooms_list})

    async def add(request: web.Request) -> web.Response:
        if not smconfig.enabled("plugs"):
            return _err(409, "plugs_off", "this deployment has no smart plugs (its plugs capability is off)")
        b = await body(request)
        label, room, driver = str(b.get("label") or "").strip(), str(b.get("room") or ""), str(b.get("driver") or "")
        fields = b.get("fields") if isinstance(b.get("fields"), dict) else {}
        cls = plug_drivers.DRIVERS.get(driver)
        if cls is None:
            return _err(400, "bad_driver", f"no plug driver {driver!r}")
        if not label:
            return _err(400, "no_label", "give it a name")
        r_all = rooms()
        if room not in r_all or room.startswith("_"):
            return _err(400, "bad_room", f"no room {room!r}")
        problem = cls.check(fields)
        if problem:
            return _err(400, "bad_fields", problem)
        raw = plugs_mod.read_file()
        pid = plugs_mod.new_id(label, set(raw["plugs"]))
        entry = {"label": label, "driver": driver,
                 **{f["key"]: str(fields.get(f["key"])).strip() for f in cls.FIELDS
                    if not f.get("secret") and str(fields.get(f["key"]) or "").strip()}}
        cls.keep_secrets(pid, fields)
        raw["plugs"][pid] = entry
        plugs_mod.write_file(raw)
        edit_rooms(lambda rr: rr[room].setdefault("effects", []).append({"power": f"plug.{pid}", "settings": []}))
        rebuild()
        return web.json_response({"id": pid, "target": f"plug.{pid}"}, status=201)

    async def remove(request: web.Request) -> web.Response:
        pid = request.match_info["id"]
        raw = plugs_mod.read_file()
        if pid not in raw["plugs"]:
            return _err(404, "unknown_plug", f"no plug {pid!r}")
        t = f"plug.{pid}"
        using = sorted({m.label or name for z in zones() for name, m in z.coordinator.cfg.modes.items()
                        if t in m.state})
        if using:
            return _err(409, "in_modes", f"{', '.join(using)} still set it: take it out of those modes first")

        def drop(rr: dict) -> None:
            for room in rr.values():
                if isinstance(room, dict) and isinstance(room.get("effects"), list):
                    room["effects"] = [e for e in room["effects"]
                                       if (e.get("power") if isinstance(e, dict) else e) != t]
        edit_rooms(drop)
        del raw["plugs"][pid]
        plugs_mod.write_file(raw)
        plug_drivers.drop_secret(pid)
        rebuild()
        return web.json_response({"removed": pid})

    async def scan(request: web.Request) -> web.Response:
        found = await run_scan(8.0)
        found.setdefault("tapo", [])
        entries = plugs_mod.read_file()["plugs"]
        have = {str(e.get("device_id") or ""): pid for pid, e in entries.items()}
        hosts = {(str(e.get("driver")), str(e.get("host") or "")): pid for pid, e in entries.items()}
        for k in ("homekit", "tuya", "tapo"):
            for f in found.get(k) or []:
                f["added_as"] = (have.get(str(f.get("device_id") or "")) if f.get("device_id") else None) \
                    or hosts.get((k, str(f.get("host") or "")))
        keys = plug_drivers.tuya_keys()
        for f in found["tuya"]:
            k = keys.get(str(f.get("device_id") or "")) or {}
            f["name"], f["key_known"] = k.get("name"), bool(k.get("local_key"))
        if plug_drivers.TapoDriver.account_saved() and plug_drivers.TapoDriver.available() is None:
            async def name(f: dict) -> None:
                try:
                    a = await asyncio.wait_for(
                        plug_drivers.TapoDriver("_scan", {"host": f["host"]}, {}).about(), timeout=8)
                    f.update(name=a["name"], on=a["on"])
                except (plug_drivers.PlugError, asyncio.TimeoutError, KeyError) as x:
                    f["note"] = str(x) or "it didn't answer in time"
            await asyncio.gather(*(name(f) for f in found["tapo"]))
        return web.json_response(found)

    async def account(request: web.Request) -> web.Response:
        cls = plug_drivers.DRIVERS.get(request.match_info["driver"])
        if cls is None or not cls.ACCOUNT:
            return _err(404, "no_account", "that kind of plug has no account")
        fields = (await body(request)).get("fields")
        fields = fields if isinstance(fields, dict) else {}
        acct = {f["key"]: str(fields.get(f["key"]) or "").strip() for f in cls.FIELDS if f.get("account")}
        missing = [f["label"] for f in cls.FIELDS if f.get("account") and not acct[f["key"]]]
        if missing:
            return _err(400, "bad_fields", f"{missing[0]} is needed")
        plug_drivers.write_shared(cls.ACCOUNT, acct)
        if any(e.get("driver") == cls.id for e in plugs_mod.read_file()["plugs"].values()):
            rebuild()              # its plugs connect afresh with the new login
        return web.json_response({"saved": True})

    async def smartlife_start(request: web.Request) -> web.Response:
        code = str((await body(request)).get("user_code") or "").strip()
        if not code:
            return _err(400, "no_user_code", "the Smart Life app's User Code is needed")
        try:
            return web.json_response(await asyncio.to_thread(smartlife.start, code))
        except smartlife.SmartLifeError as x:
            return _err(400, "smartlife", str(x))

    async def smartlife_poll(request: web.Request) -> web.Response:
        code = str((await body(request)).get("user_code") or "").strip()
        try:
            r = await asyncio.to_thread(smartlife.poll, request.match_info["token"], code)
        except smartlife.SmartLifeError as x:
            return _err(400, "smartlife", str(x))
        if r.get("done"):
            rebuild()              # the Tuya plugs pick up their keys
        return web.json_response(r)

    a = app.router
    a.add_get("/api/v1/plugs", list_plugs)
    a.add_post("/api/v1/plugs", add)
    a.add_post("/api/v1/plugs/scan", scan)
    a.add_post("/api/v1/plugs/account/{driver}", account)
    a.add_post("/api/v1/plugs/smartlife", smartlife_start)
    a.add_post("/api/v1/plugs/smartlife/{token}", smartlife_poll)
    a.add_delete("/api/v1/plugs/{id}", remove)
