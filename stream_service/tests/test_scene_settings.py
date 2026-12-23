"""A scene's own settings (scene_settings.py, presets.py, sessions.py, library.py): what a preset's `settings` resolves
to, that they stay that scene's, presses, what a held scene keeps.  Fake engine, no GPU.

1. Every held scene (auto false, a modes word) serves settings: its own, in order, else the plug-in's basic params.
2. A setting is the plug-in's param patched (never its type, a range only inwards) or a new one for that scene alone.
3. A bad entry is left out and reported; the preset stays.
4. A button is one press: it reaches the scene once and is in no spec, at set-up or after.
5. A scene that recovers comes back as it is set now; a held screen keeps its scene and its settings in a room.
"""
from __future__ import annotations

import asyncio
import dataclasses
import json
from types import SimpleNamespace

import pytest

from stream_service import library, rooms
from stream_service.library import Library
from stream_service.plugins import default_registry
from stream_service.plugins.base import ParamError, Source
from stream_service.plugins._lib.params import button, enum, num
from stream_service.presets import Presets
from stream_service.renderer import UpdateParams
from stream_service.scene_settings import basics, resolve, scene_props
from stream_service.server import MANAGER, PRESETS

from .test_cue import AUTO, cue, live
from .test_fx_api import client  # noqa: F401 (fixture)
from .test_presets import REPO_CONFIG
from .test_rooms import scene_cmds, settle
from .test_sessions import AUTH, make_ready, create

PROPS = {"size": num(0.0, 1.0, 0.5, "Size", basic=True), "style": enum(["a", "b"], "a", "Style", basic=True, hidden=True),
         "time": enum(["set", "auto"], "set", "Time"), "n": num(1, 9, 3, "Count", integer=True, basic=True),
         "log": button("Put a log on"), "on": {"type": "boolean", "default": False, "x-ui": {"label": "On"}}}
BASE = {"size": 0.4, "style": "b", "time": "set", "n": 3, "log": False, "on": False}
FIRES = {"log-fire", "log-fire-great-hall", "log-fire-victorian", "log-fire-palace", "log-fire-bonfire"}
OFF = {**AUTO, "enabled": False}


# -- the resolver ------------------------------------------------------------------------------------------------------
def test_a_param_as_it_is_and_patched():
    got, errs = resolve(PROPS, BASE, {"n": {}, "size": {"label": "Fire size", "max": 0.8, "ends": ["Low", "High"],
                                                       "unit": "m", "step": 0.1}, "log": None})
    assert not errs and list(got) == ["n", "size", "log"]                        # the order given
    assert got["size"] == {"type": "number", "minimum": 0.0, "maximum": 0.8, "default": 0.4,
                           "x-ui": {"label": "Fire size", "unit": "m", "ends": ["Low", "High"], "step": 0.1,
                                    "widget": "slider"}}
    assert got["log"] == {"type": "boolean", "default": False, "x-ui": {"label": "Put a log on", "widget": "button"}}
    assert PROPS["size"]["maximum"] == 1.0 and PROPS["size"]["x-ui"]["label"] == "Size"      # the plug-in's own stays


def test_new_settings_by_what_they_say():
    got, errs = resolve(PROPS, BASE, {
        "squid_visits": {"min": 0, "max": 10, "default": 2, "unit": "/h"},
        "light": {"choices": ["day", "night"], "labels": {"day": "Daylight"}},
        "bubbles": {"default": True, "labels": {True: "Many", False: "None"}},
        "feed": {"label": "Feed them", "widget": "button"}}, own={"light": "night"})
    assert not errs
    assert got["squid_visits"] == {"type": "number", "minimum": 0, "maximum": 10, "default": 2,
                                   "x-ui": {"label": "Squid visits", "unit": "/h", "widget": "slider"}}
    assert got["light"]["type"] == "string" and got["light"]["enum"] == ["day", "night"]
    assert got["light"]["default"] == "night"                                    # the preset's own param value
    assert got["bubbles"]["type"] == "boolean" and got["bubbles"]["x-ui"]["labels"] == {"true": "Many", "false": "None"}
    assert got["feed"]["type"] == "boolean" and got["feed"]["default"] is False
    json.dumps(got)


def test_when_and_switch_and_yamls_on_off_keys():
    got, errs = resolve(PROPS, BASE, {"size": {"when": {"time": "set"}}, "time": {"switch": {True: "auto", False: "set"}}})
    assert not errs and got["size"]["x-ui"]["when"] == {"time": "set"}
    assert got["time"]["x-ui"]["switch"] == {"on": "auto", "off": "set"}


@pytest.mark.parametrize("name,entry", [
    ("size", {"max": 2.0}), ("size", {"min": 0.6}), ("size", {"min": 0.3, "max": 0.3}), ("size", {"choices": ["a"]}),
    ("size", {"default": 0.1}), ("size", {"colour": 1}), ("size", {"label": 3}), ("size", {"step": 0}),
    ("size", {"ends": ["one"]}), ("size", {"widget": "button"}), ("size", {"when": {"size": 0.4}}),
    ("size", {"when": {"gone": 1}}), ("size", {"when": {"time": "noon"}}), ("size", {"when": {"log": True}}),
    ("size", 3), ("log", {"widget": "switch"}), ("time", {"min": 0}), ("time", {"labels": {"noon": "Noon"}}),
    ("time", {"switch": {"on": "auto"}}), ("time", {"switch": {"on": "auto", "off": "auto"}}),
    ("time", {"switch": {"on": "auto", "off": "noon"}}), ("new", {}), ("new", {"min": 0}), ("new", {"min": 0, "max": 1}),
    ("new", {"min": 0, "max": 1, "default": 2}), ("new", {"min": 1, "max": 0, "default": 0}),
    ("new", {"choices": []}), ("new", {"choices": [True, False]}), ("new", {"choices": ["a"], "default": "b"}),
    ("new", {"choices": ["a"], "min": 0, "max": 1}), ("new", {"min": 0, "max": float("nan"), "default": 0}),
    ("bad name", {"default": True}), (3, {"default": True}),
])
def test_a_bad_entry_is_left_out_and_said(name, entry):
    got, errs = resolve(PROPS, BASE, {name: entry, "time": {}, "log": {}} if name not in ("time", "log")
                        else {name: entry, "n": {}})
    assert name not in got and len(errs) == 1 and f"setting {name}" in errs[0]
    assert set(got) == ({"time", "log"} if name not in ("time", "log") else {"n"})


def test_a_when_goes_with_the_setting_it_names():
    got, errs = resolve(PROPS, BASE, {"size": {"when": {"n": 3}}, "n": {"when": {"time": "set"}}, "time": {"min": 0}})
    assert got == {} and len(errs) == 3
    assert resolve(PROPS, BASE, ["size"])[1] == ["settings must be a mapping of name -> entry"]


def test_basics_skip_what_is_hidden():
    assert list(basics(PROPS)) == ["size", "n"]
    assert scene_props(PROPS, {}) is PROPS


# -- presets -----------------------------------------------------------------------------------------------------------
class Tank(Source):
    """A plug-in that knows nothing of its scenes' own settings."""
    name = "tank_test"
    label = "Tank"
    params = {"size": num(0.0, 1.0, 0.5, "Size", basic=True), "hue": num(0.0, 1.0, 0.1, "Hue"),
              "exhibit": enum(["reef", "deep"], "reef", "Exhibit", hidden=True), "feed": button("Feed")}


SCENES = """
reef:
  label: Reef
  source: tank_test
  params: {size: 0.3, squid: 4, feed: true}
  settings:
    squid: {label: Giant squid, min: 0, max: 10, default: 2}
    size: {max: 0.6}
    feed: {}
    drum: {widget: button}
    broken: {min: 3}
  tags: {auto: false, modes: [aquarium]}
deep:
  source: tank_test
  params: {exhibit: deep, size: 0.9}
  tags: {auto: false, modes: [aquarium]}
music:
  source: tank_test
  params: {broken: 1}
  settings: {broken: {min: 3}}
nonsense:
  source: tank_test
  settings: 7
"""


@pytest.fixture
def tank(tmp_path):
    reg = default_registry()
    reg.sources["tank_test"] = Tank
    (tmp_path / "scenes.yaml").write_text(SCENES)
    try:
        yield Presets(tmp_path, reg, plugin_presets=False)
    finally:
        reg.sources.pop("tank_test", None)


def test_the_catalogue_serves_every_held_scenes_settings(tank):
    sc = tank.catalog()["scenes"]
    assert set(sc) == {"reef", "deep", "music", "nonsense"}                      # a bad entry never costs the preset
    assert list(sc["reef"]["settings"]) == ["squid", "size", "feed", "drum"]
    assert sc["reef"]["settings"]["squid"]["default"] == 4 and sc["reef"]["settings"]["size"]["default"] == 0.3
    assert list(sc["deep"]["settings"]) == ["size"] and sc["deep"]["settings"]["size"]["default"] == 0.9   # basics
    assert sc["music"]["settings"] == {} and "settings" not in sc["nonsense"]
    errs = [e for e in tank.catalog_errors() if "setting" in e]
    assert len(errs) == 3 and "scene preset reef: setting broken" in errs[0]


def test_a_scenes_own_settings_are_its_alone(tank):
    s = tank.resolve_scene("reef")
    assert s.params["squid"] == 4 and s.params["feed"] is False and s.params["drum"] is False   # never lit with a press
    s = tank.resolve_scene({"preset": "reef", "params": {"squid": 99, "size": 0.9, "drum": True}})
    assert s.params["squid"] == 10 and s.params["size"] == 0.6 and s.params["drum"] is False    # its own range
    assert tank.resolve_scene({"preset": "deep", "params": {"size": 0.95}}).params["size"] == 0.95
    for spec in ({"preset": "deep", "params": {"squid": 1}}, {"source": "tank_test", "params": {"squid": 1}}):
        with pytest.raises(ParamError) as e:
            tank.resolve_scene(spec)
        assert e.value.code == "unknown_param"
    with pytest.raises(ParamError):
        tank.resolve_scene({"preset": "reef", "params": {"squid": "lots"}})
    assert tank.scene_restore(s)[0]["squid"] == 4                                # PATCH {squid: null}
    src = Tank()                                                                 # a plug-in that never heard of it
    src.setup(None, s.params)
    src.update({**s.params, "squid": 7})
    assert src.step_params(0.1)["squid"] == 7


def test_the_shipped_fires():
    p = Presets(REPO_CONFIG, default_registry())
    held = {n: e for n, e in p.scenes.items() if "fireside" in ((e.get("tags") or {}).get("modes") or ())
            and e["tags"].get("auto") is False}
    assert set(held) >= FIRES
    for n, e in ((n, held[n]) for n in sorted(FIRES)):
        want = ["fire_size", "draught", "crackle", "add_log"] if n == "log-fire-bonfire" else \
            ["fire_size", "crackle", "add_log"]
        assert list(e["settings"]) == want
        assert e["settings"]["add_log"]["x-ui"]["widget"] == "button"
    assert p.scenes["log-fire-bonfire"]["settings"]["draught"]["x-ui"]["label"] == "Wind"
    cls = default_registry().source("log_fire")
    assert cls.param_props()["style"]["x-ui"]["hidden"] is True
    assert not [e for e in p.catalog_errors() if "log-fire" in e]


# -- sessions ----------------------------------------------------------------------------------------------------------
def patch(client, sid, **b):
    return client.patch(f"/api/sessions/{sid}", json=b, headers=AUTH)


def updates(eng):
    return [c for c in eng.cmds if isinstance(c, UpdateParams)]


@pytest.fixture
def fires(client):
    """The five fires' presets on a cheap stand-in plug-in (the fake engine sets nothing up)."""
    pre = client.app[PRESETS]
    old = pre.scenes
    ui = pre.scenes["log-fire"]["settings"]
    pre.scenes = {**old, "reef": {**old["log-fire"], "label": "Reef", "settings": {
        **ui, "squid": {"type": "number", "minimum": 0, "maximum": 10, "default": 2, "x-ui": {"label": "Squid"}}}}}
    yield pre
    pre.scenes = old


async def test_a_press_is_sent_once_and_kept_nowhere(client, fires):
    sid, s, eng = await live(client, scene="log-fire", auto=OFF)
    assert (await patch(client, sid, params={"add_log": True})).status == 200
    up = updates(eng)
    assert len(up) == 1 and up[0].params["add_log"] is True
    assert s.scene_spec.params["add_log"] is False and s.current_spec.params["add_log"] is False
    assert (await patch(client, sid, params={"add_log": False})).status == 200   # the settings page's second half
    assert (await patch(client, sid, params={"fire_size": 0.8})).status == 200
    assert [u.params["add_log"] for u in updates(eng)] == [True, False, False]


async def test_a_params_patch_is_what_the_scene_recovers_with(client, fires):
    sid, s, eng = await live(client, scene="reef", auto=OFF)
    fx = s.current_spec.effects
    assert (await patch(client, sid, params={"fire_size": 0.9, "squid": 7})).status == 200
    assert s.current_spec.params["fire_size"] == 0.9 and s.current_spec.effects == fx
    await s._recover({"name": "log_fire", "detail": "test"})
    assert s.current_name == "reef" and s.current_spec.params["fire_size"] == 0.9
    assert s.current_spec.params["squid"] == 7
    r = await patch(client, sid, params={"nope": 1})
    assert r.status == 400


async def test_a_patch_while_a_cue_waits_leaves_the_scene_on_screen_alone(client, fires):
    sid, s, eng = await live(client, scene="log-fire", auto=OFF)
    await cue(client, sid, to="log-fire-palace")
    await cue(client, sid, to="log-fire-victorian")
    await cue(client, sid, to="log-fire-bonfire")                                # waits for a free slot
    assert s.pending["scene"] == "log-fire-bonfire" and s.current_name == "log-fire-victorian"
    before = s.current_spec
    await patch(client, sid, params={"fire_size": 0.9})
    assert s.current_spec is before and s.scene_spec.params["fire_size"] == 0.9


async def test_no_press_at_set_up(client, fires):
    res, s = await create(client, scene={"preset": "log-fire", "params": {"add_log": True}}, auto=OFF)
    assert s.scene_spec.params["add_log"] is False
    await make_ready(s)
    await patch(client, res["session"], params={"add_log": True, "fire_size": 0.7})      # holding: the scene is rebuilt
    assert s.scene_spec.params["add_log"] is False and s.scene_spec.params["fire_size"] == 0.7
    assert s.pending_scene.easer is None or s.pending_scene.easer.target["add_log"] is False


# -- a held room -------------------------------------------------------------------------------------------------------
async def two(client, a_scene, b_scene, auto):
    sa, a, ea = await live(client, screen="north-screen", room="r1", scene=a_scene, auto=auto)
    sb, b, eb = await live(client, screen="south-screen", room="r1", scene=b_scene, auto=auto)
    return (sa, a, ea), (sb, b, eb)


async def test_a_held_screen_keeps_its_scene_in_a_room(client, fires):
    (sa, a, ea), (sb, b, eb) = await two(client, "log-fire", "log-fire-bonfire", OFF)
    now = asyncio.get_running_loop().time()
    a.tick(now), b.tick(now)
    await settle(a, b)
    assert b.following() is a and b.current_name == "log-fire-bonfire" and not scene_cmds(eb)    # no catching up
    await a._recover({"name": "log_fire", "detail": "test"})                                    # the leader's own fire
    await settle(a, b)
    assert len(scene_cmds(ea)) == 1 and b.current_name == "log-fire-bonfire" and not scene_cmds(eb)


async def test_next_still_moves_a_held_room(client):
    (sa, a, ea), (sb, b, eb) = await two(client, "fractal-zoom", "fractal-zoom", OFF)
    assert (await cue(client, sa, to="auto")).status == 202
    await settle(a, b)
    assert a.current_name != "fractal-zoom" and b.current_name == a.current_name


async def test_a_follower_catches_up_while_the_director_is_on(client):
    (sa, a, ea), (sb, b, eb) = await two(client, "fractal-zoom", "warp-cells", AUTO)
    now = asyncio.get_running_loop().time()
    a.tick(now), b.tick(now)
    await settle(a, b)
    assert b.current_name == a.current_name


async def test_a_held_leaders_settings_come_with_its_scene(client, fires):
    sid, s, eng = await live(client, screen="north-screen", room="r1", scene="reef", auto=OFF)
    await patch(client, sid, params={"fire_size": 0.9, "squid": 7, "embers": 0.1})
    assert rooms.room_body(s.current_spec) == {"preset": "reef"}
    got = rooms.room_body(s.current_spec, fires)
    assert got["preset"] == "reef" and got["params"]["fire_size"] == 0.9 and got["params"]["squid"] == 7
    assert "render_scale" not in got["params"] and "embers" not in got["params"]
    mgr = client.app[MANAGER]
    p = {"screen": "south-screen", "gpu": 0, "profile": s.profile}
    first = mgr.first_scene(p, {}, s)                                            # a screen joining on "auto"
    assert first.preset == "reef" and first.params["fire_size"] == 0.9 and first.params["squid"] == 7


# -- the fire ----------------------------------------------------------------------------------------------------------
def fire():
    from stream_service.plugins.sources.log_fire import LogFire
    f = LogFire()
    Source.setup(f, None, LogFire.defaults())
    f.add_req = False
    return f


def test_one_true_is_one_press_and_the_easer_never_holds_it():
    f = fire()
    f.update({**f.defaults(), "add_log": True})
    assert f.add_req and f.easer.target["add_log"] is False and f.step_params(0.1)["add_log"] is False
    f.add_req = False                                                            # (a log went on)
    f.update({**f.defaults(), "fire_size": 0.8})
    f.update({**f.defaults(), "add_log": False})
    assert not f.add_req
    f.update({**f.defaults(), "add_log": True})
    assert f.add_req


def rel(size):
    return (0.45 + 0.75 * size) / 0.825


def test_the_governors_level_moves_with_fire_size():
    f = fire()
    assert rel(0.5) == 1.0                                                       # the default is exactly the measure
    f.size_rel = f.gov_size = rel(0.5)
    f.gov_f, f.gov_ref, f.gov_sum, f.gov_n = 0.311, 0.297, 7.77, 25
    f._gov_resize()
    assert (f.gov_f, f.gov_ref, f.gov_sum) == (0.311, 0.297, 7.77)               # not moved: nothing is touched
    f.size_rel = rel(1.0)
    f._gov_resize()
    assert f.gov_ref == pytest.approx(0.297 * rel(1.0)) and f.gov_f / f.gov_ref == pytest.approx(0.311 / 0.297)
    for s in (0.8, 0.3, 0.0, 0.5):                                               # (it eases there in many steps)
        f.size_rel = rel(s)
        f._gov_resize()
    assert f.gov_ref == pytest.approx(0.297) and f.gov_f == pytest.approx(0.311) and f.gov_n == 25


def test_the_level_learnt_does_not_depend_on_when_size_moved():
    """Flames in step with the size, moved half way through learning: the same level as had it been so throughout."""
    def learn(sizes, end):
        f = fire()
        f.size_rel = f.gov_size = rel(sizes[0])
        f.gov_f, f.gov_ref, f.gov_sum, f.gov_n = 0.3, None, 0.0, 0
        for s in sizes:
            f.size_rel = rel(s)
            f._gov_resize()
            f.gov_sum, f.gov_n = f.gov_sum + 0.3 * f.size_rel, f.gov_n + 1
        f.size_rel = rel(end)
        f._gov_resize()
        return f.gov_sum / f.gov_n
    assert learn([0.5] * 10 + [1.0] * 10, 1.0) == pytest.approx(0.3 * rel(1.0)) == pytest.approx(learn([1.0] * 20, 1.0))


# -- a picture per held scene -------------------------------------------------------------------------------------------
def sheet(name, colour):
    from PIL import Image
    d = library.FXTEST_OUT / name
    d.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (480, 270), colour).save(d / "sheet.png")


def test_a_held_scenes_own_picture_else_its_plug_ins():
    pre = Presets(REPO_CONFIG, default_registry())
    lib = Library(pre.registry, pre, SimpleNamespace())
    sheet("log_fire", (200, 0, 0))
    assert lib.thumb("log-fire-bonfire") == lib.thumb("log_fire") is not None
    sheet("log-fire-bonfire", (0, 0, 200))
    assert lib.thumb("log-fire-bonfire") != lib.thumb("log_fire") == lib.thumb("log-fire-palace")
    assert lib.thumb("fractal-zoom") is None                                     # not held: by plug-in, as ever
    item = next(i for i in lib.index()["items"] if i["key"] == "scene/log_fire")
    thumbs = {p["name"]: p["thumb"] for p in item["presets"]}
    assert set(thumbs) >= FIRES and thumbs["log-fire-bonfire"].startswith("/dev/thumb/log-fire-bonfire.png")
    assert thumbs["log-fire-palace"] == item["thumb"] and item["thumb"].startswith("/dev/thumb/log_fire.png")


def test_make_thumbs_takes_preset_names():
    from stream_service.tools.make_thumbs import named_presets
    got = named_presets(Presets(REPO_CONFIG, default_registry()), ["log-fire-bonfire", "log_fire", "nope"])
    assert [(k, n) for k, n, _ in got] == [("preset", "log-fire-bonfire")]
    assert got[0][2].params["style"] == "bonfire" and dataclasses.is_dataclass(got[0][2])
