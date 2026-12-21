"""ambience: a room's ambient sound, played on one of the app's sound outputs (docs/SOUND.md; smsound.outputs), like
karaoke and the Music player (owner, 21 Dec: the fire's sound "should use the existing general purpose mechanism").

Members:
  fire    "off" | {"output": "<output id>", "volume"?: 0..100}: the log fire's sound (smsound/fire.py), mixed live to the
          fire on the screen (FireWatch below). The output is one of smsound.outputs' ids, of the kinds the fire can
          play to (routes/sound/api.py CONSUMERS["fire"]):
            screen:<id>   that screen's display page plays it (a "sound.ambience" message on its control socket; a page
                          that connects later is told in its welcome). It follows that screen's fire.
            sonos:<zone>  the zone plays room_service's /audio/ambience/log-fire.wav, through the Sonos adapter, as a
                          mode's Sonos rows would: music already playing is left alone (only_if_idle), the fire fades in
                          over 3 s at ``volume`` (the zone's volume; unset: the zone's own), and "off" puts back the
                          volume and what was there before (put_back), unless something else is playing by then. It
                          follows the fire on that room's screens.
            none          as "off".
          A mode sets it as any row ({"set": {"output": "sonos:drawing-room", "volume": 22}, "restore": true}); the
          Room page's mode editor offers the outputs by name.

The value is held here (persisted in state_dir/ambience.json, contract rule 10), so read() is what was last applied.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from pathlib import Path
from typing import Any, Callable, Optional

import smconfig
from smsound import outputs as O

from ..roomstate.contract import Adapter, Outcome, Reading
from ..roomstate.schema import range_schema

log = logging.getLogger("room_service.ambience")

KINDS = ("screen", "sonos", "none")              # what the fire can play to (routes/sound/api.py CONSUMERS["fire"])
FIRE_PATH = "/audio/ambience/log-fire.wav"
FIRE_TITLE = "Log fire"
FADE_S = 3.0
STATE_FILE = "ambience.json"
MSG = "sound.ambience"


def fire_path(output: str) -> str:
    """The fire's WAV for an output, with the fire it follows: a screen's own, or the fires in a Sonos zone's room."""
    k = O.parse(output)
    if k and k[0] == "screen":
        return f"{FIRE_PATH}?screen={k[1]}"
    room = O.room_of(output)
    return f"{FIRE_PATH}?room={room}" if room else FIRE_PATH


def _is_fire(pb: Any) -> bool:
    return isinstance(pb, dict) and FIRE_PATH in str(pb.get("uri") or "")


class AmbienceAdapter(Adapter):
    subsystem = "ambience"
    subsystem_label = "Ambient sound"
    kind = "level"
    members = ["fire"]
    poll_s = 5.0
    change_time_s = 20.0
    category = "device"

    def __init__(self, state_dir: str | Path, broadcast: Callable[[str, str, dict], int],
                 sonos: Optional[Adapter] = None, lan_url: Optional[Callable[[str], str]] = None) -> None:
        self.path = Path(state_dir) / STATE_FILE
        self.broadcast = broadcast
        self.sonos = sonos if sonos is not None and not getattr(sonos, "placeholder", False) else None
        self.lan_url = lan_url or _lan_url
        self.value: dict[str, Any] = {"fire": "off"}
        self.kept: dict[str, Any] = {}           # sonos zone -> {"playback", "volume"} from before the fire, or None
        self._lock = asyncio.Lock()

    # -- persistence
    def restore(self) -> None:
        try:
            raw = json.loads(self.path.read_text())
        except (OSError, ValueError):
            return
        v = raw.get("value", {}).get("fire") if isinstance(raw, dict) else None
        try:
            self.value["fire"] = self.normalize("fire", v) if v is not None else "off"
        except ValueError:
            pass
        self.kept = raw.get("kept") if isinstance(raw.get("kept"), dict) else {}

    def _save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps({"value": self.value, "kept": self.kept, "at": time.time()}))
            tmp.replace(self.path)
        except OSError as e:
            log.warning("ambience: state not kept (%s)", e)

    # -- what a page is told
    def page_state(self, screen: str) -> dict:
        """The welcome's ``ambience`` for a page of ``screen``: what it should play now."""
        v = self.value.get("fire")
        if isinstance(v, dict) and O.screen_id(v.get("output")) == screen:
            return {"sound": "fire", "play": True, "path": fire_path(v["output"])}
        return {"sound": "fire", "play": False}

    # -- the contract
    def label(self, member: str) -> str:
        return "Fire sound" if member == "fire" else member

    def value_schema(self, member: str) -> dict:
        try:
            rows = [r for r in O.static_outputs() if r["kind"] in KINDS and r["kind"] != "none"]
        except Exception:                                  # noqa: BLE001 - a config that doesn't read: no outputs
            rows = []
        return {"oneOf": [
            {"const": "off", "title": "Off"},
            {"type": "object", "title": "Play on", "required": ["output"], "additionalProperties": False,
             "properties": {
                 "output": {"type": "string", "enum": [r["id"] for r in rows],
                            "x-ui": {"label": "Play on", "labels": {r["id"]: r["label"] for r in rows}}},
                 "volume": {**range_schema(0, 100, "Volume", unit="%", ends=("Silent", "Loud")),
                            "x-ui": {"label": "Volume (a Sonos)", "unset_label": "As it is"}}}},
        ], "default": "off", "x-ui": {"label": "Fire sound", "default_policy": "ignore"}}

    def normalize(self, member: str, value: Any) -> Any:
        if member != "fire":
            raise ValueError(f"no such ambient sound: {member}")
        if value in ("off", None):
            return "off"
        if not isinstance(value, dict) or set(value) - {"output", "volume"}:
            raise ValueError('"off" or {"output": "<output id>", "volume"?: 0-100}')
        k = O.kind(value.get("output"))
        if k is None:
            raise ValueError(f"not an output: {value.get('output')!r} (docs/SOUND.md)")
        if k not in KINDS:
            raise ValueError(f"the fire can't play on {value['output']} (it plays on a screen's page or a Sonos)")
        if k == "none":
            return "off"
        out: dict[str, Any] = {"output": value["output"]}
        if "volume" in value and value["volume"] is not None:
            vol = value["volume"]
            if not isinstance(vol, int) or isinstance(vol, bool) or not 0 <= vol <= 100:
                raise ValueError("volume: 0-100")
            out["volume"] = vol
        return out

    def show(self, member: str, value: Any) -> str:
        if not isinstance(value, dict):
            return "Off"
        vol = f" at {value['volume']}%" if "volume" in value else ""
        return f"On {O.label_of(value['output'])}{vol}"

    def words(self, member: str, value: Any) -> str:
        return self.show(member, value)

    async def read(self, members: list[str]) -> dict[str, Reading]:
        return {m: Reading(self.value.get(m, "off")) for m in members}

    async def apply(self, desired: dict[str, Any], opts: dict | None = None) -> Outcome:
        results: dict[str, Outcome] = {}
        async with self._lock:
            for m, v in desired.items():
                if m != "fire":
                    results[m] = Outcome("failed", "no such ambient sound", retry=False)
                    continue
                try:
                    results[m] = await self._fire(self.normalize(m, v))
                except ValueError as e:
                    results[m] = Outcome("failed", str(e), retry=False)
                except Exception as e:                     # noqa: BLE001 - a device that didn't answer
                    results[m] = Outcome("failed", f"{type(e).__name__}: {e}")
        rank = {"ok": 0, "unconfirmed": 1, "failed": 2}
        worst = max((o.status for o in results.values()), key=rank.get, default="ok")
        return Outcome(worst, "; ".join(f"{m}: {o.detail}" for m, o in results.items() if o.detail), results,
                       retry=all(o.retry for o in results.values()))

    async def _fire(self, new: Any) -> Outcome:
        old = self.value.get("fire", "off")
        old_out = old.get("output") if isinstance(old, dict) else None
        new_out = new.get("output") if isinstance(new, dict) else None
        notes = []
        if old_out and old_out != new_out:
            notes.append(await self._stop(old_out))
        if new_out:
            notes.append(await self._start(new_out, new.get("volume"), again=old_out == new_out))
        self.value["fire"] = new
        self._save()
        detail = "; ".join(n for n in notes if n)
        return Outcome("ok", detail)

    async def _start(self, output: str, volume: Optional[int], again: bool) -> str:
        kind = O.kind(output)
        if kind == "screen":
            sid = O.screen_id(output)
            n = self.broadcast(sid, MSG, {"sound": "fire", "play": True, "path": fire_path(output)})
            return "" if n else f"no page of {sid} is open: it starts when one opens"
        if kind == "sonos":
            if self.sonos is None:
                raise ValueError("this site has no Sonos")
            z = O.zone(output)
            pbm, volm = f"{z}.playback", f"{z}.volume"
            now = await self.sonos.read([pbm, volm])
            pb, vol = now[pbm].value, now[volm].value
            if _is_fire(pb):                                # already on (a re-apply, or a new volume)
                if volume is not None and volume != vol:
                    await self.sonos.apply({volm: volume}, {"over_s": FADE_S})
                return ""
            if isinstance(pb, dict):                        # music playing: never interrupted (only_if_idle)
                if not again:
                    self.kept[z] = None
                return "music already playing on the Sonos: left alone"
            self.kept[z] = {"playback": pb, "volume": vol}
            self._save()
            want: dict[str, Any] = {pbm: {"uri": self.lan_url(fire_path(output)), "title": FIRE_TITLE,
                                          "only_if_idle": True, "fade_s": FADE_S}}
            if volume is not None:
                want[volm] = volume
            got = await self.sonos.apply(want, {"over_s": FADE_S})
            return "" if got.status == "ok" else f"the Sonos: {got.detail or got.status}"
        return ""

    async def _stop(self, output: str) -> str:
        kind = O.kind(output)
        if kind == "screen":
            self.broadcast(O.screen_id(output), MSG, {"sound": "fire", "play": False})
            return ""
        if kind == "sonos" and self.sonos is not None:
            z = O.zone(output)
            kept = self.kept.pop(z, None)
            self._save()
            if not kept:
                return ""
            pbm, volm = f"{z}.playback", f"{z}.volume"
            now = await self.sonos.read([pbm])
            if not _is_fire(now[pbm].value):               # something else plays there now: leave it
                return ""
            back = kept.get("playback")
            want: dict[str, Any] = {pbm: back if back is not None else "stopped"}
            if isinstance(kept.get("volume"), int):
                want[volm] = kept["volume"]
            got = await self.sonos.apply(want, {"over_s": FADE_S, "put_back": [pbm]})
            return "" if got.status == "ok" else f"the Sonos not put back: {got.detail or got.status}"
        return ""


def _lan_url(path: str) -> str:
    """What a Sonos fetches: room_service on the LAN address (SM_LAN_HOST in .env) and the deployment's room port."""
    from smsound.files import lan_host
    host = lan_host()
    if not host:
        raise ValueError("no SM_LAN_HOST in .env (the address the Sonos fetches the sound from)")
    return f"http://{host}:{smconfig.deployment().port('room')}{path}"
