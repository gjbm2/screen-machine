"""ambience: where a scene's sound is heard, on the app's sound outputs (docs/SOUND.md; smsound.outputs), like karaoke's
Sound and the Music player's Play on (owner, 21 Dec: the fire's sound "should use the existing general purpose
mechanism"; 22 Dec: "it needs to be -- as it currently is -- in the control of the app where the sound emits").

This row says WHERE and nothing else. The sound itself exists only while screen control has a scene that makes one on
a screen (room_service/scene_sound.py, which hands this its sounds: ``scene_sounds``); with none, nothing plays
whatever this row says, and there is no way to start one from here.

Members:
  fire    where the log fire's sound (smsound/fire.py) is heard while a fire is on a screen:
            "screen"      (the default) on the screen showing it: that screen's own display page plays its fire (a
                          "sound.ambience" message on its control socket; a page that connects later is told in its
                          welcome). Two screens with fires each play their own.
            {"output": "<output id>", "volume"?: 0..100}   on one of smsound.outputs' ids, of the kinds the fire can
                          play to (routes/sound/api.py CONSUMERS["fire"]):
              screen:<id>   only that screen, when it is the one showing a fire (a page never plays a fire its own
                            screen isn't showing).
              sonos:<zone>  the zone plays the fire's WAV from room_service, through the Sonos adapter, as a mode's
                            Sonos rows would: music already playing is left alone (only_if_idle), the fire fades in
                            over 3 s at ``volume`` (the zone's volume; unset: the zone's own), and when the fire goes
                            (or the row moves elsewhere) the volume and what was there before are put back
                            (put_back), unless something else is playing by then.
                            With several fires it plays one: a fire on a screen of its own room first.
            "off"         nowhere (``{"output": "none"}`` means the same).
          A mode sets it as any row ({"set": {"output": "sonos:drawing-room", "volume": 22}, "restore": true}); the
          Room page's mode editor offers the outputs by name.

The value is held here (persisted in state_dir/ambience.json, contract rule 10), so read() is what was last applied.
  motor   the motor of a picture that moves before a scene (the false painting; smsound/panel.py), always on the
          screen it moves on and nowhere else: the page that is that screen, not one that watches it (the Room page's
          previews), in time with its picture (a "sound.panel" message, from the renderer's session.panel):
            "screen" (the default) | "off" | {"volume": 0..100}
          Silent while the Sonos in that room, karaoke or the piano plays music.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from pathlib import Path
from typing import Any, Callable, Optional

import aiohttp

import smconfig
from smsound import outputs as O
from smsound.panel import MADE

from ..roomstate.contract import Adapter, Outcome, Reading
from ..roomstate.schema import range_schema

log = logging.getLogger("room_service.ambience")

KINDS = ("screen", "sonos", "none")              # what the fire can play to (routes/sound/api.py CONSUMERS["fire"])
SCENE_PATH = "/audio/scene/"                     # + <session id>.wav (audio_files.py): a scene's own sound
ON_SCREEN = "screen"                             # the value: on the screen showing the fire
FIRE_TITLE = "Log fire"
FADE_S = 3.0
STATE_FILE = "ambience.json"
MSG = "sound.ambience"
PANEL_MSG = "sound.panel"
PANEL_PATH = "/audio/panel/"                     # + <sound>-<way>-<ms>.wav
BUSY_WAIT_S = 0.5                                # the music's own services get this long to say whether they play
BUSY_KEEP_S = 10.0


def sound_path(session: str) -> str:
    return f"{SCENE_PATH}{session}.wav"


def _is_fire(pb: Any) -> bool:
    return isinstance(pb, dict) and SCENE_PATH in str(pb.get("uri") or "")


class AmbienceAdapter(Adapter):
    subsystem = "ambience"
    subsystem_label = "Ambient sound"
    kind = "level"
    members = ["fire", "motor"]
    poll_s = 5.0
    change_time_s = 20.0
    category = "device"

    def __init__(self, state_dir: str | Path, broadcast: Callable[[str, str, dict], int],
                 sonos: Optional[Adapter] = None, lan_url: Optional[Callable[[str], str]] = None,
                 to_glass: Optional[Callable[[str, str, dict], bool]] = None) -> None:
        self.path = Path(state_dir) / STATE_FILE
        self.broadcast = broadcast
        self.to_glass = to_glass or (lambda *a: False)      # only the page that is the screen, never one that watches it
        self.sonos = sonos if sonos is not None and not getattr(sonos, "placeholder", False) else None
        self.lan_url = lan_url or _lan_url
        self.value: dict[str, Any] = {"fire": ON_SCREEN, "motor": ON_SCREEN}
        self._busy: dict[str, tuple[float, Optional[str]]] = {}     # screen -> (when, what music was playing)
        self._cues: set[asyncio.Task] = set()
        self.fires: dict[str, str] = {}          # session id -> the screen its fire is on (scene_sound.py's)
        self.playing: dict[str, str] = {}        # output id -> the sound's path it plays
        self.kept: dict[str, Any] = {}           # sonos zone -> {"playback", "volume"} from before the fire, or None
        self._lock = asyncio.Lock()

    # -- persistence
    def restore(self) -> None:
        try:
            raw = json.loads(self.path.read_text())
        except (OSError, ValueError):
            return
        kept = raw.get("value") if isinstance(raw, dict) else None
        for m in self.members:
            v = kept.get(m) if isinstance(kept, dict) else None
            try:
                self.value[m] = self.normalize(m, v) if v is not None else ON_SCREEN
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
        path = self.playing.get(f"{O.SCREEN_PREFIX}{screen}")
        return {"sound": "fire", "play": True, "path": path} if path else {"sound": "fire", "play": False}

    # -- the sounds that exist (scene_sound.py: screen control's), and where each is heard
    async def scene_sounds(self, sounds: dict[str, dict]) -> None:
        """The scene sounds there are now ({session: {"screen", "sound"}}): place them, and stop what has gone."""
        async with self._lock:
            self.fires = {sid: s["screen"] for sid, s in sounds.items() if s.get("sound") == "fire"}
            for note in await self._place():
                log.info("fire sound: %s", note)

    def _wanted(self) -> dict[str, str]:
        """output id -> the path it should play: only for fires that exist."""
        v = self.value.get("fire")
        if not self.fires or v == "off":
            return {}
        if v == ON_SCREEN:
            return {f"{O.SCREEN_PREFIX}{screen}": sound_path(sid) for sid, screen in self.fires.items()}
        out = v["output"]
        if O.kind(out) == "screen":                        # a screen's page plays the fire that screen shows
            sid = next((s for s, screen in self.fires.items() if screen == O.screen_id(out)), None)
            return {out: sound_path(sid)} if sid else {}
        try:
            room = O.room_of(out)
            near = set((smconfig.rooms().get(room) or {}).get("screens") or []) if room else set()
        except Exception:                                  # noqa: BLE001 - a config that doesn't read: any fire
            near = set()
        sid = next((s for s, screen in self.fires.items() if screen in near), next(iter(self.fires)))
        return {out: sound_path(sid)}

    async def _place(self, again: bool = False) -> list[str]:
        want = self._wanted()
        v = self.value.get("fire")
        volume = v.get("volume") if isinstance(v, dict) else None
        notes = []
        for out in [o for o in self.playing if o not in want]:
            self.playing.pop(out)
            notes.append(await self._stop(out))
        for out, path in want.items():
            if again or self.playing.get(out) != path:
                self.playing[out] = path
                notes.append(await self._start(out, path, volume))
        return [n for n in notes if n]

    # -- the false painting's motor: a sound on the screen's own page, in time with its picture
    def on_stream_event(self, evt: dict) -> None:
        if evt.get("type") == "session.panel" and evt.get("screen") and evt.get("sound"):
            t = asyncio.get_running_loop().create_task(self._panel(evt))
            self._cues.add(t)
            t.add_done_callback(self._cues.discard)

    async def _panel(self, evt: dict) -> None:
        v = self.value.get("motor")
        if v == "off":
            return
        screen, way = str(evt["screen"]), str(evt.get("way"))
        why = await self._music(screen)
        if why:
            log.info("%s: the painting moves in silence (%s)", screen, why)
            return
        ms = int(round(1000 * float(evt.get("seconds") or 0)))
        self.to_glass(screen, PANEL_MSG, {
            "session": evt.get("session"), "way": way, "pts": evt.get("pts"), "seconds": ms / 1000,
            "volume": v.get("volume", 100) if isinstance(v, dict) else 100,
            "path": f"{PANEL_PATH}{evt.get('sound')}-{way}-{ms}.wav?v={MADE}"})

    async def _music(self, screen: str) -> Optional[str]:
        """What music plays in the screen's room, or None (also when nobody answers in time)."""
        now = time.monotonic()
        at, what = self._busy.get(screen, (-1e9, None))
        if now - at < BUSY_KEEP_S:
            return what
        got = await asyncio.gather(*(asyncio.wait_for(f, BUSY_WAIT_S) for f in self.music_checks(screen)),
                                   return_exceptions=True)
        what = next((g for g in got if isinstance(g, str)), None)
        self._busy[screen] = (now, what)
        return what

    def music_checks(self, screen: str) -> list:
        async def sonos() -> Optional[str]:
            room = O.room_of(f"{O.SCREEN_PREFIX}{screen}")
            zones = [z for z in (smconfig.rooms().get(room) or {}).get("sonos") or [] if room]
            members = [m for z in zones if (m := f"{z}.playback") in self.sonos.members]
            now = await self.sonos.read(members) if members else {}
            return "music on the Sonos" if any(isinstance(r.value, dict) and not _is_fire(r.value)
                                               for r in now.values()) else None

        async def get(url: str) -> dict:
            async with aiohttp.ClientSession() as s, s.get(url) as r:
                return await r.json()

        async def karaoke() -> Optional[str]:
            d = await get(smconfig.url("flask") + "/api/karaoke/now")
            return "karaoke" if (d.get("player") or {}).get("state") == "playing" else None

        async def piano() -> Optional[str]:
            base = smconfig.url("show") + "/api/v1/"
            player, tests = await asyncio.gather(get(base + "player"), get(base + "test"))
            on = any((s or {}).get("state") == "playing" for s in (tests.get("sources") or {}).values())
            return "the piano" if on or player.get("state") == "playing" else None
        return ([sonos()] if self.sonos is not None else []) + [karaoke(), piano()]

    # -- the contract
    def label(self, member: str) -> str:
        return {"fire": "Fire sound plays on", "motor": "Painting's motor sound"}.get(member, member)

    def value_schema(self, member: str) -> dict:
        if member == "motor":
            return {"oneOf": [
                {"const": ON_SCREEN, "title": "On the screen"},
                {"const": "off", "title": "Off"},
                {"type": "object", "title": "At a volume", "required": ["volume"], "additionalProperties": False,
                 "properties": {"volume": range_schema(0, 100, "Volume", unit="%", ends=("Silent", "Loud"))}},
            ], "default": ON_SCREEN, "x-ui": {"label": self.label(member), "default_policy": "ignore"}}
        try:
            rows = [r for r in O.static_outputs() if r["kind"] in KINDS and r["kind"] != "none"]
        except Exception:                                  # noqa: BLE001 - a config that doesn't read: no outputs
            rows = []
        return {"oneOf": [
            {"const": ON_SCREEN, "title": "The screen showing the fire"},
            {"const": "off", "title": "Nowhere"},
            {"type": "object", "title": "Play on", "required": ["output"], "additionalProperties": False,
             "properties": {
                 "output": {"type": "string", "enum": [r["id"] for r in rows],
                            "x-ui": {"label": "Play on", "labels": {r["id"]: r["label"] for r in rows}}},
                 "volume": {**range_schema(0, 100, "Volume", unit="%", ends=("Silent", "Loud")),
                            "x-ui": {"label": "Volume (a Sonos)", "unset_label": "As it is"}}}},
        ], "default": ON_SCREEN, "x-ui": {"label": "Fire sound plays on", "default_policy": "ignore"}}

    def normalize(self, member: str, value: Any) -> Any:
        if member not in self.members:
            raise ValueError(f"no such ambient sound: {member}")
        if value == "off":
            return "off"
        if value in (ON_SCREEN, None):
            return ON_SCREEN
        if member == "motor":
            vol = value.get("volume") if isinstance(value, dict) and set(value) == {"volume"} else None
            if not isinstance(vol, int) or isinstance(vol, bool) or not 0 <= vol <= 100:
                raise ValueError('"screen", "off" or {"volume": 0-100}')
            return {"volume": vol}
        if not isinstance(value, dict) or set(value) - {"output", "volume"}:
            raise ValueError('"screen", "off" or {"output": "<output id>", "volume"?: 0-100}')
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
        if member == "motor":
            return "Off" if value == "off" else f"At {value['volume']}%" if isinstance(value, dict) else "On the screen"
        if value == "off":
            return "Nowhere"
        if not isinstance(value, dict):
            return "The screen showing the fire"
        vol = f" at {value['volume']}%" if "volume" in value else ""
        return f"{O.label_of(value['output'])}{vol}"

    def words(self, member: str, value: Any) -> str:
        return self.show(member, value)

    async def read(self, members: list[str]) -> dict[str, Reading]:
        return {m: Reading(self.value.get(m, ON_SCREEN)) for m in members}

    async def apply(self, desired: dict[str, Any], opts: dict | None = None) -> Outcome:
        results: dict[str, Outcome] = {}
        async with self._lock:
            for m, v in desired.items():
                if m not in self.members:
                    results[m] = Outcome("failed", "no such ambient sound", retry=False)
                    continue
                try:
                    if m == "motor":
                        self.value[m] = self.normalize(m, v)
                        self._save()
                        results[m] = Outcome("ok")
                    else:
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
        self.value["fire"] = new
        self._save()
        notes = await self._place(again=True)
        if not self.fires and new != "off":
            notes.append("no fire is on a screen: it is heard there when one is")
        return Outcome("ok", "; ".join(notes))

    async def _start(self, output: str, path: str, volume: Optional[int]) -> str:
        kind = O.kind(output)
        if kind == "screen":
            sid = O.screen_id(output)
            n = self.broadcast(sid, MSG, {"sound": "fire", "play": True, "path": path})
            return "" if n else f"no page of {sid} is open: it starts when one opens"
        if kind == "sonos":
            if self.sonos is None:
                raise ValueError("this site has no Sonos")
            z = O.zone(output)
            pbm, volm = f"{z}.playback", f"{z}.volume"
            now = await self.sonos.read([pbm, volm])
            pb, vol = now[pbm].value, now[volm].value
            uri = self.lan_url(path)
            if _is_fire(pb) and str(pb.get("uri")) == uri:  # already on (a re-apply, or a new volume)
                if volume is not None and volume != vol:
                    await self.sonos.apply({volm: volume}, {"over_s": FADE_S})
                return ""
            if isinstance(pb, dict) and not _is_fire(pb):   # music playing: never interrupted (only_if_idle)
                self.kept.pop(z, None)
                self._save()
                return "music already playing on the Sonos: left alone"
            if not _is_fire(pb):                            # (another fire's sound there: what was kept stays kept)
                self.kept[z] = {"playback": pb, "volume": vol}
                self._save()
            want: dict[str, Any] = {pbm: {"uri": uri, "title": FIRE_TITLE, "only_if_idle": not _is_fire(pb),
                                          "fade_s": FADE_S}}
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
            pb = now[pbm].value
            if isinstance(pb, dict) and not _is_fire(pb):  # something else plays there now: leave it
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
