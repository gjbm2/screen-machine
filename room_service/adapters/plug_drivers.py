"""How the room talks to each kind of smart plug (adapters/plugs.py; docs/PLUGS.md). One driver per protocol, each
with the same three calls: get() (is it on?), set(on) and what its Add form asks for (FIELDS).

  virtual   no device: the plug's state is kept in the room's state dir. For building and trying modes before a plug
            is wired, and for tests.
  tuya      a Tuya Wi-Fi plug (Koogeek's "Koogeek Life" models, Smart Life, many others), on the LAN: TCP 6668 to
            its address, with its device id and local key (the key is a secret, kept under
            ~/.config/screen-machine/plugs/). Needs tinytuya in room_service's venv.
  tapo      a TP-Link Tapo (or Kasa) Wi-Fi plug, on the LAN: its address, and the house's TP-Link account (the Tapo
            app's email and password), kept once for every Tapo plug in ~/.config/screen-machine/plugs/_tapo.json.
            Needs python-kasa in room_service's venv. A plug on firmware 1.4 or later speaks KLAP only while the
            account's Third-Party Compatibility has reached it, and Tapo's own protocol (TPAP) otherwise; plugs go
            back to TPAP by themselves (5 Dec: both GigBAR plugs, an hour of failed mode switches). python-kasa
            can't speak TPAP, so such a plug is worked through the `tapo` library instead when it is installed.
  homekit   a HomeKit Wi-Fi plug (Koogeek P1/P2): paired with the room as a HomeKit controller, then local HAP. Needs
            aiohomekit in room_service's venv; the pairing is a secret too. Not built yet (docs/PLUGS.md §4).

Each driver raises PlugError when the plug can't be reached or refuses, with words for the page.
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
import logging
import os
import tempfile
from pathlib import Path
from typing import Any

import smconfig


log = logging.getLogger("room_service.plugs")


class PlugError(Exception):
    """The plug didn't answer, or refused. str() is page words."""


class TpapOnly(PlugError):
    """A Tapo plug that announces only Tapo's own protocol (TPAP), which python-kasa can't speak."""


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


# Shared secrets: one per account, not per plug. Their files start with "_", which a plug id never does.
def read_shared(name: str) -> dict:
    return read_secret(f"_{name}")


def write_shared(name: str, data: dict) -> None:
    write_secret(f"_{name}", data)


def tuya_keys() -> dict:
    """{device_id: {"local_key", "name", "product_name", "ip"}} as Smart Life last gave them (smartlife.py)."""
    return read_shared("tuya_keys")


class Driver:
    """One plug's link. raw: its entry in plugs.json; secret: its file under ~/.config/screen-machine/plugs/."""

    id = ""
    label = ""
    description = ""
    needs_module: str | None = None
    #: what the Add form asks for: {"key", "label", "hint"?, "secret"?: True (kept out of git), "optional"?: True,
    #: "account"?: True (one value for every plug of this driver, kept in the shared file _<ACCOUNT>.json)}
    FIELDS: list[dict] = []
    ACCOUNT: str | None = None
    #: it switches a real plug: only the house's own room_service gets one (make())
    REAL = False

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
        saved = cls.account_saved()
        for f in cls.FIELDS:
            if f.get("account") and saved:
                continue
            if not f.get("optional") and not str(fields.get(f["key"]) or "").strip():
                return f"{f['label']} is needed"
        return None

    @classmethod
    def account_saved(cls) -> bool:
        return bool(cls.ACCOUNT) and all(read_shared(cls.ACCOUNT).get(f["key"]) for f in cls.FIELDS if f.get("account"))

    @classmethod
    def keep_secrets(cls, pid: str, fields: dict) -> None:
        """Keep what the Add form gave that isn't for git: account fields in the shared file (when given: blank keeps
        the saved ones), the rest in the plug's own file."""
        val = {f["key"]: str(fields.get(f["key"]) or "").strip() for f in cls.FIELDS if f.get("secret")}
        acct = {f["key"]: val.pop(f["key"]) for f in cls.FIELDS if f.get("account")}
        if cls.ACCOUNT and all(acct.values()) and acct:
            write_shared(cls.ACCOUNT, acct)
        if any(val.values()):
            write_secret(pid, val)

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
    REAL = True
    id = "tuya"
    label = "Tuya Wi-Fi plug"
    description = "Koogeek Life, Smart Life and other Tuya plugs, worked on the house network (no cloud)."
    needs_module = "tinytuya"
    FIELDS = [
        {"key": "host", "label": "Its address", "hint": "192.168.1.x: Find plugs shows it"},
        {"key": "device_id", "label": "Device id", "hint": "Find plugs shows it"},
        {"key": "local_key", "label": "Local key", "secret": True, "optional": True,
         "hint": "leave blank once Get keys from Smart Life has it (docs/PLUGS.md §3.1)"},
        {"key": "version", "label": "Protocol version", "optional": True, "hint": "3.3 unless Find plugs says otherwise"},
    ]

    @classmethod
    def check(cls, fields: dict) -> str | None:
        p = super().check(fields)
        if p is None and not str(fields.get("local_key") or "").strip() \
                and str(fields.get("device_id") or "").strip() not in tuya_keys():
            return "Local key is needed: use Get keys from Smart Life, or paste it"
        return p

    def _key(self) -> str:
        # Smart Life's latest first: re-pairing a plug gives it a new key, and fetching again picks it up
        return str((tuya_keys().get(str(self.raw.get("device_id"))) or {}).get("local_key")
                   or self.secret.get("local_key") or "")

    def _dev(self):
        import tinytuya
        d = tinytuya.OutletDevice(str(self.raw.get("device_id")), str(self.raw.get("host")),
                                  self._key(), version=float(self.raw.get("version") or 3.3))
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


class TapoDriver(Driver):
    REAL = True
    id = "tapo"
    label = "Tapo Wi-Fi plug"
    description = "TP-Link Tapo (P100, P110…) and Kasa plugs, worked on the house network with the Tapo app's account."
    needs_module = "kasa"
    ACCOUNT = "tapo"
    FIELDS = [
        {"key": "host", "label": "Its address", "hint": "Find plugs shows it"},
        {"key": "device_id", "label": "Device id", "optional": True, "hint": "Find plugs fills it in"},
        {"key": "username", "label": "Tapo account email", "account": True, "secret": True,
         "hint": "the Tapo app's login; asked once, kept for every Tapo plug"},
        {"key": "password", "label": "Tapo account password", "account": True, "secret": True,
         "hint": "in the Tapo app, Me › Third-Party Services › Third-Party Compatibility must be on"},
    ]

    TPAP_TIMEOUT_S = 4              # the tapo library's connection timeout (the room's own budget is 7-8 s a call)

    def __init__(self, *a, **k) -> None:
        super().__init__(*a, **k)
        self._d = None              # python-kasa's device (KLAP), kept between calls
        self._t = None              # the tapo library's handler, while the plug speaks only TPAP

    async def _dev(self):
        from kasa import Credentials, Discover
        if self._d is None:
            acct = read_shared("tapo")
            creds = Credentials(acct.get("username") or "", acct.get("password") or "") if acct else None
            try:
                self._d = await Discover.discover_single(str(self.raw.get("host")), credentials=creds,
                                                         discovery_timeout=3, timeout=4)
            except Exception as x:
                raise (TpapOnly if self._is_tpap(x) else PlugError)(self._words(x)) from x
        return self._d

    @staticmethod
    def _is_tpap(x: Exception) -> bool:
        t = str(x)
        return "TPAP" in t or "third-party compatibility" in t.lower()

    @classmethod
    def _words(cls, x: Exception) -> str:
        t = str(x) or type(x).__name__
        if cls._is_tpap(x):
            # The setting is the account's, but each plug takes it on its own: one plug can still be cloud-only
            # (it announces TPAP) while its twin on the same account answers (3 Dec: hazer .171 TPAP, xmas .122 KLAP).
            return ("this plug hasn't taken Third-Party Compatibility yet, so only the Tapo app (via TP-Link's "
                    "cloud) can switch it, not the room. In the Tapo app turn Me › Third-Party Services › "
                    "Third-Party Compatibility off and on again, or unplug the plug for 10 s")
        if any(w in t.lower() for w in ("auth", "credential", "login", "password", "challenge")):
            return ("the plug refused the Tapo account: check the email and password, and that Third-Party "
                    "Compatibility is on in the Tapo app (Me › Third-Party Services)")
        if "timed out" in t.lower() or "unable to" in t.lower():
            return "the plug didn't answer (is it on, and at that address?)"
        return f"the plug didn't answer ({t[:160]})"

    async def _drop(self) -> None:
        d, self._d = self._d, None
        if d is not None:
            try:
                await d.disconnect()
            except Exception:
                pass

    async def _run(self, fn):
        """``fn`` on python-kasa's device. A session kept from an earlier call can have gone stale (the plug
        restarted, or moved to TPAP: 5 Dec): then connect afresh and try once more, so the first command after a
        quiet hour doesn't fail. TpapOnly when the plug announces only TPAP."""
        kept = self._d is not None
        d = await self._dev()
        try:
            return await fn(d)
        except Exception as x:
            await self._drop()      # connect afresh next time (a new address, a reboot, a dropped session)
            if not kept:
                raise PlugError(self._words(x)) from x
        d = await self._dev()
        try:
            return await fn(d)
        except Exception as x:
            await self._drop()
            raise PlugError(self._words(x)) from x

    async def _tpap(self):
        """The plug through the `tapo` library, which speaks TPAP (and KLAP); None when it isn't installed."""
        if self._t is None:
            if importlib.util.find_spec("tapo") is None:
                return None
            from tapo import ApiClient
            acct = read_shared("tapo")
            try:
                self._t = await ApiClient(acct.get("username") or "", acct.get("password") or "",
                                          self.TPAP_TIMEOUT_S).p100(str(self.raw.get("host")))
            except Exception as x:
                raise PlugError("this plug speaks only Tapo's own protocol now (Third-Party Compatibility hasn't "
                                f"reached it), and it didn't take the Tapo account that way ({str(x)[:120]})") from x
            log.warning("plug %s (%s) speaks only TPAP now (Third-Party Compatibility hasn't reached it): worked "
                        "through the tapo library", self.pid, self.raw.get("host"))
        return self._t

    async def _do(self, kasa_fn, tapo_fn):
        """``kasa_fn(device)``, or ``tapo_fn(handler)`` for a plug that announces only TPAP. Once on the tapo
        library it stays there until a call fails; then, in the same call, the plug is asked again what it speaks
        (it may have restarted, or gone back to KLAP)."""
        for first in (True, False):
            kept = self._t is not None
            if not kept:
                try:
                    return await self._run(kasa_fn)
                except TpapOnly:
                    if await self._tpap() is None:
                        raise
            try:
                return await tapo_fn(self._t)
            except Exception as x:
                self._t = None
                if not (kept and first):
                    raise PlugError(f"the plug didn't answer ({str(x)[:160] or type(x).__name__})") from x

    async def get(self) -> bool:
        async def kasa(d):
            await d.update()
            return bool(d.is_on)

        async def tapo(t):
            return bool((await t.get_device_info()).device_on)
        return await self._do(kasa, tapo)

    async def set(self, on: bool) -> None:
        await self._do(lambda d: d.turn_on() if on else d.turn_off(), lambda t: t.on() if on else t.off())

    async def about(self) -> dict:
        """Its name in the Tapo app, model and state (Find plugs shows them)."""
        async def kasa(d):
            await d.update()
            return {"name": d.alias, "model": d.model, "on": bool(d.is_on)}

        async def tapo(t):
            i = await t.get_device_info()
            return {"name": getattr(i, "nickname", None), "model": getattr(i, "model", None), "on": bool(i.device_on)}
        try:
            return await self._do(kasa, tapo)
        finally:
            await self._drop()
            self._t = None


class HomeKitDriver(Driver):
    REAL = True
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


DRIVERS: dict[str, type[Driver]] = {d.id: d for d in (VirtualDriver, TuyaDriver, TapoDriver, HomeKitDriver)}


def in_the_house(state_dir: Path | None) -> bool:
    """Is this the room_service that runs the house? Its state dir is the machine's own, and room.lock lets only one
    process hold that. A test, a probe or a trial copy keeps its state elsewhere."""
    return state_dir is not None and Path(state_dir).resolve() == Path(smconfig.state("room")).resolve()


def make(pid: str, raw: dict, state_dir: Path | None = None) -> Driver:
    """The plug's driver; the virtual one in any process but the house's own room_service, whatever the files say (23 Dec:
    a test that went through the modes switched the owner's monitor off and on during a live interview)."""
    cls = DRIVERS.get(str(raw.get("driver") or ""))
    if cls is None:
        raise ValueError(f"plug {pid!r}: no driver {raw.get('driver')!r} (one of {', '.join(DRIVERS)})")
    if cls.REAL and not in_the_house(state_dir):
        log.info("plug %s: virtual here (%s is only for the house's own room_service)", pid, cls.id)
        return VirtualDriver(pid, raw, {}, state_dir or tempfile.mkdtemp(prefix="sm-plugs-"))
    return cls(pid, raw, read_secret(pid), state_dir)


def catalog() -> list[dict]:
    """The drivers for the Add form: what each is, whether this machine can drive it, and what it asks for."""
    return [{"id": d.id, "label": d.label, "description": d.description, "unavailable": d.available(),
             "fields": d.FIELDS, "account_saved": d.account_saved()} for d in DRIVERS.values()]
