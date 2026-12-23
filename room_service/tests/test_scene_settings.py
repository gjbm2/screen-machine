"""Each scene's own settings (room_service/scene_settings.py, stream_service/plugins/CONVENTIONS.md "Scene settings"): kept per scene for the whole site,
sent with the scene, set at once on every screen showing it, and never in a screen's desired value."""
from __future__ import annotations

import asyncio
import copy
import json

import pytest
import pytest_asyncio
from aiohttp import web

from room_service.live_api import build_library
from room_service.roomstate.model import validate
from room_service.scene_settings import SceneSettings, SettingsError, canonical_scene

from .conftest import Harness
from .fakes import CATALOG, FakeStreamService

SIZE = {"type": "number", "minimum": 0.0, "maximum": 1.0, "default": 0.5, "x-ui": {"label": "Fire size"}}
SPARKS = {"type": "number", "minimum": 0.0, "maximum": 1.0, "default": 0.4, "x-ui": {"label": "Sparks"}}
LOG = {"type": "boolean", "default": False, "x-ui": {"label": "Put a log on", "widget": "button"}}
TIME = {"type": "string", "enum": ["auto", "set"], "default": "auto", "x-ui": {"label": "Changes by time of day"}}
TAGS = {"auto": False, "modes": ["fireside"]}


def catalog() -> dict:
    cat = copy.deepcopy(CATALOG)
    cat["sources"].append({"name": "log_fire", "label": "Log fire", "internal": False, "schema": {"properties": {
        "style": {"type": "string", "default": "hearth"}, "fire_size": {**SIZE, "default": 0.45}, "crackle": SPARKS,
        "add_log": LOG, "glow": {"type": "number", "default": 0.7}}}})
    fires = {"fire_size": SIZE, "crackle": SPARKS, "add_log": LOG}
    cat["presets"]["scenes"].update({
        "log-fire": {"label": "Log fire", "source": "log_fire", "params": {"fire_size": 0.5}, "tags": TAGS,
                     "settings": copy.deepcopy(fires)},
        "log-fire-stove": {"label": "Stove", "source": "log_fire", "params": {"fire_size": 0.5, "style": "stove"},
                           "tags": TAGS, "settings": {**copy.deepcopy(fires), "time": TIME}}})
    return cat


class Renderer(FakeStreamService):
    """The shared fake, holding each session's scene and its params as the renderer does."""

    def __init__(self, token: str) -> None:
        super().__init__(token)
        self.cat = catalog()
        self.make_delay = 0.0            # a cue's scene takes this long to make
        self.refuse_patch = False

    def params_of(self, spec) -> tuple[str, dict]:
        body = spec if isinstance(spec, dict) else {"preset": spec}
        p = self.cat["presets"]["scenes"].get(body.get("preset")) or {}
        props = next((s["schema"]["properties"] for s in self.cat["sources"] if s["name"] == p.get("source")), {})
        out = {k: v.get("default") for k, v in {**props, **(p.get("settings") or {})}.items()}
        return body.get("preset") or body.get("source"), {**out, **(p.get("params") or {}), **(body.get("params") or {})}

    def _look(self, s: dict) -> dict:
        if "scene_params" not in s:
            s["current_scene"], s["scene_params"] = self.params_of(s["scene"])
        return s

    def _summary(self, s: dict) -> dict:
        self._look(s)
        return {**super()._summary(s), "scene": s["current_scene"], "scene_params": s["scene_params"]}

    async def _catalog(self, request):
        return web.json_response(self.cat)

    async def _patch(self, request):
        body = await self._body(request)
        s = self.sessions.get(request.match_info["id"])
        if s is None:
            return web.json_response({"error": "not_found"}, status=404)
        if self.refuse_patch:
            return web.json_response({"error": "boom", "detail": "no"}, status=500)
        self._look(s)
        if body.get("scene") is not None:
            s["scene"] = body["scene"]
            s["current_scene"], s["scene_params"] = self.params_of(body["scene"])
        s["scene_params"].update({k: v for k, v in (body.get("params") or {}).items() if k != "add_log"})
        if self.patch_delay:
            await asyncio.sleep(self.patch_delay)
        return web.json_response({"ok": True})

    async def _renew(self, request):
        """(the shared fake answers a cue here too)"""
        body = await self._body(request)
        sid = request.match_info["id"]
        s = self.sessions.get(sid)
        if s is None:
            return web.json_response({"error": "not_found"}, status=404)
        if request.path.endswith("/cue") and body["to"] != "auto":
            self._look(s)

            def on() -> None:
                s["scene"] = body["to"]
                s["current_scene"], s["scene_params"] = self.params_of(body["to"])
                self._evt(sid, "session.transition", kind="scene", phase="started", scene=s["current_scene"],
                          cause="manual")
            self._later(self.make_delay, on)
        return web.json_response({"session": sid, "state": "live"})


SCREENS = {n: {"gpu": 0, "live_enabled": True, "mask_push": False} for n in ("devtest", "north-screen")}


@pytest_asyncio.fixture
async def h(tmp_path):
    hz = Harness(tmp_path)
    hz.stream = Renderer(hz.stream.token)
    hz.overrides = {"screens": SCREENS}
    await hz.start()
    try:
        yield hz
    finally:
        await hz.stop()


async def live(h: Harness, scene="log-fire", screen="devtest", **more) -> dict:
    """The screen live on the scene; -> the renderer's session."""
    st, _ = await h.api("PUT", f"/api/v1/screens/{screen}", {"desired": {"live": {"scene": scene, **more}}})
    assert st == 202
    await h.wait_phase("live", screen)
    return h.stream.sessions[h.screen(screen).session["id"]]


async def change(h: Harness, scene: str, body: dict) -> tuple[int, dict]:
    return await h.api("PATCH", f"/api/v1/scenes/{scene}/settings", body)


def shown(s: dict, name: str):
    return s["scene_params"][name]


def presses(h: Harness) -> list:
    return [c for c in h.stream.calls_of("PATCH") if (c[2].get("params") or {}).get("add_log")]


# -- the store --------------------------------------------------------------------------------------------------------

def store(tmp_path, cat) -> SceneSettings:
    return SceneSettings(tmp_path / "scene_settings.json", lambda: cat)


def test_kept_across_a_restart_and_only_what_differs(tmp_path):
    s = store(tmp_path, catalog())
    s.set("log-fire", s.check("log-fire", {"fire_size": 0.8, "crackle": 0.4})[0])      # 0.4 is its own value
    assert s.values("log-fire") == {"fire_size": 0.8} and s.values("log-fire-stove") == {}
    assert store(tmp_path, catalog()).view() == {"log-fire": {"fire_size": 0.8}}
    s.set("log-fire", {"fire_size": 0.5})
    assert store(tmp_path, catalog()).view() == {}


def test_read_against_the_catalogue_as_it_is_now(tmp_path):
    (tmp_path / "scene_settings.json").write_text(json.dumps({"version": 1, "scenes": {
        "log-fire": {"fire_size": 0.9, "gone": 3, "add_log": True}, "log-fire-stove": {"time": "never"}}}))
    cat = catalog()
    cat["presets"]["scenes"]["log-fire"]["settings"]["fire_size"]["maximum"] = 0.7
    s = store(tmp_path, cat)
    assert s.view() == {"log-fire": {"fire_size": 0.7}}
    assert store(tmp_path, None).view()["log-fire"]["fire_size"] == 0.9                 # not read yet: as kept


@pytest.mark.parametrize("scene,given,status", [
    ("nope", {}, 404), ("log-fire", {"nope": 1}, 400), ("log-fire", {"fire_size": 2}, 400),
    ("log-fire", {"fire_size": True}, 400), ("log-fire", {"fire_size": float("nan")}, 400),
    ("log-fire", {"add_log": 1}, 400), ("log-fire", [], 400)])
def test_a_change_that_cannot_be(tmp_path, scene, given, status):
    with pytest.raises(SettingsError) as e:
        store(tmp_path, catalog()).check(scene, given)
    assert e.value.status == status


def test_folded_under_the_scenes_own_params_without_presses(tmp_path):
    s = store(tmp_path, catalog())
    s.set("log-fire", {"fire_size": 0.8, "crackle": 0.1})
    assert s.fold("log-fire") == {"preset": "log-fire", "params": {"fire_size": 0.8, "crackle": 0.1}}
    assert s.fold({"preset": "log-fire", "params": {"fire_size": 0.2, "add_log": True}})["params"] == \
        {"fire_size": 0.2, "crackle": 0.1}
    assert s.fold("fractal-zoom") == "fractal-zoom" and s.fold({"source": "log_fire"}) == {"source": "log_fire"}
    assert canonical_scene({"preset": "a", "params": {"x": 1}}) == ("a", {"x": 1}) and canonical_scene("a") == ("a", {})


# -- through the room --------------------------------------------------------------------------------------------------

async def test_a_change_reaches_every_screen_showing_it_and_stays_out_of_desired(h):
    a, b = await live(h), await live(h, screen="north-screen")
    st, body = await change(h, "log-fire", {"set": {"fire_size": 0.8}})
    assert (st, body) == (200, {"scene": "log-fire", "values": {"fire_size": 0.8}})
    assert shown(a, "fire_size") == shown(b, "fire_size") == 0.8
    assert h.screen().desired == {"live": {"scene": "log-fire"}}
    _, status = await h.api("GET", "/api/v1/status")
    assert status["scene_settings"] == {"log-fire": {"fire_size": 0.8}}
    st, body = await change(h, "log-fire", {"reset": True})
    assert (st, body["values"]) == (200, {}) and shown(a, "fire_size") == shown(b, "fire_size") == 0.5
    _, status = await h.api("GET", "/api/v1/status")
    assert status["scene_settings"] == {}


async def test_each_scene_has_its_own_and_gets_them_back(h):
    s = await live(h)
    await change(h, "log-fire", {"set": {"fire_size": 0.8}})
    for scene, size in (("log-fire-stove", 0.5), ("log-fire", 0.8)):
        st, _ = await h.api("POST", "/api/v1/screens/devtest/cue", {"to": scene, "at": "now"})
        assert st == 202
        await h.wait(lambda: s.get("current_scene") == scene, 2, scene)
        assert shown(s, "fire_size") == size
    assert h.screen().desired == {"live": {"scene": "log-fire"}}


async def test_a_change_while_its_scene_is_being_made_reaches_it(h):
    s = await live(h)
    h.stream.make_delay = 0.3
    await h.api("POST", "/api/v1/screens/devtest/cue", {"to": "log-fire-stove"})
    st, _ = await change(h, "log-fire-stove", {"set": {"fire_size": 0.9}})
    assert st == 200 and shown(s, "fire_size") == 0.5                                   # still the hearth, as it was
    await h.wait(lambda: s["current_scene"] == "log-fire-stove" and shown(s, "fire_size") == 0.9, 2, "the stove at 0.9")


async def test_two_changes_at_once_both_count(h):
    s = await live(h)
    h.stream.patch_delay = 0.1
    got = await asyncio.gather(change(h, "log-fire", {"set": {"fire_size": 0.8}}),
                               change(h, "log-fire", {"set": {"crackle": 0.1}}),
                               change(h, "log-fire", {"set": {"fire_size": 0.3}}))
    assert [g[0] for g in got] == [200] * 3
    assert (shown(s, "fire_size"), shown(s, "crackle")) == (0.3, 0.1)
    # and two edits of a screen's other params
    await asyncio.gather(h.api("PATCH", "/api/v1/screens/devtest/live", {"params": {"glow": 0.2}}),
                         h.api("PATCH", "/api/v1/screens/devtest/live", {"params": {"draught": 0.6}}))
    assert h.screen().desired["live"]["params"] == {"glow": 0.2, "draught": 0.6}


async def test_a_press_goes_once_to_the_screens_and_is_never_kept(h):
    await live(h)
    st, body = await change(h, "log-fire", {"set": {"add_log": True}})
    assert (st, body["values"]) == (200, {}) and len(presses(h)) == 1
    st, _ = await h.api("PATCH", "/api/v1/screens/devtest/live", {"params": {"add_log": True}})    # the screen's card
    assert st == 200 and len(presses(h)) == 2 and h.screen().desired == {"live": {"scene": "log-fire"}}
    st, body = await change(h, "log-fire-stove", {"set": {"add_log": True}})
    assert (st, body["error"]) == (409, "not_live") and len(presses(h)) == 2


async def test_a_screens_card_keeps_a_setting_for_the_scene_and_the_rest_for_the_screen(h):
    s = await live(h)
    st, body = await h.api("PATCH", "/api/v1/screens/devtest/live", {"params": {"fire_size": 0.7, "glow": 0.2}})
    assert st == 200 and body["desired"] == {"live": {"scene": "log-fire", "params": {"glow": 0.2}}}
    assert (shown(s, "fire_size"), shown(s, "glow")) == (0.7, 0.2)
    assert h.svc.screens.settings.values("log-fire") == {"fire_size": 0.7}
    st, body = await h.api("PATCH", "/api/v1/screens/devtest/live", {"params": {"fire_size": 7}})
    assert (st, body["error"]) == (400, "bad_value")
    # back to the scene as a mode's row names it: what the screen's card set goes, the scene's own setting stays
    await live(h)
    await h.wait(lambda: shown(s, "glow") == 0.7, 2, "glow back")
    assert shown(s, "fire_size") == 0.7


async def test_the_same_scene_said_another_way_is_not_made_again(h):
    await live(h)
    n = len(h.stream.calls_of("PATCH"))
    await live(h, scene={"preset": "log-fire", "params": {}})
    await h.wait(lambda: h.screen().session["live"] == h.screen().desired["live"], 2, "settled")
    assert len(h.stream.calls_of("PATCH")) == n


async def test_a_session_made_again_keeps_the_scenes_params(h):
    await live(h, params={"glow": 0.2})
    await change(h, "log-fire", {"set": {"fire_size": 0.8}})
    c = h.screen()
    first = c.session["id"]
    h.stream.fail_session(first)
    await h.wait(lambda: c.session is not None and c.session["id"] != first and c.phase == "live", 5, "live again")
    s = h.stream._look(h.stream.sessions[c.session["id"]])
    assert (shown(s, "glow"), shown(s, "fire_size")) == (0.2, 0.8)


async def test_the_renderer_away_keeps_the_value_for_next_time(h):
    s = await live(h)
    h.stream.refuse_patch = True
    st, body = await change(h, "log-fire", {"set": {"fire_size": 0.8}})
    assert (st, body["values"]) == (200, {"fire_size": 0.8}) and shown(s, "fire_size") == 0.5
    h.stream.refuse_patch = False
    await h.api("PUT", "/api/v1/screens/devtest", {"desired": "art"})
    await h.wait(lambda: h.screen().session is None, 3, "art")
    s = await live(h)
    assert shown(h.stream._look(s), "fire_size") == 0.8


async def test_refusals_and_the_catalogue_not_read_yet(h):
    for scene, body, want in (("nope", {"reset": True}, 404), ("log-fire", {"set": {"nope": 1}}, 400),
                              ("log-fire", {"set": {"fire_size": 9}}, 400), ("log-fire", {}, 400),
                              ("log-fire", {"set": {}, "reset": True}, 400)):
        st, _ = await change(h, scene, body)
        assert st == want, (scene, body, st)

    async def away(max_age_s: float = 30.0):
        raise asyncio.TimeoutError
    h.svc.stream._catalog, h.svc.stream.catalog = None, away
    st, body = await change(h, "log-fire", {"set": {"fire_size": 0.8}})
    assert (st, body["error"]) == (503, "no_catalog")


async def test_a_restarted_room_still_has_them(h):
    await change(h, "log-fire", {"set": {"fire_size": 0.8}})
    await h.restart_room()
    s = await live(h)
    assert shown(h.stream._look(s), "fire_size") == 0.8


async def test_every_fireplace_makes_the_fires_sound(h):
    seen = []

    async def heard(sounds):
        seen.append(sounds)
    h.svc.scene_sounds.on_change = heard
    s = await live(h, scene="log-fire-stove")
    await h.wait(lambda: h.svc.scene_sounds.live, 3, "a sound")
    assert seen[-1] == {s["session"]: {"screen": "devtest", "sound": "fire"}}
    assert h.svc.scene_sounds.live[s["session"]]["state"].style == "stove"
    await live(h, scene="fractal-zoom")
    await h.wait(lambda: not h.svc.scene_sounds.live, 3, "no sound")


# -- the mode's panel, and the scenes' own pictures ---------------------------------------------------------------------

MODES = {"default": "a", "modes": {"a": {"state": {}}}, "transitions": [{"from": "*", "to": "*", "steps": ["rest"]}]}


def test_a_modes_panel_is_a_list_of_targets_and_blocks():
    from room_service.roomstate.fakes import FakeLevel
    from room_service.roomstate.model import RoomConfig
    ads = [FakeLevel("blinds", {"ch02": 0})]

    def raw(panel):
        out = copy.deepcopy(MODES)
        out["modes"]["a"]["panel"] = panel
        return out
    panel = ["blinds.ch02", "ambience.fire", {"block": "karaoke"}]
    assert RoomConfig(raw(panel), ads).panel("a") == ["blinds.ch02", {"block": "karaoke"}]
    got = validate(raw(panel), ads, warnings=True)
    assert [(i["level"], i["code"], i["path"]) for i in got] == [("warning", "panel_target_missing", "/modes/a/panel/1")]
    for bad in ("blinds.ch02", [3], [{"blok": "x"}], [""], {"block": "karaoke"}):
        assert [i["code"] for i in validate(raw(bad), ads)] == ["bad_panel"], bad


def test_a_scene_shows_its_own_picture_when_it_has_one():
    lib = build_library(catalog(), {"log_fire": "/api/v1/thumb/log_fire.png?v=1",
                                    "preset:log-fire-stove": "/api/v1/thumb/log-fire-stove.png?v=2"})
    thumbs = {s["name"]: s["thumb"] for s in lib["scenes"]}
    assert thumbs["log-fire"].endswith("log_fire.png?v=1") and thumbs["log-fire-stove"].endswith("log-fire-stove.png?v=2")
