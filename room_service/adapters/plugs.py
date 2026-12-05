"""plug.<id>: smart plugs (docs/PLUGS.md). Each plug is a member, "on" or "off", so a mode switches it like any other
target ("plug.xmas-tree": "on", or "plug": "off" for every plug). The deployment's room/plugs.json lists them (added
and removed in Light setup, plugs_api.py); each names its driver (plug_drivers.py), and a driver's secret (a Tuya local
key, a HomeKit pairing) is kept under ~/.config/screen-machine/plugs/, never in git.

Reads are the plug's own answer. One plug not answering leaves that member unknown (its belief goes stale on the page)
and the others read on; the read raises only when none answers. With the deployment's plugs capability off, or no
plugs.json, the subsystem is a placeholder from the file (modes that name a plug still load).
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from pathlib import Path
from typing import Any

import smconfig

from ..roomstate.contract import Adapter, Outcome, Placeholder, Reading
from ..roomstate.schema import enum_schema
from . import plug_drivers
from .plug_drivers import PlugError

log = logging.getLogger("room_service.plugs")

VALUES = ("on", "off")
LABELS = {"on": "On", "off": "Off"}
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,31}$")


def plugs_file() -> Path:
    return smconfig.path("room", "plugs.json")


def read_file(path: Path | None = None) -> dict:
    """plugs.json as {"plugs": {id: entry}} (comments kept); {"plugs": {}} when it's missing."""
    p = path or plugs_file()
    try:
        raw = json.loads(p.read_text())
    except FileNotFoundError:
        return {"plugs": {}}
    if not isinstance(raw, dict) or not isinstance(raw.get("plugs", {}), dict):
        raise ValueError(f"{p.name}: 'plugs' must be an object")
    raw.setdefault("plugs", {})
    return raw


def write_file(raw: dict, path: Path | None = None) -> None:
    p = path or plugs_file()
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(raw, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(p)


def new_id(label: str, taken: set[str]) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-")[:28] or "plug"
    pid, n = base, 2
    while pid in taken:
        pid, n = f"{base}-{n}", n + 1
    return pid


class PlugAdapter(Adapter):
    subsystem = "plug"
    subsystem_label = "Plugs"
    kind = "level"
    category = "device"
    poll_s = 10.0
    read_timeout_s = 8.0
    change_time_s = 3.0

    def __init__(self, plugs: dict[str, dict], state_dir: Path | None = None) -> None:
        self.entries = {pid: dict(e) for pid, e in plugs.items()}
        self.members = list(self.entries)
        self.state_dir = Path(state_dir) if state_dir else None
        self.drivers: dict[str, plug_drivers.Driver] = {}
        self.errors: dict[str, str] = {}          # a plug's last problem, page words ("" once it answers)
        self._locks: dict[str, asyncio.Lock] = {}
        for pid, e in self.entries.items():
            try:
                self.drivers[pid] = plug_drivers.make(pid, e, self.state_dir)
            except ValueError as x:
                self.errors[pid] = str(x)
                log.error("%s", x)

    def label(self, member: str) -> str:
        return str((self.entries.get(member) or {}).get("label") or member)

    def value_schema(self, member: str) -> dict:
        return enum_schema(list(VALUES), self.label(member), LABELS, default="off")

    def normalize(self, member: str, value: Any) -> Any:
        if value is True or value is False:
            return "on" if value else "off"
        if value not in VALUES:
            raise ValueError(f"a plug is 'on' or 'off', got {value!r}")
        return value

    def _note(self, pid: str, err: str) -> None:
        """A plug's problem, kept for the page and logged when it changes (5 Dec: two plugs stopped answering the
        room for an hour, and nothing said when it began or ended)."""
        was = self.errors.get(pid) or ""
        self.errors[pid] = err
        if err != was:
            if err:
                log.warning("plug %s (%s): %s", pid, self.label(pid), err)
            else:
                log.info("plug %s (%s): answering again", pid, self.label(pid))

    def _lock(self, pid: str) -> asyncio.Lock:
        return self._locks.setdefault(pid, asyncio.Lock())

    async def _get(self, pid: str) -> str | None:
        d = self.drivers.get(pid)
        if d is None:
            return None
        why = d.available()
        if why:
            self._note(pid, why)
            return None
        try:
            async with self._lock(pid):
                on = await asyncio.wait_for(d.get(), timeout=self.read_timeout_s - 1)
        except (PlugError, OSError, asyncio.TimeoutError, ValueError) as x:
            self._note(pid, str(x) or "it didn't answer in time")
            return None
        self._note(pid, "")
        return "on" if on else "off"

    async def read(self, members: list[str]) -> dict[str, Reading]:
        got = await asyncio.gather(*(self._get(m) for m in members))
        if members and all(v is None for v in got):
            raise PlugError("; ".join(f"{self.label(m)}: {self.errors.get(m) or 'no reply'}" for m in members))
        return {m: Reading(v) for m, v in zip(members, got)}

    async def _set(self, pid: str, value: str) -> Outcome:
        d = self.drivers.get(pid)
        if d is None:
            return Outcome("failed", self.errors.get(pid) or f"no plug {pid!r}", retry=False)
        why = d.available()
        if why:
            return Outcome("failed", why, retry=False)
        try:
            async with self._lock(pid):
                await asyncio.wait_for(d.set(value == "on"), timeout=self.read_timeout_s)
        except (PlugError, OSError, asyncio.TimeoutError, ValueError) as x:
            self._note(pid, str(x) or "it didn't answer in time")
            return Outcome("failed", f"{self.label(pid)}: {self.errors[pid]}")
        now = await self._get(pid)
        if now is None:
            return Outcome("unconfirmed", f"{self.label(pid)}: sent, but it didn't answer the read-back")
        if now != value:
            return Outcome("unconfirmed", f"{self.label(pid)} still reads {now}")
        return Outcome("ok")

    async def apply(self, desired: dict[str, Any], opts: dict | None = None) -> Outcome:
        names = list(desired)
        outs = await asyncio.gather(*(self._set(m, desired[m]) for m in names))
        members = dict(zip(names, outs))
        order = {"ok": 0, "unconfirmed": 1, "failed": 2}
        worst = max(outs, key=lambda o: order[o.status]) if outs else Outcome("ok")
        return Outcome(worst.status, "; ".join(o.detail for o in outs if o.detail), members,
                       retry=all(o.retry for o in outs))

    def view(self, pid: str) -> dict:
        """A plug's row for Light setup (no secret in it)."""
        e = self.entries.get(pid) or {}
        d = self.drivers.get(pid)
        return {"id": pid, "label": self.label(pid), "driver": e.get("driver"), "host": e.get("host"),
                "target": f"plug.{pid}", "error": self.errors.get(pid) or None,
                "unavailable": d.available() if d else self.errors.get(pid)}


def placeholder(plugs: dict[str, dict]) -> Placeholder:
    p = Placeholder("plug", list(plugs), list(VALUES))
    p.subsystem_label = "Plugs"
    return p


def from_config(path: Path | None = None, state_dir: Path | None = None) -> Adapter | None:
    """The plugs in the deployment's room/plugs.json; a placeholder with the capability off; None with no plugs.json
    (the site has no plugs: nothing to name)."""
    p = path or plugs_file()
    if not p.exists():
        return None
    try:
        plugs = read_file(p)["plugs"]
    except ValueError as x:
        log.error("plugs not loaded (%s): no plugs", x)
        return None
    bad = [k for k in plugs if not ID_RE.match(k)]
    if bad:
        log.error("plugs.json: bad id(s) %s (a-z, 0-9 and -): left out", bad)
        plugs = {k: v for k, v in plugs.items() if k not in bad}
    if not smconfig.enabled("plugs"):
        log.info("the deployment's plugs capability is off: plugs are a placeholder")
        return placeholder(plugs)
    return PlugAdapter(plugs, state_dir)
