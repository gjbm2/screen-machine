"""Each scene's own settings, kept for the whole site (the Room page's panel under the mode tiles).

What a scene's settings are comes from the renderer's catalogue: presets.scenes.<name>.settings, an ordered mapping
name -> JSON-Schema property, its default being the preset's own value. Here is kept only what differs from that:

  <state dir>/scene_settings.json   {"version": 1, "scenes": {scene: {name: value}}}

  * One set of values per scene: nothing carries to a sibling scene, and every screen showing it agrees.
  * Kept until changed or reset. A value set back to the scene's default is forgotten.
  * Read against the catalogue as it is now: a value outside a range that has shrunk is clamped, a choice that has gone
    or a name the scene no longer has is left out (and left in the file: the scene may get it back).
  * A button (x-ui.widget "button", e.g. Put a log on) is a press: passed on once, never kept.

fold() puts them into a scene on its way to the renderer, under any params it carries itself; every route uses it
(screens.py ScreenController.scene_out, live_api's cue). A screen's desired value never holds them, so a mode's row
still compares equal.
"""

from __future__ import annotations

import copy
import logging
import math
from pathlib import Path
from typing import Any, Callable, Iterable

from .roomstate.schema import check_value
from .util import FileWriter, read_json

log = logging.getLogger("room_service.scene_settings")

_NONE = object()


class SettingsError(Exception):
    def __init__(self, status: int, code: str, detail: str) -> None:
        super().__init__(detail)
        self.status, self.code, self.detail = status, code, detail


def canonical_scene(spec: Any) -> tuple[Any, dict]:
    """(scene, params): the one way a scene is recorded, so two records of it compare equal. The scene is its bare
    name (a spec only where a name can't say it: a bare source, its own effects) and its params stand beside it."""
    if not isinstance(spec, dict):
        return copy.deepcopy(spec), {}
    params = spec.get("params")
    rest = {k: copy.deepcopy(v) for k, v in spec.items() if k != "params"}
    if set(rest) == {"preset"}:
        rest = rest["preset"]
    return rest, copy.deepcopy(params) if isinstance(params, dict) else {}


def preset_name(spec: Any) -> str | None:
    """The scene preset a spec names; None for a bare source or no scene."""
    name = spec.get("preset") if isinstance(spec, dict) else spec
    return name if isinstance(name, str) else None


def is_button(prop: Any) -> bool:
    return isinstance(prop, dict) and (prop.get("x-ui") or {}).get("widget") == "button"


def _same(a: Any, b: Any) -> bool:
    return a == b and isinstance(a, bool) == isinstance(b, bool)       # 1 == True, but a number is not a switch


def _clamped(value: Any, prop: dict) -> Any:
    """`value` as the setting takes it now, or _NONE when it can't."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        lo, hi = prop.get("minimum"), prop.get("maximum")
        if lo is not None and value < lo:
            value = lo
        if hi is not None and value > hi:
            value = hi
    return _NONE if check_value(value, prop) else value


class SceneSettings:
    def __init__(self, path: Path, catalog: Callable[[], dict | None]) -> None:
        """catalog: the renderer's catalogue as last read (None or empty: not read yet)."""
        self.path = Path(path)
        self._catalog = catalog
        self.files = FileWriter("scene-settings")
        raw = read_json(self.path, {})
        scenes = raw.get("scenes") if isinstance(raw, dict) else None
        self._kept: dict[str, dict] = {str(s): dict(v) for s, v in scenes.items() if isinstance(v, dict) and v} \
            if isinstance(scenes, dict) else {}

    # -- the catalogue ----------------------------------------------------------------------------------------------
    def _presets(self) -> dict:
        return ((self._catalog() or {}).get("presets") or {}).get("scenes") or {}

    @property
    def ready(self) -> bool:
        return bool(self._presets())

    def schema(self, scene: str | None) -> dict[str, dict]:
        """The scene's settings, in order ({}: none, or not a scene)."""
        s = (self._presets().get(scene) or {}).get("settings") if scene is not None else None
        return {k: p for k, p in s.items() if isinstance(p, dict)} if isinstance(s, dict) else {}

    def _props(self, spec: Any) -> dict:
        """Every param of the spec's plug-in."""
        preset = self._presets().get(preset_name(spec)) or {}
        source = spec.get("source") if isinstance(spec, dict) and "source" in spec else preset.get("source")
        for s in (self._catalog() or {}).get("sources") or []:
            if isinstance(s, dict) and s.get("name") == source:
                return (s.get("schema") or {}).get("properties") or {}
        return {}

    def without_buttons(self, spec: Any, params: dict | None) -> dict:
        """params with no press left in: what may be recorded, or sent as part of a scene."""
        if not params:
            return {}
        props = {**self._props(spec), **self.schema(preset_name(spec))}
        return {k: v for k, v in params.items() if not is_button(props.get(k))}

    # -- values -----------------------------------------------------------------------------------------------------
    def values(self, scene: str | None) -> dict:
        """What is kept for the scene and differs from its defaults now, in the settings' order."""
        kept = self._kept.get(scene) if scene is not None else None
        if not kept:
            return {}
        out = {}
        for name, prop in self.schema(scene).items():
            if name not in kept or is_button(prop):
                continue
            v = _clamped(kept[name], prop)
            if v is not _NONE and not ("default" in prop and _same(v, prop["default"])):
                out[name] = v
        return out

    def view(self) -> dict[str, dict]:
        """Status "scene_settings". Until the catalogue has been read, as kept."""
        if not self.ready:
            return copy.deepcopy(self._kept)
        return {s: v for s in sorted(self._kept) if (v := self.values(s))}

    def value(self, spec: Any, name: str) -> Any:
        """What `name` is on this scene when nothing else says: kept, else the scene's, else the plug-in's own.
        KeyError: nobody says."""
        scene = preset_name(spec)
        kept = self.values(scene)
        if name in kept:
            return kept[name]
        prop = self.schema(scene).get(name) or {}
        if "default" in prop:
            return copy.deepcopy(prop["default"])
        own = (self._presets().get(scene) or {}).get("params") or {}
        return copy.deepcopy(own[name] if name in own else self._props(spec)[name]["default"])

    def fold(self, spec: Any) -> Any:
        """The spec to send for a scene: its kept values under the params it carries itself, and no presses."""
        given = spec.get("params") if isinstance(spec, dict) else None
        params = {**self.values(preset_name(spec)), **self.without_buttons(spec, given)}
        if params == (given or {}):
            return spec
        out = dict(spec) if isinstance(spec, dict) else {"preset": spec}
        out.pop("params", None)
        return {**out, "params": params} if params else out

    # -- changes ----------------------------------------------------------------------------------------------------
    def check(self, scene: str, given: Any) -> tuple[dict, dict]:
        """(values, presses) of a change, or SettingsError; nothing is kept yet."""
        if not self.ready:
            raise SettingsError(503, "no_catalog", "the renderer hasn't said which scenes and settings it has yet")
        if scene not in self._presets():
            raise SettingsError(404, "unknown_scene", scene)
        if not isinstance(given, dict):
            raise SettingsError(400, "bad_request", "set must be an object of {setting: value}")
        props = self.schema(scene)
        values, presses = {}, {}
        for name, v in given.items():
            prop = props.get(name)
            if prop is None:
                raise SettingsError(400, "unknown_setting", f"{scene} has no setting {name!r}")
            why = check_value(v, prop)
            if why is None and isinstance(v, float) and not math.isfinite(v):
                why = "not a number"
            if why is None and is_button(prop) and not isinstance(v, bool):
                why = "a button is pressed with true"
            if why:
                raise SettingsError(400, "bad_value", f"{name}: {why}")
            if not is_button(prop):
                values[name] = v
            elif v:
                presses[name] = True
        return values, presses

    def set(self, scene: str, values: dict) -> None:
        """Keep checked values (check()). No await from reading to writing: overlapping changes all count."""
        props, kept = self.schema(scene), dict(self._kept.get(scene) or {})
        for name, v in values.items():
            if "default" in props[name] and _same(v, props[name]["default"]):
                kept.pop(name, None)
            else:
                kept[name] = v
        self._keep(scene, kept)

    def reset(self, scene: str) -> list[str]:
        """Back to the scene's own values; the names that change."""
        self.check(scene, {})
        was = list(self.values(scene))
        self._keep(scene, {})
        return was

    def _keep(self, scene: str, kept: dict) -> None:
        if kept == (self._kept.get(scene) or {}):
            return
        if kept:
            self._kept[scene] = kept
        else:
            self._kept.pop(scene, None)
        self.files.write_json(self.path, {"version": 1, "scenes": self._kept})

    async def close(self) -> None:
        await self.files.close()


def names_changed(a: dict, b: dict) -> Iterable[str]:
    return [k for k in {**a, **b} if k not in a or k not in b or not _same(a[k], b[k])]
