"""What the service tells an engine, and tells it again after the link breaks."""
import asyncio
import dataclasses
import json
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np

import pytest

from aquarium.service import __main__ as M
from aquarium.service import config, engine as E, supervisor as S, views
from aquarium.service import protocol as P
from aquarium.service.__main__ import Service
from aquarium.service.hub import Viewer


class Engine:
    """A control link that answers yes, and remembers."""

    def __init__(self, during=None, built=None):
        self.asked, self.during, self.built = [], during, built or {}

    async def request(self, op, timeout=10.0, **fields):
        if op == "get":
            path = fields["path"]
            return {"ok": True, "value": self.built[path]} if path in self.built else {"ok": False, "error": "unknown op"}
        self.asked.append((op, fields.get("path"), fields.get("value")))
        await asyncio.sleep(0)
        if self.during:
            during, self.during = self.during, None
            during()
        return {"ok": True}


def service():
    return Service(config.parse(["--port", "1", "--link-port", "1", "--engine", "fake"]))


def test_a_setting_changed_while_the_engine_is_set_up_still_reaches_it():
    async def go():
        svc = service()
        svc.sets = {"exposure.bias": (1.0, 0.0)}
        svc.engines[0].link.control = e = Engine(lambda: svc.sets.update({"exposure.bias": (2.0, 0.0), "fog.g": (0.5, 0.0)}))
        await svc.engines[0]._set_up()
        assert svc.engines[0].set_up and ("set", "exposure.bias", 2.0) in e.asked and ("set", "fog.g", 0.5) in e.asked
    asyncio.run(go())


def test_a_new_link_is_told_everything_again():
    async def go():
        svc = service()
        svc.sets = {"fog.g": (0.5, 0.0)}
        svc.engines[0].link.control = Engine()
        await svc.engines[0]._set_up()
        svc.engines[0].open = {"vj"}
        svc.engines[0].link.control = None
        svc.engines[0].control_down()
        assert not svc.engines[0].set_up and not svc.engines[0].open
        svc.engines[0].link.control = e = Engine()
        await svc.engines[0]._set_up()
        assert svc.engines[0].set_up and [a[:2] for a in e.asked if a[0] != "cvar"] == [("species", None), ("set", "fog.g"), ("set", "sun.dir")]
        assert ("cvar", None, "2") in e.asked
    asyncio.run(go())


def test_a_link_that_breaks_during_set_up_leaves_it_to_the_next():
    async def go():
        svc = service()

        def swap():
            svc.engines[0].link.control = Engine()
        svc.engines[0].link.control = Engine(swap)
        await svc.engines[0]._set_up()
        assert not svc.engines[0].set_up
    asyncio.run(go())


def test_the_day_reaches_the_engine_in_proportion_to_its_level(monkeypatch):
    async def go():
        svc, clock = service(), [100.0]
        me = Viewer("reef")
        monkeypatch.setattr("aquarium.service.__main__.time.monotonic", lambda: clock[0])
        level = {**svc.day.spec["built"], "sun.intensity": 40.0, "sky.intensity": 2.0}

        async def seconds(n):
            for _ in range(4 * n):
                clock[0] += 0.25
                svc._follow_day()
                await asyncio.sleep(0)
            await asyncio.gather(*svc.tasks)
        svc.engines[0].link.run, svc.engines[0].link.control = "one", (e := Engine(built=level))
        await svc.engines[0]._set_up()
        await seconds(5)
        assert [a[1] for a in e.asked if a[0] == "set"] == ["sun.dir"]        # noon: the rest of the picture is left alone
        svc._viewer_says(None, me, '{"op": "params", "daylight": 0.0}')
        await seconds(12)
        told = {p: v for op, p, v in e.asked if op == "set"}
        assert told["sun.intensity"] == round(40.0 * svc.day.spec["keys"][0]["sun"], 4) and told["sky.intensity"] == round(2.0 * svc.day.spec["keys"][0]["sky"], 4)
        assert len([a for a in e.asked if a[0] == "set"]) <= 9 * 4 and svc.status()["day"]["night"] == 1

        svc.sets["fog.g"] = (0.5, 0.0)
        svc.engines[0].control_down()                                      # the same engine calls again: its level is no longer as built
        svc.engines[0].link.control = e = Engine(built={p: 0 for p in level})
        await svc.engines[0]._set_up()
        assert ("set", "sky.intensity", told["sky.intensity"]) in e.asked and svc.day.built == level

        svc.engines[0].control_down()                                      # another engine, its sky twice as bright, still at night
        svc.engines[0].link.run, svc.engines[0].link.control = "two", (e := Engine(built={**level, "sky.intensity": 4.0}))
        await svc.engines[0]._set_up()
        assert ("set", "sky.intensity", 2 * told["sky.intensity"]) in e.asked and ("set", "fog.g", 0.5) in e.asked
        svc._viewer_says(None, me, '{"op": "params", "daylight": "auto"}')
        assert svc.day.follows == "auto"
        svc._viewer_says(None, me, '{"op": "params", "daylight": "late"}')
        assert svc.day.follows == "auto"
    asyncio.run(go())


def test_the_breeze_reaches_the_sea_and_the_water_below():
    async def go():
        svc = service()
        svc.engines[0].link.control = e = Engine()
        svc.world = SimpleNamespace(species=lambda: [], swell=1.0, night=svc.day.night, set_swell=lambda v: setattr(svc.world, "swell", v))
        svc.follow = lambda: None                               # nobody watches: it would end this world
        await svc.engines[0]._set_up()
        svc._viewer_says(None, Viewer("reef"), '{"op": "params", "breeze": 1.0}')
        svc.breeze.step(0.0, at_once=True)                      # as if a minute had gone
        svc.breeze.sent = {}
        svc._follow_breeze()
        await asyncio.gather(*svc.tasks)
        assert svc.world.swell == 1.6
        assert ("cvar", None, "11.0") in e.asked                # sm.Sea.Wind
    asyncio.run(go())


def test_where_the_viewer_stands_moves_the_open_views_and_nothing_else():
    async def go():
        svc = service()
        screen = next(iter(svc.windows()))
        svc.engines[0].link.control = Engine()
        svc.world = SimpleNamespace(species=lambda: [], swell=1.0, night=svc.day.night, set_swell=lambda v: None, status=lambda: {})
        svc._world_wanted = lambda want: None
        await svc.engines[0]._set_up()
        svc.hub.join(screen, svc.exhibit.name, 1.0)
        told = []

        async def ask(op, **f):
            told.append((op, f.get("eye"), f.get("ll")))
            return True
        svc.engines[0]._ask = ask

        async def after(msg):
            told.clear()
            svc._viewer_says(None, Viewer(svc.exhibit.name), json.dumps({"op": "params", **msg}))
            svc.follow()
            await asyncio.gather(*svc.tasks)
            return [t for t in told if t[0].startswith("view_")]
        first = await after({})
        assert [t[0] for t in first] == ["view_open"] and svc.status()["viewpoint"] == svc.opts.eye_strength
        front, room = await after({"viewpoint": 0.0}), await after({"viewpoint": 1.0})
        assert [t[0] for t in front + room] == ["view_open", "view_open"]       # never closed: the video goes on
        want = [views.windows(strength=k, scale=svc.exhibit.scale, eye_back=svc.exhibit.eye_back, eye_drop=svc.exhibit.eye_drop)[screen] for k in (0.0, 1.0)]
        assert [front[0][1], room[0][1]] == [w["eye"] for w in want] and front[0][2] == room[0][2]
        assert await after({"viewpoint": 1.0}) == [] and await after({"viewpoint": "nan"}) == [] and await after({"viewpoint": None}) == []
        assert svc.viewpoint == 1.0
    asyncio.run(go())


def test_a_view_is_opened_in_hdr_only_when_its_viewer_says_so_and_goes_back():
    async def go():
        svc = service()
        screen = next(iter(svc.windows()))
        svc.engines[0].link.control = Engine()
        svc.world = SimpleNamespace(species=lambda: [], swell=1.0, night=svc.day.night, set_swell=lambda v: None, status=lambda: {})
        svc._world_wanted = lambda want: None
        await svc.engines[0]._set_up()
        view, viewer = svc.hub.join(screen, svc.exhibit.name, 1.0, real=True)
        told = []

        async def ask(op, **f):
            told.append((op, f))
            return True
        svc.engines[0]._ask = ask

        async def says(**msg):
            told.clear()
            if msg:
                svc._viewer_says(view, viewer, json.dumps(msg))
            svc.follow()
            await asyncio.gather(*svc.tasks)
            return [t for t in told if t[0].startswith("view_")]
        (op, sdr), = await says()
        assert op == "view_open" and not {"hdr", "gain"} & set(sdr)             # what the engine was always told
        assert await says(op="gain", at=0.5) == []                              # an SDR picture is dimmed by its viewer
        (op, hdr), = await says(op="hdr", on=True)
        assert op == "view_open" and hdr == {**sdr, "hdr": True, "gain": 0.5, "bitrate": 80_000_000}   # opened again, never closed
        assert await says(op="gain", at=0.25) == [("view_gain", {"view": view.index, "gain": 0.25})]
        assert await says(op="gain", at=0.25) == [] and await says(op="gain", at="nan") == [] and await says(op="hdr") == []
        text = {"x": 64, "y": 64, "w": 8, "h": 2, "serial": 3, "data": "eJw="}
        assert await says(op="panel", **text) == [("view_panel", {"view": view.index, **text})]      # the FPS badge, written over it by the engine
        assert await says(op="panel", x="a", data="b") == [] and await says() == []
        assert await says(op="panel") == [("view_panel", {"view": view.index})] and await says(op="panel") == []
        assert await says(op="hdr", on="yes") == [("view_open", sdr)]           # only a plain true is a yes
        assert await says() == []
        assert [f["bitrate"] for _, f in await says(op="hdr", on=True)] == [80_000_000]
        _, other = svc.hub.join(list(svc.windows())[1], svc.exhibit.name, 2.0, real=True)
        other.hdr = True
        assert {f["bitrate"] for _, f in await says()} == {40_000_000}          # two share it
        svc.opts.sent_hdr, w, h = (3840, 2160), sdr["w"], sdr["h"]              # encoded at the TV's size: nothing after the engine sharpens it
        assert svc.sent(w, h) == ({"sent_w": 3840, "sent_h": 2160} if (w, h) != (3840, 2160) else {}) and svc.sent(3840, 2160) == {}
        svc.opts.sent_hdr = None
        assert svc.sent(w, h) == {}
        svc.exhibit = dataclasses.replace(svc.exhibit, hdr=False)               # a scene with no light past white stays as it was
        assert ["hdr" in f for _, f in await says()] == [False, False] and await says() == []
    asyncio.run(go())


def test_a_slider_being_dragged_sends_few_views_and_the_last_value_wins():
    """Two seconds of 60 values a second, the service's own loop turning, an engine that takes 50 ms to show a new window."""
    async def go():
        svc = service()
        screen = next(iter(svc.windows()))
        svc.engines[0].link.control = Engine()
        svc.world = SimpleNamespace(species=lambda: [], swell=1.0, night=svc.day.night, set_swell=lambda v: None, set_night=lambda v: None)
        svc._world_wanted = lambda want: None
        await svc.engines[0]._set_up()
        svc.hub.join(screen, svc.exhibit.name, 1.0)
        svc.engines[0].sup.tick = lambda: None
        told, me, stop = [], Viewer(svc.exhibit.name), asyncio.Event()

        async def ask(op, **f):
            if op.startswith("view_"):
                told.append((op, f.get("eye")))
                await asyncio.sleep(0.05)
            return True
        svc.engines[0]._ask = ask
        loop, began = asyncio.create_task(svc.run(stop)), time.monotonic()
        for k in range(121):
            svc._viewer_says(None, me, json.dumps({"op": "params", "viewpoint": k / 120 * 0.9}))
            await asyncio.sleep(1 / 60)
        await asyncio.sleep(4 * M.TICK_S)
        n, took = len(told), time.monotonic() - began
        await asyncio.sleep(2 * M.TICK_S)
        stop.set()
        await loop
        assert {op for op, _ in told} == {"view_open"} and len(told) == n       # nothing closed, and quiet once the hand is still
        assert 3 <= n <= took / M.TICK_S + 2                      # four a second at most
        want = views.windows(strength=0.9, scale=svc.exhibit.scale, eye_back=svc.exhibit.eye_back, eye_drop=svc.exhibit.eye_drop)[screen]["eye"]
        assert told[-1][1] == want
        print(f"{n} views sent in {took:.1f} s")
    asyncio.run(go())


def test_every_aquarium_offers_where_you_stand_and_starts_as_its_record_says():
    import yaml
    presets = yaml.safe_load((Path(M.__file__).parents[2] / "stream_service/plugins/sources/aquarium.presets.yaml").read_text())
    for name, p in presets.items():
        e = config.EXHIBITS[p["params"]["exhibit"]]
        assert "viewpoint" in p["settings"], name
        assert p["params"].get("viewpoint", 0.5) == (0.5 if e.eye_strength is None else e.eye_strength), name


# ---------------------------------------------------------------- the switch between scenes

class World:
    """In place of the world's process."""
    made: list = []

    def __init__(self, scene_dir, seed, windows, night, epoch=1, settings=None, **scene):
        self.settings = dict(settings or {})
        self.windows, self.night, self.scene, self.stopped, self.epoch = windows, night, scene, False, epoch
        self.swell = 1.0
        World.made.append(self)

    def on_state(self, callback): self.callback = callback
    def start(self): ...
    def stop(self): self.stopped = True
    def set_night(self, night): self.night = night
    def set_swell(self, swell): self.swell = swell
    def setting(self, name, value): self.settings[name] = value
    def species(self): return []
    def roster(self): return self.epoch, []
    def status(self): return {}


class Rig:
    """The service with no engine, no world and a clock of its own. ``exit`` is the engine's process ending."""

    def __init__(self, monkeypatch):
        self.now = 1000.0
        monkeypatch.setattr(M.time, "monotonic", lambda: self.now)
        monkeypatch.setattr(M, "WorldRunner", World)
        monkeypatch.setitem(config.EXHIBITS, "jellies", config.Exhibit(
            "jellies", "/Game/Aquarium/Jellies", "the jellyfish", world="a:World", cast="a:Cast", events=("bloom",), eye_back=2.0, eye_drop=0.2))
        World.made = []
        self.svc = svc = service()
        svc.door.stranger_at = -1e9
        self.maps, self.calls = [], []
        svc.engines[0].sup.clock = svc.hub.clock = lambda: self.now
        rig = self

        class Proc:
            alive, pid, log_file = False, None, "x"
            def spawn(p):
                assert not p.alive, "a second engine"
                p.alive = True
                svc.engines[0]._command()
                rig.maps.append(svc.exhibit.name)
            def change(p):
                rig.calls.append("change")
                svc.engines[0]._swap()
            def quit(p): rig.calls.append("quit")
            def terminate(p): rig.calls.append("terminate")
            def kill(p): rig.calls.append("kill")
        svc.engines[0].proc = svc.engines[0].sup.proc = Proc()

    def join(self, screen, exhibit="reef", asked=0.0):
        view, v = self.svc.hub.join(screen, exhibit, asked)
        self.svc._choose()
        self.svc.engines[0].sup.set_viewers(self.svc.hub.viewers)
        self.svc.follow()
        return view, v

    def leave(self, who):
        self.svc.hub.leave(*who)
        self.svc.engines[0].sup.set_viewers(self.svc.hub.viewers)
        self.svc.follow()

    async def wait(self, s, video=False):
        for _ in range(round(s * 4)):
            self.now += 0.25
            self.svc._choose()
            if video:
                self.svc.engines[0].sup.video()
            self.svc.engines[0].sup.tick()
            self.svc._follow_day()
            self.svc.follow()
            await asyncio.sleep(0)

    def exit(self):
        self.svc.engines[0].proc.alive = False
        self.svc.engines[0]._exited("exit 0")

    def live(self):
        self.svc.engines[0].sup.engine_loaded()
        self.svc.engines[0].sup.video()
        assert self.svc.engines[0].sup.state == S.LIVE

    async def link(self, engine):
        """The engine's links are up (again): it is told everything, opens the views, and its picture comes."""
        svc = self.svc
        svc.engines[0].link.control = engine
        svc.engines[0].state_up()
        await svc.engines[0]._set_up()
        await asyncio.gather(*svc.tasks)
        if svc.engines[0].set_up:
            svc.engines[0].sup.video()
        return engine

    def unlink(self):
        self.svc.engines[0].link.control = None
        self.svc.engines[0].control_down()


def says(viewer):
    return [json.loads(x) for x in viewer.queue if isinstance(x, str)]


def run(monkeypatch, scenario):
    async def go():
        await scenario(Rig(monkeypatch))
    asyncio.run(go())


@pytest.mark.parametrize("at", [S.OFF, S.STARTING, S.LIVE, S.IDLE, S.FAILED, S.STOPPING])
def test_another_scene_is_asked_for_in_every_state(monkeypatch, at):
    async def go(r):
        svc = r.svc
        if at != S.OFF:
            old = r.join("a")
            assert r.maps == ["reef"]
            if at in (S.LIVE, S.IDLE, S.STOPPING):
                r.live()
            if at in (S.IDLE, S.STOPPING):
                r.leave(old)
            if at == S.STOPPING:
                await r.wait(svc.opts.idle_s + 0.5)
            if at == S.FAILED:                      # often enough for a long back-off
                for _ in range(4):
                    r.exit()
                    await r.wait(31)
                r.exit()
                assert svc.engines[0].sup.retry_at - r.now > 20
        assert svc.engines[0].sup.state == at
        r.maps.clear()
        r.join("b", "jellies", 5.0)
        await r.wait(2.5, video=at == S.LIVE)
        assert svc.exhibit.name == "jellies"
        if svc.engines[0].proc.alive and svc.engines[0].sup.state == S.STOPPING:
            assert r.maps == [] and svc.engines[0].leaving
            r.exit()
        assert svc.engines[0].sup.state == S.STARTING and r.maps == ["jellies"] and not svc.engines[0].leaving
        r.live()
        assert World.made[-1].scene == {"world": "a:World", "cast": "a:Cast", "events": ("bloom",)}
        await asyncio.gather(*svc.tasks)
        assert [w for w in World.made if not w.stopped] == [svc.world]
    run(monkeypatch, go)


def test_back_again_before_the_first_engine_has_ended(monkeypatch):
    async def go(r):
        r.join("a")
        r.live()
        b = r.join("b", "jellies", 5.0)
        await r.wait(2, video=True)
        assert r.svc.engines[0].sup.state == S.STOPPING
        r.leave(b)
        await r.wait(2)
        assert r.svc.exhibit.name == "reef" and r.maps == ["reef"]
        r.exit()
        assert r.maps == ["reef", "reef"] and r.svc.engines[0].sup.state == S.STARTING
    run(monkeypatch, go)


def test_the_last_one_asked_for_shows_and_the_other_comes_back_when_it_leaves(monkeypatch):
    async def go(r):
        tv = r.join("tv", "reef", 1.0)
        r.live()
        lab = r.join("lab", "jellies", 2.0)
        await r.wait(1, video=True)
        assert r.svc.exhibit.name == "reef"                     # not at once: a mode brings its screens one by one
        await r.wait(1, video=True)
        assert r.svc.exhibit.name == "jellies" and r.svc.hub.watched() == {"lab"}
        assert says(tv[1])[-1] == {"state": "off", "why": "another screen is showing the jellyfish"}
        r.exit()
        r.live()
        again = r.join("tv", "reef", 1.0)                       # it only reconnects: nothing changes
        await r.wait(5, video=True)
        assert r.svc.exhibit.name == "jellies" and r.svc.engines[0].sup.state == S.LIVE
        r.leave(lab)
        await r.wait(2)
        assert r.svc.exhibit.name == "reef"
        r.exit()
        assert r.maps == ["reef", "jellies", "reef"] and r.svc.engines[0].sup.state == S.STARTING
        r.leave(tv), r.leave(again)
        await r.wait(5)
        assert r.svc.exhibit.name == "reef"                     # nobody there: the one that is loaded stays
    run(monkeypatch, go)


def test_a_viewer_says_it_asks_again_or_has_gone_away(monkeypatch):
    async def go(r):
        reef, jelly = r.join("a", "reef", 1.0), r.join("a", "jellies", 2.0)
        assert r.svc.hub.wanted() == "jellies"
        r.svc._viewer_says(*jelly, '{"op": "asked", "at": 0}')
        assert r.svc.hub.wanted() == "reef"
        r.svc._viewer_says(*jelly, '{"op": "asked", "at": 9}')
        assert r.svc.hub.wanted() == "jellies"
        r.svc._viewer_says(*jelly, '{"op": "asked", "at": NaN}')
        r.svc._viewer_says(*reef, '{"op": "asked"}')
        assert r.svc.hub.wanted() == "jellies"
    run(monkeypatch, go)


def test_nobody_gets_the_other_scenes_picture_or_light(monkeypatch):
    async def go(r):
        svc = r.svc
        view, reef = r.join("a", "reef", 1.0)
        svc.hub.source_up(view.index, {"w": 4, "h": 2, "fps": 60})
        r.live()
        svc._viewer_says(view, reef, '{"op": "params", "daylight": 0.2}')
        svc.set_path("exposure.bias", 1.0, 0.0)
        _, jelly = r.join("a", "jellies", 2.0)
        svc._viewer_says(view, jelly, '{"op": "params", "daylight": 0.9}')
        assert svc.day.follows == 0.2
        frame = lambda n: svc.engines[0].video(view.index, P.Header(P.VIDEO, P.KEY, 2, n, 0.0, view.index, 1), b"au")
        svc.engines[0].moving = r.now
        frame(0)
        assert reef.frames == 0                                 # the first of a level are coarse: kept back
        r.now += E.SETTLE_S
        frame(1)
        assert reef.frames == 1 and jelly.frames == 0
        await r.wait(2, video=True)
        assert svc.exhibit.name == "jellies" and svc.sets == {} and svc.day.status() is None
        frame(2)                                                # the old engine has not heard yet
        assert jelly.frames == 0 and reef.frames <= 1
        svc._viewer_says(view, reef, '{"op": "params", "daylight": 0.1}')
        svc._viewer_says(view, jelly, '{"op": "asked", "at": 0}')
        await r.wait(2)
        assert svc.exhibit.name == "reef" and svc.day.follows == 0.1      # what it asked for while it was not showing
    run(monkeypatch, go)


def test_the_world_lives_through_a_crash_and_its_old_messages_do_not_pass_a_change(monkeypatch):
    async def go(r):
        r.join("a")
        r.live()
        first = r.svc.world
        r.exit()
        await r.wait(2)
        assert r.svc.world is first and r.maps == ["reef", "reef"]
        r.join("b", "jellies", 3.0)
        await r.wait(2)
        r.exit()
        sent = []
        r.svc.engines[0].set_up, r.svc.engines[0].link.state = True, object()
        r.svc.engines[0].link.send_state = sent.append
        r.svc.engines[0].sent_epoch = 1
        message = bytes(P.HEADER_BYTES - 4) + (1).to_bytes(4, "little")
        r.svc._state(first, message)
        assert not sent
        r.svc._state(r.svc.world, message)
        assert sent
    run(monkeypatch, go)


def test_the_reefs_record_is_what_the_service_always_did():
    e = config.EXHIBITS["reef"]
    assert e.map == "/Game/Aquarium/Reef" and e.scale == views.SCALE and e.eye_back is None and config.DEFAULT == "reef"
    assert dataclasses.asdict(e)["files"] == ("reef.json", "reef_sdf.npz")


# ---------------------------------------------------------------- the switch inside the running engine (supervisor.py, rule 9)

REEF, JELLIES = "/Game/Aquarium/Reef", "/Game/Aquarium/Jellies"
TV, LAB = "devtest-l", "devtest-r"


class Unreal(Engine):
    """An engine that knows which level it has open, and what it says when asked for another."""

    def __init__(self, level, says=None, **kw):
        super().__init__(**kw)
        self.level, self.says, self.gets = level, says or {"ok": True}, []

    async def request(self, op, timeout=10.0, **fields):
        if op == "stats":
            return {"ok": True, "map": self.level}
        if op == "map":
            self.asked.append((op, fields["map"], None))
            await asyncio.sleep(0)
            return dict(self.says)
        if op == "get":
            self.gets.append(fields["path"])
        return await super().request(op, timeout, **fields)

    def ops(self):
        return [a[0] for a in self.asked]


async def reef_then_jellies(r, says=None):
    """The reef is live on one screen, and another screen asks for the jellyfish."""
    svc = r.svc
    tv = r.join(TV, "reef", 1.0)
    old = await r.link(Unreal(REEF, says, built=dict(svc.day.spec["built"])))
    assert svc.engines[0].sup.state == S.LIVE and svc.engines[0].open == {TV} and old.gets
    lab = r.join(LAB, "jellies", 5.0)
    await r.wait(2, video=True)
    await asyncio.gather(*svc.tasks)
    assert svc.exhibit.name == "jellies" and old.asked[-1] == ("map", JELLIES, None)
    return tv, lab, old


@pytest.mark.parametrize("comes", [True, False])
def test_no_picture_is_shown_before_its_animals_are_there(monkeypatch, comes):
    """24 Dec 2026: the reef came up with still water and not one fish, for 20 s."""
    async def go(r):
        svc = r.svc
        view, tv = r.join("a", "reef", 1.0)
        svc.hub.source_up(view.index, {"w": 4, "h": 2, "fps": 60})
        r.live()
        frame = lambda n: svc.engines[0].video(view.index, P.Header(P.VIDEO, P.KEY, 2, n, 0.0, view.index, 1), b"au")
        svc.engines[0].set_up = True
        for n in range(int(E.WORLD_S) - 1):
            frame(n)
            r.now += 1.0
        assert tv.frames == 0 and svc.engines[0].sup.state == S.LIVE       # the engine is well: it is not started again for it
        if comes:
            svc.engines[0].link.state, svc.engines[0].link.send_state = SimpleNamespace(write=lambda m: None), lambda m: None
            svc.world.roster = lambda: (1, np.zeros(0, P.ROST))
            svc._state(svc.world, bytes(P.HEADER_BYTES - 4) + (1).to_bytes(4, "little"))
            frame(98)
            assert tv.frames == 0
            r.now += E.SETTLE_S + 0.01
        else:
            r.now += 1.0                                        # they never come: better the reef without them than nothing
        frame(99)
        assert tv.frames == 1
    run(monkeypatch, go)


def test_the_running_engine_opens_the_other_scene(monkeypatch):
    async def go(r):
        svc = r.svc
        svc.set_path("exposure.bias", 1.0, 0.0)
        tv, lab, old = await reef_then_jellies(r)
        first_run, first_world = svc.engines[0].link.run, World.made[0]
        assert svc.engines[0].sup.state == S.CHANGING and r.maps == ["reef"] and r.calls == ["change"]
        assert says(lab[1])[-1] == {"state": "starting", "why": "changing the scene", "eta_s": 5}
        assert says(tv[1])[-1] == {"state": "off", "why": "another screen is showing the jellyfish"}
        assert first_world.stopped and svc.world is World.made[-1] and svc.world.scene["world"] == "a:World"   # the world is swapped at once
        assert svc.engines[0].leaving and not svc.engines[0].set_up and svc.sets == {}
        n = len(old.asked)                          # the old scene is told nothing more, and none of its picture passes
        svc.set_path("fog.g", 0.5, 0.0)
        view = svc.hub.view(LAB)
        svc.hub.source_up(view.index, {"w": 4, "h": 2, "fps": 60})
        svc.engines[0].video(view.index, P.Header(P.VIDEO, P.KEY, 2, 0, 0.0, view.index, 1), b"au")
        sent = []
        svc.engines[0].link.state, svc.engines[0].link.send_state = SimpleNamespace(write=sent.append), sent.append
        assert [w.epoch for w in World.made] == [1, 2]      # each world's roster has a number the engine has not seen
        svc.world.roster = lambda: (2, np.zeros(0, P.ROST))
        message = bytes(P.HEADER_BYTES - 4) + (2).to_bytes(4, "little")
        svc._state(svc.world, message)
        await r.wait(1)
        assert len(old.asked) == n and lab[1].frames == 0 and not sent and svc.engines[0].sup.state == S.CHANGING
        view.asked_at = -1e9                        # someone else comes to watch meanwhile: no key frame is asked of the old level
        r.leave(r.join(LAB, "jellies", 6.0))
        await asyncio.gather(*svc.tasks)
        assert len(old.asked) == n

        r.unlink()                                  # the engine lets go of the old level...
        await r.wait(12)
        assert svc.engines[0].sup.state == S.CHANGING and r.calls == ["change"]
        new = await r.link(Unreal(JELLIES))         # ...and calls again from the new one
        assert svc.engines[0].set_up and not svc.engines[0].leaving and svc.engines[0].swap is None and svc.engines[0].link.run == first_run and r.maps == ["reef"]
        assert "species" in new.ops() and "cvar" in new.ops() and ("set", "fog.g", 0.5) in new.asked
        assert "exposure.bias" not in [a[1] for a in new.asked]         # the reef's own settings stay with the reef
        assert new.ops().count("view_open") == 1 and svc.engines[0].open == {LAB}  # only the screen that shows the scene
        assert svc.engines[0].sup.state == S.LIVE and svc.engines[0].sup.changes == 1 and svc.engines[0].sup.starts == 1
        svc._state(svc.world, message)              # the new level gets its animals named before they move
        assert len(sent) == 2 and P.unpack_header(sent[0][:P.HEADER_BYTES])[::6] == (P.ROSTER, 2) and sent[1] == message
        for n in range(2):                          # the first pictures of a level are coarse: not shown
            assert lab[1].frames == 0
            svc.engines[0].video(view.index, P.Header(P.VIDEO, P.KEY, 2, n, 0.0, view.index, 1), b"au")
            r.now += E.SETTLE_S
        assert lab[1].frames == 1 and says(lab[1])[-1]["state"] == "live"

        r.leave(lab)                                # and back the same way: the light the reef's level was built with is asked again
        await r.wait(2)
        await asyncio.gather(*svc.tasks)
        assert svc.exhibit.name == "reef" and svc.engines[0].sup.state == S.CHANGING and new.asked[-1] == ("map", REEF, None)
        r.unlink()
        back = await r.link(Unreal(REEF, built=dict(svc.day.spec["built"])))
        assert back.gets and svc.engines[0].sup.state == S.LIVE and svc.engines[0].open == {TV} and r.maps == ["reef"] and r.calls == ["change", "change"]
        assert svc.status()["engine"]["quick_changes"] == 2
    run(monkeypatch, go)


def test_a_worlds_number_is_on_its_roster_and_on_every_message(tmp_path):
    """The real runner and its child, with the least of worlds (tiny_world.py)."""
    from aquarium.service.world.runner import WorldRunner
    tiny = "aquarium.service.tests.tiny_world"
    r, got = WorldRunner(tmp_path, 1, world=f"{tiny}:World", cast=f"{tiny}:Cast", epoch=7), []
    r.on_state(got.append)
    r.start()
    try:
        deadline = time.time() + 90
        while len(got) < 3 and time.time() < deadline:
            time.sleep(0.05)
    finally:
        r.stop()
    assert r.roster()[0] == 7 and len(got) >= 3 and {P.unpack_header(m[:P.HEADER_BYTES]).epoch for m in got} == {7}
    assert WorldRunner(tmp_path, 1, world=f"{tiny}:World", cast=f"{tiny}:Cast").epoch == 1      # unless told, as it always was


def test_a_scenes_own_settings_reach_its_world_and_a_new_child(tmp_path):
    """Over the real pipe: at the start, while it runs, and again after a crash. One it refuses does it no harm."""
    from aquarium.service.world.runner import WorldRunner
    own = "aquarium.service.tests.settled_world"
    r = WorldRunner(tmp_path, 1, world=f"{own}:World", cast=f"{own}:Cast", settings={"tank_size": 2.0})

    def until(is_so):
        end = time.monotonic() + 30
        while time.monotonic() < end and not is_so(r.status().get("got") or {}):
            time.sleep(0.05)
        return r.status().get("got")
    r.start()
    try:
        assert until(lambda g: "tank_size" in g) == {"tank_size": 2.0}
        r.setting("how_many", "lots")                   # refused
        r.setting("how_many", 5)
        assert until(lambda g: "how_many" in g) == {"tank_size": 2.0, "how_many": 5} and r.status()["restarts"] == 0
        r._child.kill()
        assert until(lambda g: r.status()["restarts"] == 1 and "how_many" in g) == {"tank_size": 2.0, "how_many": 5}
    finally:
        r.stop()


def test_the_service_keeps_a_scenes_own_settings_for_its_world_and_forgets_them_with_the_scene(monkeypatch):
    async def go():
        monkeypatch.setattr(M, "WorldRunner", World)
        svc = service()
        view, me = svc.hub.join("a", svc.exhibit.name, 1.0)
        say = lambda text: svc._viewer_says(view, me, text)
        say('{"op": "params", "daylight": 0.2, "tank_size": 2.0, "odd": [1], "nan": NaN}')
        assert svc.settings == {"tank_size": 2.0} and svc.day.follows == 0.2
        svc._world_wanted(True)
        assert svc.world.settings == {"tank_size": 2.0}         # it starts with what was asked before it was there
        for v in (1.1, 1.2, 1.5):
            say(f'{{"op": "params", "tank_size": {v}}}')
        assert svc.world.settings == {"tank_size": 2.0}         # not as they come
        svc._follow_settings()
        assert svc.world.settings == {"tank_size": 1.5} == svc.status()["settings"]
        me.params = {}
        svc._change(next(n for n in config.EXHIBITS if n != svc.exhibit.name))
        assert svc.settings == {}
        svc._world_wanted(False)
        await asyncio.gather(*svc.tasks, return_exceptions=True)
    asyncio.run(go())


def test_a_test_viewers_own_settings_do_not_reach_the_world_while_a_real_screen_watches(monkeypatch):
    async def go():
        monkeypatch.setattr(M, "WorldRunner", World)
        svc = service()
        view, tv = svc.hub.join("tv", svc.exhibit.name, 1.0, real=True)
        other, tool = svc.hub.join("a", svc.exhibit.name, 2.0)
        svc._world_wanted(True)
        svc._viewer_says(view, tv, '{"op": "params", "tank_size": 1.5}')
        svc._viewer_says(other, tool, '{"op": "params", "tank_size": 3.0, "how_many": 2}')
        svc._follow_settings()
        assert svc.settings == {"tank_size": 1.5} == svc.world.settings
        svc.hub.leave(view, tv)
        svc._viewer_says(other, tool, '{"op": "params", "tank_size": 3.0}')         # alone, it may
        svc._follow_settings()
        assert svc.world.settings == {"tank_size": 3.0}
        svc._world_wanted(False)
        await asyncio.gather(*svc.tasks, return_exceptions=True)
    asyncio.run(go())


def test_an_engine_without_the_op_is_stopped_and_started_as_before(monkeypatch):
    async def go(r):
        svc = r.svc
        tv, lab, old = await reef_then_jellies(r, {"ok": False, "error": "no such op 'map'"})
        assert svc.engines[0].sup.state == S.STOPPING and r.calls == ["change", "quit"] and svc.engines[0].leaving and svc.engines[0].swap is None
        assert svc.engines[0].cannot_swap == svc.engines[0].link.run and not svc.engines[0].sup.quick_off
        r.exit()
        assert svc.engines[0].sup.state == S.STARTING and r.maps == ["reef", "jellies"] and not svc.engines[0].leaving and svc.engines[0].sup.failures == 0
        new = await r.link(Unreal(JELLIES, {"ok": False, "error": "no such op 'map'"}))
        assert svc.engines[0].sup.state == S.LIVE and "species" in new.ops()
        r.leave(lab)                                # a new engine is asked once more, since it may be a newer build
        await r.wait(2)
        await asyncio.gather(*svc.tasks)
        assert new.asked[-1] == ("map", REEF, None) and svc.engines[0].sup.state == S.STOPPING
    run(monkeypatch, go)


def test_an_engine_that_says_no_for_a_reason_of_its_own(monkeypatch):
    async def go(r):
        svc = r.svc
        await reef_then_jellies(r, {"ok": False, "error": "no map /Game/Aquarium/Jellies in this build"})
        assert svc.engines[0].sup.state == S.STOPPING and svc.engines[0].problems["map"].startswith("no map") and not svc.engines[0].cannot_swap
    run(monkeypatch, go)


def test_a_yes_lost_with_the_link_is_still_a_yes(monkeypatch):
    async def go(r):
        await reef_then_jellies(r, {"ok": False, "error": E.LINK_LOST})
        assert r.svc.engines[0].sup.state == S.CHANGING and r.calls == ["change"]
    run(monkeypatch, go)


def test_an_engine_that_comes_back_in_the_wrong_level_is_stopped_and_started(monkeypatch):
    async def go(r):
        svc = r.svc
        await reef_then_jellies(r)
        r.unlink()
        wrong = await r.link(Unreal(REEF))          # its load failed and it opened its own first level
        assert not svc.engines[0].set_up and "species" not in wrong.ops() and svc.engines[0].sup.state == S.STOPPING and r.calls == ["change", "terminate"]
        assert "opened /Game/Aquarium/Reef" in svc.engines[0].problems["map"]
        r.exit()
        assert r.maps == ["reef", "jellies"] and svc.engines[0].sup.state == S.STARTING
    run(monkeypatch, go)


def test_no_picture_from_the_new_level_is_a_stop_and_start(monkeypatch):
    async def go(r):
        svc = r.svc
        await reef_then_jellies(r)
        r.unlink()
        await r.wait(svc.opts.change_s - 3)
        assert svc.engines[0].sup.state == S.CHANGING
        await r.wait(4)
        assert svc.engines[0].sup.state == S.STOPPING and r.calls == ["change", "terminate"]
        r.exit()
        assert r.maps == ["reef", "jellies"] and svc.engines[0].sup.state == S.STARTING and svc.engines[0].swap is None
        assert svc.status()["engine"]["quick_fault"].startswith("no picture") and svc.status()["engine"]["quick_off"] is None
    run(monkeypatch, go)


def test_a_second_change_waits_for_the_first(monkeypatch):
    async def go(r):
        svc = r.svc
        tv, lab, old = await reef_then_jellies(r)
        r.leave(lab)                                # changed their mind while it changes
        await r.wait(5)
        assert svc.exhibit.name == "jellies" and svc.engines[0].sup.state == S.CHANGING and r.calls == ["change"]
        r.unlink()
        new = await r.link(Unreal(JELLIES))
        assert svc.engines[0].sup.state == S.IDLE              # nobody is watching the jellyfish any more
        await r.wait(0.5)
        await asyncio.gather(*svc.tasks)
        assert svc.exhibit.name == "reef" and svc.engines[0].sup.state == S.CHANGING and new.asked[-1] == ("map", REEF, None)
    run(monkeypatch, go)


def test_the_slow_way_when_asked_for(monkeypatch):
    async def go(r):
        svc = r.svc
        svc.engines[0].sup.change_s = 0.0                      # --change-s 0
        r.join(TV, "reef", 1.0)
        old = await r.link(Unreal(REEF))
        r.join(LAB, "jellies", 5.0)
        await r.wait(2, video=True)
        assert svc.engines[0].sup.state == S.STOPPING and r.calls == ["quit"] and "map" not in old.ops()
    run(monkeypatch, go)


def test_a_change_over_the_real_link_with_the_stand_in_engine(monkeypatch):
    """Nothing in place of the service's own parts but the world: the stand-in engine (aquarium/tools/fake_engine.py)
    calls over a real link, is asked for the other level, lets go and calls again. One process, the viewers stay."""
    from aquarium.tools import fake_engine as F
    frames = [(i % 10 == 0, bytes([i]) * 16) for i in range(60)]
    monkeypatch.setattr(F, "pick_loop", lambda w, h: Path("loop_64x36.smaq"))
    monkeypatch.setattr(F, "read_loop", lambda path: frames)
    monkeypatch.setattr(M, "WorldRunner", World)
    monkeypatch.setattr(M, "CHANGE_AFTER_S", 0.1)
    monkeypatch.setattr(M, "TICK_S", 0.02)
    monkeypatch.setattr(E, "WORLD_S", 0.7)              # the world in this test never sends an animal

    async def until(what, s=60.0):
        end = asyncio.get_running_loop().time() + s
        while not what():
            assert asyncio.get_running_loop().time() < end, "it never came"
            await asyncio.sleep(0.02)

    async def go(faults):
        World.made = []
        svc = service()
        svc.door.stranger_at = -1e9
        await svc.door.start("127.0.0.1", 0)
        port = svc.door.server.sockets[0].getsockname()[1]
        engines, calls = [], []

        class Proc:
            alive, pid, log_file, task = False, None, "x", None

            def spawn(p):
                assert not p.alive, "a second engine"
                *_, run = svc.engines[0]._command()
                e = F.FakeEngine(SimpleNamespace(link=f"127.0.0.1:{port}", run=run, load_s=0.0, cap_fps=0.0, jitter_ms=0.0, stall_after=0.0,
                                                 map=svc.exhibit.map, map_s=0.3, **{"no_map": False, "map_lost": False, "map_fails": False, **faults}))
                engines.append(e)
                p.alive, p.task = True, asyncio.create_task(e.run())
                p.task.add_done_callback(p.ended)

            def ended(p, _):
                p.alive = False
                svc.engines[0]._exited("ended")

            def change(p):
                calls.append("change")
                svc.engines[0]._swap()

            def quit(p):
                calls.append("quit")
                svc.engines[0]._quit()

            def terminate(p):
                calls.append("terminate")
                p.task.cancel()
            kill = terminate
        svc.engines[0].proc = svc.engines[0].sup.proc = Proc()

        def join(screen, exhibit, asked):
            view, viewer = svc.hub.join(screen, exhibit, asked)
            svc._choose()
            svc.engines[0].sup.set_viewers(svc.hub.viewers)
            svc.follow()
            return viewer

        stop = asyncio.Event()
        main = asyncio.create_task(svc.run(stop))
        tv = join(TV, "reef", 1.0)
        await until(lambda: svc.engines[0].sup.state == S.LIVE and tv.frames)
        assert [e.map for e in engines] == [REEF] and says(tv)[-1]["state"] == "live"
        lab = join(LAB, "big-tank", 2.0)
        await until(lambda: svc.exhibit.name == "big-tank" and svc.engines[0].sup.state == S.LIVE and lab.frames)
        tank = config.EXHIBITS["big-tank"].map
        if faults:                                  # the long way after all: a second engine, started in the other level
            assert [e.map for e in engines] == [REEF, tank] and calls[0] == "change" and calls[1] in ("quit", "terminate")
        else:
            assert len(engines) == 1 and engines[0].map == tank and engines[0].maps == 2 and calls == ["change"]
            assert svc.engines[0].sup.changes == 1 and svc.engines[0].sup.starts == 1
        assert says(lab)[-1]["state"] == "live" and tv.frames == 0 and says(tv)[-1]["state"] == "off"
        # one world for each scene; the long way ends the new scene's with its engine and makes it again, as it always did
        assert [w.stopped for w in World.made] == [True] * (2 if faults else 1) + [False]
        assert svc.world is World.made[-1] and svc.world.scene["world"] == config.EXHIBITS["big-tank"].world
        if not faults:                              # and back, as often as wanted
            svc.hub.leave(svc.hub.view(LAB), lab)
            await until(lambda: svc.exhibit.name == "reef" and svc.engines[0].sup.state == S.LIVE and tv.frames)
            assert len(engines) == 1 and engines[0].map == REEF and engines[0].maps == 3 and svc.engines[0].sup.changes == 2
        stop.set()
        await main
        assert not svc.engines[0].proc.alive

    asyncio.run(go({}))
    asyncio.run(go({"no_map": True}))
    asyncio.run(go({"map_fails": True}))


def test_the_status_never_waits_for_the_disk(monkeypatch):
    """The Windows disk may take a second to answer; the loop that carries the video goes on, and the status says what was seen last."""
    async def go():
        svc = service()
        monkeypatch.setattr(config, "files_missing", lambda name: time.sleep(0.4) or ["late.npz"])
        svc.disk_at = float("-inf")
        t = time.monotonic()
        for _ in range(50):
            svc.status()
            await asyncio.sleep(0)
        assert time.monotonic() - t < 0.2 and svc.disk["reef_missing"] == []
        await asyncio.gather(*svc.tasks)
        assert svc.disk["reef_missing"] == ["late.npz"]
    asyncio.run(go())
