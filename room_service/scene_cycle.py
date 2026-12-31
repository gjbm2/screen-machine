"""A mode's scenes taking turns by themselves (owner, 24 Dec: "have a.d. or whatever pick a new scene for the room from among
the available ones within aquarium mode occasionally (e.g. every 30 mins) ... may want same for fire mode ... exposed as
mode settings on this panel").

For the scenes a mode is held on (tags ``auto: false`` and a ``modes`` word: the fires, the aquariums), which the renderer's
director never moves. A mode says it in its config, and the Room page's panel changes it:

  modes.json   "cycle": {"on": true, "every_min": 30}      where it starts; without the key the mode has no such settings
  <state dir>/mode_settings.json   {"version": 1, "modes": {zone: {mode: {name: value}}}}      what was changed from that

  * The choice is the family of the scene on screen: the scenes sharing a ``modes`` word with it. A new one joins by itself.
  * One pick for the whole room, sent to each of its live screens as a pick on the panel is, with that scene's kept settings
    (scene_settings.py). The renderer's own director is not used: it knows nothing of those.
  * Random, but every scene has its turn before one comes round again, and never the one that is on.
  * The time runs from the last change of scene, whoever made it, or of these settings: a scene picked by hand gets its
    full time. A restart of room_service starts it again.
"""
from __future__ import annotations

import asyncio
import copy
import logging
import random
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Iterable

from .roomstate.schema import check_value
from .scene_settings import SettingsError, preset_name
from .stream_client import StreamError
from .util import FileWriter, read_json, spawn

if TYPE_CHECKING:
    from .service import RoomService

log = logging.getLogger("room_service.scene_cycle")

LOOK_S = 5.0                    # how often it looks whether a change is due
AGAIN_S = 60.0                  # a scene the renderer refused: another one after this long
EVERY_MIN, EVERY_MAX = 5, 120   # minutes, on the panel
SETTINGS = {
    "cycle": {"type": "boolean", "x-ui": {"label": "Change scene by itself"}},
    "every_min": {"type": "integer", "minimum": EVERY_MIN, "maximum": EVERY_MAX,
                  "x-ui": {"label": "Every", "unit": "min", "widget": "slider", "step": 5, "when": {"cycle": True}}},
}


def mode_settings(cycle: dict | None) -> dict[str, dict]:
    """A mode's settings as the page draws them (JSON Schema, as a scene's are); {} for a mode without the key."""
    if cycle is None:
        return {}
    own = {"cycle": cycle["on"], "every_min": cycle["every_min"]}
    return {k: {**copy.deepcopy(p), "default": own[k]} for k, p in SETTINGS.items()}


def family(name: str | None, catalog: dict | None) -> list[str]:
    """The held scenes sharing a mode's word with this one, itself included ([]: it isn't one). As panelData.ts siblingsOf."""
    scenes = ((catalog or {}).get("presets") or {}).get("scenes") or {}

    def words(n: Any) -> set[str]:
        tags = (scenes.get(n) or {}).get("tags") or {}
        w = tags.get("modes")
        return set([w] if isinstance(w, str) else w or []) if tags.get("auto") is False else set()
    mine = words(name)
    return [n for n in scenes if words(n) & mine]


class SceneCycle:
    def __init__(self, svc: "RoomService", now: Callable[[], float] = time.monotonic, rng: random.Random | None = None) -> None:
        self.svc, self.now, self.rng = svc, now, rng or random.Random()
        self.path = Path(svc.cfg.state_dir) / "mode_settings.json"
        self.files = FileWriter("mode-settings")
        raw = read_json(self.path, {})
        zones = raw.get("modes") if isinstance(raw, dict) else None
        self._kept: dict[str, dict[str, dict]] = {
            str(z): {str(m): dict(v) for m, v in ms.items() if isinstance(v, dict)}
            for z, ms in (zones if isinstance(zones, dict) else {}).items() if isinstance(ms, dict)}
        self._seen: dict[str, tuple] = {}         # room -> (its zone's mode, the scenes on its screens)
        self._since: dict[str, float] = {}        # room -> when that, or the mode's settings, last changed
        self._had: dict[str, list[str]] = {}      # room -> the scenes that have had their turn, oldest first
        self._task: asyncio.Task | None = None

    # -- the settings -----------------------------------------------------------------------------------------------
    def _schema(self, zone: Any, mode: str) -> dict[str, dict]:
        m = zone.coordinator.cfg.modes.get(mode)
        return mode_settings(m.cycle) if m is not None and not m.abstract else {}

    def changed(self, zone: Any, mode: str) -> dict:
        """What was changed on the panel and differs from the mode's own."""
        kept = (self._kept.get(zone.id) or {}).get(mode) or {}
        return {k: kept[k] for k, p in self._schema(zone, mode).items()
                if k in kept and check_value(kept[k], p) is None and kept[k] != p["default"]}

    def values(self, zone: Any, mode: str) -> dict:
        return {**{k: p["default"] for k, p in self._schema(zone, mode).items()}, **self.changed(zone, mode)}

    def view(self, zone: Any) -> dict[str, dict]:
        """Status "mode_settings" of one zone: {mode: {name: value}}."""
        return {m: v for m in self._kept.get(zone.id) or {} if (v := self.changed(zone, m))}

    def set(self, zone: Any, mode: str, given: Any) -> dict:
        """Keep these (None: back to the mode's own). -> what differs now. SettingsError for what it can't take."""
        schema = self._schema(zone, mode)
        if not schema:
            raise SettingsError(404, "no_settings", f"{mode!r} is not a mode with settings")
        if given is not None and not isinstance(given, dict):
            raise SettingsError(400, "bad_request", "set must be an object of {setting: value}")
        for name, v in (given or {}).items():
            if name not in schema:
                raise SettingsError(400, "unknown_setting", f"{mode} has no setting {name!r}")
            if why := check_value(v, schema[name]):
                raise SettingsError(400, "bad_value", f"{name}: {why}")
        self._kept.setdefault(zone.id, {})[mode] = {**self.changed(zone, mode), **given} if given is not None else {}
        self._kept[zone.id][mode] = self.changed(zone, mode)
        for room, *_ in self._rooms(zone):           # a slider on its way past a short time changes nothing
            self._since[room] = self.now()
        self.files.write_json(self.path, {"version": 1, "modes": {
            z: {m: v for m, v in ms.items() if v} for z, ms in self._kept.items() if any(ms.values())}})
        self.svc.events.mark_dirty()
        return self.changed(zone, mode)

    # -- the turns --------------------------------------------------------------------------------------------------
    def _rooms(self, zone: Any = None) -> Iterable[tuple[str, Any, list]]:
        """(room, its zone, its screens' controllers): the site's rooms, and each screen in none by itself."""
        screens = self.svc.screens.controllers
        left = dict(screens)
        groups = [(r["id"], [left.pop(s) for s in r.get("screens") or [] if s in left]) for r in self.svc.site.view()]
        for room, cs in groups + [(f"screen:{s}", [c]) for s, c in left.items()]:
            if cs:
                z = self.svc.zones.for_target(f"screens.{cs[0].id}")
                if zone is None or z is zone:
                    yield room, z, cs

    @staticmethod
    def _shows(c: Any) -> str | None:
        """The scene on this screen by its preset name; None unless it is live and settled."""
        d = c.desired
        if c.layer != "live" or c.phase != "live" or not c.session or c.session.get("gone") or not isinstance(d, dict):
            return None
        return preset_name((d.get("live") or {}).get("scene"))

    async def look(self) -> None:
        for room, zone, cs in list(self._rooms()):
            mode = zone.coordinator.s["mode"]
            live = [(c, s) for c in cs if (s := self._shows(c)) is not None]
            seen = (mode["current"], mode["target"], tuple(s for _, s in live))
            if self._seen.get(room) != seen:
                self._seen[room], self._since[room] = seen, self.now()
                continue
            if not live or mode["target"] is not None or mode["current"] is None:
                continue
            v = self.values(zone, mode["current"])
            if not v.get("cycle") or self.now() - self._since[room] < v["every_min"] * 60.0:
                continue
            # (a screen of the room put on something else by hand is left on it)
            kin = next((f for _, s in live if (f := family(s, self._catalog()))), [])
            held = [(c, s) for c, s in live if s in kin]
            choice = self._pick(room, [s for _, s in held], kin) if held else None
            if choice is not None:
                await self._show(room, [c for c, _ in held], choice, v["every_min"])

    def _catalog(self) -> dict | None:
        return self.svc.stream.cached_catalog()

    def _pick(self, room: str, on: list[str], scenes: list[str]) -> str | None:
        """One of `scenes` that is on no screen, and hasn't had its turn while another still waits for one."""
        had = [s for s in self._had.get(room, []) if s in scenes and s not in on] + [s for s in dict.fromkeys(on) if s in scenes]
        others = [s for s in scenes if s not in on]
        if not others:
            return None
        waiting = [s for s in others if s not in had]
        if not waiting:                              # everyone has had one: a new round, from the one on now
            had, waiting = [s for s in had if s in on], others
        choice = self.rng.choice(waiting)
        self._had[room] = [*had, choice]
        return choice

    async def _show(self, room: str, cs: list, scene: str, every_min: int) -> None:
        """As a pick on the panel: a cue to each live screen. live_api.follow_scene records it when it comes on."""
        body = {"to": self.svc.screens.settings.fold(scene), "at": "now", "source": "mode"}
        cued = [c for c in cs if not c.change_by_art(scene)]
        got = await asyncio.gather(*(self.svc.stream.cue(c.session["id"], body) for c in cued), return_exceptions=True)
        self._since[room] = self.now()
        bad = [f"{c.id}: {r}" for c, r in zip(cued, got) if isinstance(r, Exception)]
        for r in got:
            if isinstance(r, Exception) and not isinstance(r, StreamError):
                raise r
        if bad:
            self._since[room] += AGAIN_S - every_min * 60.0
            log.warning("%s: %s not shown (%s); another in %d s", room, scene, "; ".join(bad), AGAIN_S)
        else:
            log.info("%s: changing scene by itself to %s (every %d min)", room, scene, every_min)

    # -- lifecycle --------------------------------------------------------------------------------------------------
    def start(self) -> None:
        self._task = spawn(self._run(), "scene-cycle")

    async def _run(self) -> None:
        while True:
            await asyncio.sleep(LOOK_S)
            try:
                await self.look()
            except Exception:                        # noqa: BLE001 - one bad look never ends the turns
                log.exception("scene cycle: this look failed")

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
            self._task = None
        await self.files.close()
