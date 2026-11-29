"""How the room talks to each kind of smart plug (adapters/plugs.py; docs/PLUGS.md). One driver per protocol, each
with the same three calls: get() (is it on?), set(on) and what its Add form asks for (FIELDS).

  virtual   no device: the plug's state is kept in the room's state dir. For building and trying modes before a plug
            is wired, and for tests.
  tuya      a Tuya Wi-Fi plug (Koogeek's "Koogeek Life" models, Smart Life, many others), on the LAN: TCP 6668 to
            its address, with its device id and local key (the key is a secret, kept under
            ~/.config/screen-machine/plugs/). Needs tinytuya in room_service's venv.
  homekit   a HomeKit Wi-Fi plug (Koogeek P1/P2): paired with the room as a HomeKit controller, then local HAP. Needs
            aiohomekit in room_service's venv; the pairing is a secret too. Not built yet (docs/PLUGS.md §4).

Each driver raises PlugError when the plug can't be reached or refuses, with words for the page.
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
import os
from pathlib import Path
from typing import Any

import smconfig


class PlugError(Exception):
    """The plug didn't answer, or refused. str() is page words."""


def secret_path(pid: str) -> Path:
    return smconfig.secret("plugs", f"{pid}.json")


def read_secret(pid: str) -> dict:
    try:
        raw = json.loads(secret_path(pid).read_text())
    except (OSError, ValueError):
        return {}
    return raw if isinstance(raw, dict) else {}


def write_secret(pid: str, data: dict) -> None:
    p = secret_path(pid)
    p.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(p.with_suffix(".tmp"), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(data, f)
    os.replace(p.with_suffix(".tmp"), p)


def drop_secret(pid: str) -> None:
    secret_path(pid).unlink(missing_ok=True)


class Driver:
    """One plug's link. raw: its entry in plugs.json; secret: its file under ~/.config/screen-machine/plugs/."""

    id = ""
    label = ""
    description = ""
    needs_module: str | None = None
    #: what the Add form asks for: {"key", "label", "hint"?, "secret"?: True (kept out of git), "optional"?: True}
    FIELDS: list[dict] = []

    def __init__(self, pid: str, raw: dict, secret: dict, state_dir: Path | None = None) -> None:
        self.pid, self.raw, self.secret, self.state_dir = pid, raw, secret, state_dir

    @classmethod
    def available(cls) -> str | None:
        """None when this machine can drive it; else why not, in page words."""
        if cls.needs_module and importlib.util.find_spec(cls.needs_module) is None:
            return f"needs {cls.needs_module} installed in room_service's venv (docs/PLUGS.md)"
        return None

    @classmethod
    def check(cls, fields: dict) -> str | None:
        """Problem words for an Add form's fields, or None."""
        for f in cls.FIELDS:
            if not f.get("optional") and not str(fields.get(f["key"]) or "").strip():
                return f"{f['label']} is needed"
        return None

    async def get(self) -> bool:
        raise NotImplementedError

    async def set(self, on: bool) -> None:
        raise NotImplementedError


class VirtualDriver(Driver):
    id = "virtual"
    label = "Virtual (no device yet)"
    description = "Kept by the room only: build and try modes before the plug is wired, then swap it for the real one."

    def _file(self) -> Path:
        return Path(self.state_dir or smconfig.state("room")) / "plugs_virtual.json"

    def _all(self) -> dict:
        try:
            raw = json.loads(self._file().read_text())
        except (OSError, ValueError):
            return {}
        return raw if isinstance(raw, dict) else {}

    async def get(self) -> bool:
        return bool(self._all().get(self.pid, False))

    async def set(self, on: bool) -> None:
        allv = {**self._all(), self.pid: bool(on)}
        p = self._file()
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(f".{p.name}.tmp")
        tmp.write_text(json.dumps(allv))
        tmp.replace(p)


class TuyaDriver(Driver):
    id = "tuya"
    label = "Tuya Wi-Fi plug"
    description = "Koogeek Life, Smart Life and other Tuya plugs, worked on the house network (no cloud)."
    needs_module = "tinytuya"
    FIELDS = [
        {"key": "host", "label": "Its address", "hint": "192.168.1.x: Find plugs shows it"},
        {"key": "device_id", "label": "Device id", "hint": "Find plugs shows it"},
        {"key": "local_key", "label": "Local key", "secret": True, "hint": "from tinytuya wizard (docs/PLUGS.md §3)"},
        {"key": "version", "label": "Protocol version", "optional": True, "hint": "3.3 unless Find plugs says otherwise"},
    ]

    def _dev(self):
        import tinytuya
        d = tinytuya.OutletDevice(str(self.raw.get("device_id")), str(self.raw.get("host")),
                                  str(self.secret.get("local_key") or ""), version=float(self.raw.get("version") or 3.3))
        d.set_socketTimeout(3)
        d.set_socketRetryLimit(1)
        return d

    def _switch(self) -> str:
        return str(self.raw.get("switch") or 1)

    async def get(self) -> bool:
        def run() -> Any:
            return self._dev().status()
        r = await asyncio.to_thread(run)
        if not isinstance(r, dict) or "Error" in r or "dps" not in r:
            raise PlugError(f"the plug didn't answer ({(r or {}).get('Error', 'no reply') if isinstance(r, dict) else r})")
        v = r["dps"].get(self._switch())
        if not isinstance(v, bool):
            raise PlugError(f"the plug has no switch {self._switch()} (it reports {sorted(r['dps'])})")
        return v

    async def set(self, on: bool) -> None:
        def run() -> Any:
            d = self._dev()
            return d.turn_on(switch=int(self._switch())) if on else d.turn_off(switch=int(self._switch()))
        r = await asyncio.to_thread(run)
        if isinstance(r, dict) and "Error" in r:
            raise PlugError(f"the plug refused: {r['Error']}")


class HomeKitDriver(Driver):
    id = "homekit"
    label = "HomeKit Wi-Fi plug"
    description = "Koogeek P1/P2 and other HomeKit plugs, paired with the room (no iPhone needed after pairing)."
    needs_module = "aiohomekit"
    FIELDS = [
        {"key": "host", "label": "Its address", "hint": "Find plugs shows it"},
        {"key": "port", "label": "Its port", "hint": "Find plugs shows it"},
        {"key": "device_id", "label": "HomeKit id", "hint": "Find plugs shows it (like 1A:2B:3C:4D:5E:6F)"},
        {"key": "setup_code", "label": "Setup code", "secret": True, "hint": "the 8 digits on the plug or its box"},
    ]

    @classmethod
    def available(cls) -> str | None:
        return super().available() or "pairing is built when the first HomeKit plug is in hand (docs/PLUGS.md §4)"

    async def get(self) -> bool:
        raise PlugError("HomeKit plugs aren't built yet (docs/PLUGS.md §4)")

    async def set(self, on: bool) -> None:
        raise PlugError("HomeKit plugs aren't built yet (docs/PLUGS.md §4)")


DRIVERS: dict[str, type[Driver]] = {d.id: d for d in (VirtualDriver, TuyaDriver, HomeKitDriver)}


def make(pid: str, raw: dict, state_dir: Path | None = None) -> Driver:
    cls = DRIVERS.get(str(raw.get("driver") or ""))
    if cls is None:
        raise ValueError(f"plug {pid!r}: no driver {raw.get('driver')!r} (one of {', '.join(DRIVERS)})")
    return cls(pid, raw, read_secret(pid), state_dir)


def catalog() -> list[dict]:
    """The drivers for the Add form: what each is, whether this machine can drive it, and what it asks for."""
    return [{"id": d.id, "label": d.label, "description": d.description, "unavailable": d.available(),
             "fields": d.FIELDS} for d in DRIVERS.values()]
