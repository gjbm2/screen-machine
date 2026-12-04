"""brightness.screens / brightness.lamps: pushed to the screens and the Hue stream, kept across a restart."""
import asyncio
from types import SimpleNamespace

from room_service.adapters.room import BrightnessAdapter


class Ctl:
    def __init__(self):
        self.levels = []

    def set_level(self, v):
        self.levels.append(v)


def test_apply_pushes_and_persists(tmp_path):
    north, south = Ctl(), Ctl()
    hue = SimpleNamespace(level=1.0, patch=SimpleNamespace(hue={}))
    a = BrightnessAdapter({"north": north, "south": south}, hue, tmp_path)
    a.restore()
    assert north.levels == [] and hue.level == 1.0          # nothing saved: nothing sent
    out = asyncio.run(a.apply({"screens": a.normalize("screens", 60), "lamps": 35}))
    assert out.status == "ok" and north.levels == [0.6] and south.levels == [0.6] and hue.level == 0.35
    assert asyncio.run(a.read(["screens", "lamps"]))["lamps"].value == 35
    b = BrightnessAdapter({"north": Ctl()}, SimpleNamespace(level=1.0), tmp_path)
    b.restore()
    assert b.values == {"screens": 60, "lamps": 35} and b.c["north"].levels == [0.6] and b.hue.level == 0.35


def test_lamps_under_show_streamer_say_so(tmp_path):
    hue = SimpleNamespace(level=1.0, patch=SimpleNamespace(hue={"streamer": "show"}))
    out = asyncio.run(BrightnessAdapter({}, hue, tmp_path).apply({"lamps": 40}))
    assert out.members["lamps"].status == "unconfirmed"


def test_hue_output_scales_brightness():
    from room_service.hue.output import HueOutput
    sent = []
    o = HueOutput.__new__(HueOutput)
    dev = SimpleNamespace(id="hue.ne", extra={"light": "L"})
    o.patch = SimpleNamespace(hue={"gamma": 1.0}, of_kind=lambda k: [dev],
                              decode=lambda dmx: ({"hue.ne": {"rgb": [1.0, 1.0, 1.0]}}, None))
    o.rx = SimpleNamespace(dmx=b"")
    o.channels, o.wanted = {"L": 3}, {"hue.ne"}
    o.streamer = SimpleNamespace(send_colors=sent.append)
    o._last_sent, o._last_send_t, o.frames = None, 0.0, 0
    o.level, o._lv, o._lv_t = 0.5, 0.5, None
    o._fades, o._sent_dev = {}, {}
    o._send()
    assert sent[-1][0][3] == round(0xFFFF * 0.5)


def test_director_rows_from_show_yaml_and_kept(tmp_path):
    from room_service.adapters.room import DirectorAdapter
    show = tmp_path / "show.yaml"
    show.write_text("lights:\n  appliances:\n    ball: {label: Glitterball, controls: {}}\n")
    scenes = tmp_path / "ls.yaml"
    scenes.write_text("scenes:\n  a: {tags: {modes: [disco], moods: [calm]}}\n")
    a = DirectorAdapter(tmp_path, show, scenes)
    assert a.members == ["light_scenes", "ball"] and a.values == {"light_scenes": {"scene_tags": []}, "ball": False}
    assert {"tag": "disco", "facet": "modes", "count": 1} in a.value_schema("light_scenes")["properties"][
        "scene_tags"]["x-ui"]["tags"]
    v = a.normalize("light_scenes", {"scene_tags": ["modes:disco"]})
    assert asyncio.run(a.apply({"light_scenes": v, "ball": a.normalize("ball", True)})).status == "ok"
    b = DirectorAdapter(tmp_path, show, scenes)
    b.restore()
    assert b.values == {"light_scenes": {"scene_tags": ["modes:disco"]}, "ball": True}
    assert a.normalize("light_scenes", {}) == a.normalize("light_scenes", None) == {"scene_tags": []}
    assert a.words("light_scenes", {"scene_tags": []}) == "Any light scene" and a.words("ball", False) == "Left to the room"


def test_screens_follow_the_room_light_smoothed(tmp_path):
    from room_service.adapters.room import BrightnessAdapter
    north = Ctl()
    room = {"north": 0.02}
    mask = SimpleNamespace(room_brightness=lambda sid: room.get(sid))
    a = BrightnessAdapter({"north": north}, None, tmp_path, mask)
    v = a.normalize("screens", {"follow": "sensor", "min": 20, "max": 100})
    assert v == {"follow": "sensor", "min": 20, "max": 100, "smooth_s": 10.0}
    assert a.words("screens", v).startswith("Follows")
    asyncio.run(a.apply({"screens": v}))                  # no loop left running: steps by hand
    a.follow_step(0.0)
    assert north.levels == [0.216]                        # 20 + 80 x 0.02 %: the first reading as it is
    room["north"] = 1.0                                   # the lights come on: ~10 s
    for t in range(1, 6):
        a.follow_step(float(t))
    assert 0.216 < north.levels[-1] < 0.6                 # 5 s in: on its way
    for t in range(6, 60):
        a.follow_step(float(t))
    assert north.levels[-1] > 0.98
    room["north"] = 0.0
    for t in range(60, 70):
        a.follow_step(float(t))
    assert north.levels[-1] < 0.6
    asyncio.run(a.apply({"screens": a.normalize("screens", 55)}))
    assert north.levels[-1] == 0.55 and a.follow_now == {}
    assert a.normalize("screens", {"follow": "sensor", "smooth_s": 30})["smooth_s"] == 30.0


def test_art_brightness_takes_a_level_and_lets_it_go(tmp_path):
    """sensor_mask.main: a number is the art's brightness in %, held; a word after it lets it go; kept over a restart."""
    import json

    from room_service.adapters.room import SensorMaskAdapter

    class Mask:
        def __init__(self):
            self.suspended_scopes, self.fixed, self.pushed = set(), {}, {}

        suspended = property(lambda self: "main" in self.suspended_scopes)

        def set_suspended(self, on, scope="main"):
            (self.suspended_scopes.add if on else self.suspended_scopes.discard)(scope)

        def set_fixed(self, level, scope="main", relative=False):
            self.fixed.pop(scope, None) if level is None else self.fixed.__setitem__(scope, (relative, level))

    m = Mask()
    a = SensorMaskAdapter(m, tmp_path)
    assert a.normalize("main", 7.2) == 7 and a.normalize("main", "follow") == "follow" and a.words("main", 7) == "7%"
    assert a.normalize("main", {"uplift": 50.4}) == {"uplift": 50}
    assert a.words("main", {"uplift": 50}) == "50% brighter than it was" and a.words("main", "suspended") == "Stays as it was"
    for bad in (101, -1, True, "bright", {"uplift": 301}, {"uplift": 50, "x": 1}):
        try:
            a.normalize("main", bad)
            raise AssertionError(bad)
        except ValueError:
            pass
    assert asyncio.run(a.apply({"main": 7})).status == "ok"
    assert m.fixed == {"main": (False, 0.07)} and m.suspended and asyncio.run(a.read(["main"]))["main"].value == 7
    assert json.loads((tmp_path / "sensor_mask.json").read_text())["fixed"] == {"main": 7}
    m2 = Mask()
    b = SensorMaskAdapter(m2, tmp_path)
    b.restore()                                              # a restart keeps the level
    assert m2.fixed == {"main": (False, 0.07)} and m2.suspended and asyncio.run(b.read(["main"]))["main"].value == 7
    asyncio.run(b.apply({"main": {"uplift": 50}}))           # relative: the held value, half as bright again
    assert m2.fixed == {"main": (True, 1.5)} and m2.suspended
    assert asyncio.run(b.read(["main"]))["main"].value == {"uplift": 50}
    assert json.loads((tmp_path / "sensor_mask.json").read_text())["fixed"] == {"main": {"uplift": 50}}
    asyncio.run(b.apply({"main": "suspended"}))              # a word lets the level go; the hold stays
    assert m2.fixed == {} and m2.suspended and asyncio.run(b.read(["main"]))["main"].value == "suspended"
    assert "fixed" not in json.loads((tmp_path / "sensor_mask.json").read_text())
    asyncio.run(b.apply({"main": "follow"}))
    assert not m2.suspended and asyncio.run(b.read(["main"]))["main"].value == "follow"
