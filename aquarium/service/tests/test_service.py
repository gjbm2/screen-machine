"""What the service tells an engine, and tells it again after the link breaks."""
import asyncio
import dataclasses
import json
from types import SimpleNamespace

import pytest

from aquarium.service import __main__ as M
from aquarium.service import config, supervisor as S, views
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
        svc.link.control = e = Engine(lambda: svc.sets.update({"exposure.bias": (2.0, 0.0), "fog.g": (0.5, 0.0)}))
        await svc._set_up()
        assert svc.set_up and ("set", "exposure.bias", 2.0) in e.asked and ("set", "fog.g", 0.5) in e.asked
    asyncio.run(go())


def test_a_new_link_is_told_everything_again():
    async def go():
        svc = service()
        svc.sets = {"fog.g": (0.5, 0.0)}
        svc.link.control = Engine()
        await svc._set_up()
        svc.open = {"vj"}
        svc.link.control = None
        svc.control_down()
        assert not svc.set_up and not svc.open
        svc.link.control = e = Engine()
        await svc._set_up()
        assert svc.set_up and [a[:2] for a in e.asked if a[0] != "cvar"] == [("species", None), ("set", "fog.g"), ("set", "sun.dir")]
        assert ("cvar", None, "2") in e.asked
    asyncio.run(go())


def test_a_link_that_breaks_during_set_up_leaves_it_to_the_next():
    async def go():
        svc = service()

        def swap():
            svc.link.control = Engine()
        svc.link.control = Engine(swap)
        await svc._set_up()
        assert not svc.set_up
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
        svc.link.run, svc.link.control = "one", (e := Engine(built=level))
        await svc._set_up()
        await seconds(5)
        assert [a[1] for a in e.asked if a[0] == "set"] == ["sun.dir"]        # noon: the rest of the picture is left alone
        svc._viewer_says(None, me, '{"op": "params", "daylight": 0.0}')
        await seconds(12)
        told = {p: v for op, p, v in e.asked if op == "set"}
        assert told["sun.intensity"] == round(40.0 * svc.day.spec["keys"][0]["sun"], 4) and told["sky.intensity"] == round(2.0 * svc.day.spec["keys"][0]["sky"], 4)
        assert len([a for a in e.asked if a[0] == "set"]) <= 9 * 4 and svc.status()["day"]["night"] == 1

        svc.sets["fog.g"] = (0.5, 0.0)
        svc.control_down()                                      # the same engine calls again: its level is no longer as built
        svc.link.control = e = Engine(built={p: 0 for p in level})
        await svc._set_up()
        assert ("set", "sky.intensity", told["sky.intensity"]) in e.asked and svc.day.built == level

        svc.control_down()                                      # another engine, its sky twice as bright, still at night
        svc.link.run, svc.link.control = "two", (e := Engine(built={**level, "sky.intensity": 4.0}))
        await svc._set_up()
        assert ("set", "sky.intensity", 2 * told["sky.intensity"]) in e.asked and ("set", "fog.g", 0.5) in e.asked
        svc._viewer_says(None, me, '{"op": "params", "daylight": "auto"}')
        assert svc.day.follows == "auto"
        svc._viewer_says(None, me, '{"op": "params", "daylight": "late"}')
        assert svc.day.follows == "auto"
    asyncio.run(go())


def test_the_breeze_reaches_the_sea_and_the_water_below():
    async def go():
        svc = service()
        svc.link.control = e = Engine()
        svc.world = SimpleNamespace(species=lambda: [], swell=1.0, night=svc.day.night, set_swell=lambda v: setattr(svc.world, "swell", v))
        svc.follow = lambda: None                               # nobody watches: it would end this world
        await svc._set_up()
        svc._viewer_says(None, Viewer("reef"), '{"op": "params", "breeze": 1.0}')
        svc.breeze.step(0.0, at_once=True)                      # as if a minute had gone
        svc.breeze.sent = {}
        svc._follow_breeze()
        await asyncio.gather(*svc.tasks)
        assert svc.world.swell == 1.6
        assert ("cvar", None, "11.0") in e.asked                # sm.Sea.Wind
    asyncio.run(go())


# ---------------------------------------------------------------- the switch between scenes

class World:
    """In place of the world's process."""
    made: list = []

    def __init__(self, scene_dir, seed, windows, night, **scene):
        self.windows, self.night, self.scene, self.stopped = windows, night, scene, False
        self.swell = 1.0
        World.made.append(self)

    def on_state(self, callback): self.callback = callback
    def start(self): ...
    def stop(self): self.stopped = True
    def set_night(self, night): self.night = night
    def set_swell(self, swell): self.swell = swell
    def species(self): return []
    def roster(self): return 1, []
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
        svc.link.stranger_at = -1e9
        self.maps, self.calls = [], []
        svc.sup.clock = svc.hub.clock = lambda: self.now
        rig = self

        class Proc:
            alive, pid, log_file = False, None, "x"
            def spawn(p):
                assert not p.alive, "a second engine"
                p.alive = True
                svc._command()
                rig.maps.append(svc.exhibit.name)
            def quit(p): rig.calls.append("quit")
            def terminate(p): rig.calls.append("terminate")
            def kill(p): rig.calls.append("kill")
        svc.proc = svc.sup.proc = Proc()

    def join(self, screen, exhibit="reef", asked=0.0):
        view, v = self.svc.hub.join(screen, exhibit, asked)
        self.svc._choose()
        self.svc.sup.set_viewers(self.svc.hub.viewers)
        self.svc.follow()
        return view, v

    def leave(self, who):
        self.svc.hub.leave(*who)
        self.svc.sup.set_viewers(self.svc.hub.viewers)
        self.svc.follow()

    async def wait(self, s, video=False):
        for _ in range(round(s * 4)):
            self.now += 0.25
            self.svc._choose()
            if video:
                self.svc.sup.video()
            self.svc.sup.tick()
            self.svc._follow_day()
            self.svc.follow()
            await asyncio.sleep(0)

    def exit(self):
        self.svc.proc.alive = False
        self.svc._exited("exit 0")

    def live(self):
        self.svc.sup.engine_loaded()
        self.svc.sup.video()
        assert self.svc.sup.state == S.LIVE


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
                assert svc.sup.retry_at - r.now > 20
        assert svc.sup.state == at
        r.maps.clear()
        r.join("b", "jellies", 5.0)
        await r.wait(2.5, video=at == S.LIVE)
        assert svc.exhibit.name == "jellies"
        if svc.proc.alive and svc.sup.state == S.STOPPING:
            assert r.maps == [] and svc.leaving
            r.exit()
        assert svc.sup.state == S.STARTING and r.maps == ["jellies"] and not svc.leaving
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
        assert r.svc.sup.state == S.STOPPING
        r.leave(b)
        await r.wait(2)
        assert r.svc.exhibit.name == "reef" and r.maps == ["reef"]
        r.exit()
        assert r.maps == ["reef", "reef"] and r.svc.sup.state == S.STARTING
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
        assert r.svc.exhibit.name == "jellies" and r.svc.sup.state == S.LIVE
        r.leave(lab)
        await r.wait(2)
        assert r.svc.exhibit.name == "reef"
        r.exit()
        assert r.maps == ["reef", "jellies", "reef"] and r.svc.sup.state == S.STARTING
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
        frame = lambda n: svc.video(view.index, P.Header(P.VIDEO, P.KEY, 2, n, 0.0, view.index, 1), b"au")
        frame(0)
        assert reef.frames == 1 and jelly.frames == 0
        await r.wait(2, video=True)
        assert svc.exhibit.name == "jellies" and svc.sets == {} and svc.day.status() is None
        frame(1)                                                # the old engine has not heard yet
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
        r.svc.set_up, r.svc.link.state = True, object()
        r.svc.link.send_state = sent.append
        r.svc.sent_epoch = 1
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
