"""What every scene's world must do, whatever lives in it: one line in SCENES gives a scene all of it. What its animals do, how deep they may be in a
thing and whether their reflexes chatter are its own tests'.

    aquarium/tools/builder_cpu.sh python -m pytest -q -s -p no:cacheprovider aquarium/service/tests/test_scenes.py [-k kelp]

`-s` prints each world's cost. A scene that is known to lack something says so in its line (`lacks`), so that it is seen when that is mended.
At the foot: a small real scene (twenty fish in two tanks) that proves aquarium/service/world/base.py through the runner's own process.
"""
from __future__ import annotations

import json
import os
import signal
import time
from dataclasses import dataclass, field

import numpy as np
import pytest

from aquarium.service import protocol as P
from aquarium.service import shapes
from aquarium.service.world import base
from aquarium.service.world import swim as W
from aquarium.service.world import tank_shell as TS
from aquarium.service.world.runner import WorldRunner, load
from aquarium.service.world.tanks import tanks

HERE = "aquarium.service.tests.test_scenes"
STEP_MS = 6.0                                   # a whole tick, message and all, the middle one (docs/AQUARIUM_PLATFORM.md, "Rates")


@dataclass
class Scene:
    module: str                                 # its World, Cast and EVENTS
    world: str = "World"
    cast: str = "Cast"
    events: str = "EVENTS"
    ms: float = STEP_MS
    moves_with_windows: bool = True             # its tanks stand behind the TVs. False: open water, the same wherever the windows are
    lacks: dict = field(default_factory=dict)   # check -> why it fails today
    kw: dict = field(default_factory=dict)      # more that its World is made with where two worlds are compared; not the first, which is timed as it runs live

    def make(self, live=False, **kw):
        return load(f"{self.module}:{self.world}")(None, **{"seed": 5, "views": VIEWS, **({} if live else self.kw), **kw})


NO_SETTING = "its World has no setting()"
SCENES = {
    "twenty": Scene(HERE, "Twenty", "TwentyCast", "TWENTY_EVENTS"),
    "big-tank": Scene("aquarium.service.world.bigtank", moves_with_windows=False),
    "kelp": Scene("aquarium.service.world.kelp", moves_with_windows=False),
    "open-ocean": Scene("aquarium.service.world.open_ocean"),
    "cichlid": Scene("aquarium.service.world.cichlid"),
    "home-reef": Scene("aquarium.service.world.home_reef"),
    "goldfish": Scene("aquarium.service.world.goldfish"),
    "planted": Scene("aquarium.service.world.planted"),
    "deep-sea": Scene("aquarium.service.world.deep_sea", moves_with_windows=False),
    "terrarium": Scene("aquarium.service.world.terrarium"),
    "penguins": Scene("aquarium.service.world.penguins"),
    # its shoals step in threads and, live, skip a step that is late by the clock: two worlds of one seed then part on a busy machine. Compared unthreaded, as its own tests
    # do; timed threaded, as it runs (unthreaded the tick does the shoals' steps itself: 6.1 ms, 25 Dec)
    "jellies": Scene("aquarium.service.world.jellies", kw={"threads": 0},
                     lacks={"a_setting_it_does_not_know": "jellies.World.setting raises ValueError for a name it does not know (it is no base.World)"}),
}
if os.environ.get("AQ_REEF"):                   # its own tests have all of this (test_world.py); its visitors come and go outside the windows
    SCENES["reef"] = Scene("aquarium.service.world.sim", events="none")

VIEWS = [{"eye": [x, -.065, 1.5], "ll": [x - .825, -.464, 0], "lr": [x + .825, -.464, 0], "ul": [x - .825, .464, 0]} for x in (-1.99, 1.99)]
LAB = [{**v, "eye": [v["eye"][0] - .4, .1, 2.6]} for v in (VIEWS[1], VIEWS[0], VIEWS[1])]        # the same glass in another order, one twice, another eye
AWAY = [{"eye": [9, 0, 4], "ll": [8, -1, 0], "lr": [10, -1, 0], "ul": [8, 1, 0]}]


@pytest.fixture(scope="module", params=list(SCENES))
def scene(request):
    s = SCENES[request.param]
    s.name = request.param
    s.first = s.make(live=True)
    return s


@pytest.fixture(autouse=True)
def known(request):
    """A check that this scene is known to fail is expected to, until it passes."""
    if "scene" in request.fixturenames:
        s, check = request.getfixturevalue("scene"), request.node.originalname.removeprefix("test_")
        if check in s.lacks:
            request.node.add_marker(pytest.mark.xfail(reason=s.lacks[check], strict=True))


def parts(message):
    """(header, surge, groups) of a world's message, and its SHAPE rows, unpacked as the plug-in would."""
    got = shapes.split(message)
    assert got[0][0].type == P.STATE and [h.type for h, _ in got[1:]] in ([], [P.SHAPE])
    rows = shapes.unpack_shapes(*got[1]) if len(got) > 1 else []
    return got[0][0], *P.unpack_state(*got[0]), rows


def sent(w, ticks, every=1):
    """The messages of the next so many ticks."""
    out = []
    for n in range(ticks):
        w.step()
        if n % every == every - 1:
            out.append(w.message(n, n / 60))
    return out


# ---------------------------------------------------------------------------------------------------------------- the checks

def test_who_is_there(scene):
    """The runner's parent knows them from the seed alone: the same as the world itself; and the engine can open every mesh by its name."""
    cast = load(f"{scene.module}:{scene.cast}")(5)
    assert cast.roster().tobytes() == scene.first.cast.roster().tobytes() and cast.control_list() == scene.first.cast.control_list()
    r = cast.roster()
    assert len(r) == cast.n and list(r["slot"]) == list(range(cast.n)) and np.isfinite(r["scale"]).all() and (r["scale"] > 0).all()
    for s in cast.control_list():
        assert {"id", "name", "mesh", "capacity", "wpo_cm"} <= set(s) and (r["species"] == s["id"]).sum() <= s["capacity"], s["name"]


def test_every_mesh_is_a_full_path(scene):
    """The plug-in loads exactly that text (docs/AQUARIUM_PLATFORM.md, "Settled now")."""
    assert not [s["mesh"] for s in scene.first.cast.control_list() if not s["mesh"].startswith("/Game/")]


def test_the_message(scene):
    """It comes apart as it was put together, and nothing in it could upset the engine."""
    w = scene.make()
    row = {s["id"]: s for s in w.cast.control_list()}
    for n, m in enumerate([w.message(7, 1.5, epoch=3), *sent(w, 90, 30)]):
        h, surge, groups, rows = parts(m)
        assert n or (h.seq, h.time, h.epoch) == (7, 1.5, 3)
        assert np.isfinite(surge).all() and len(groups) == len(row)
        at = 0
        for species, first, rec in groups:
            assert first == at and rec.dtype.itemsize == P.REC.itemsize + row[species].get("extra", 0), row[species]["name"]
            at += len(rec)
            there = (rec["flags"] & P.HIDDEN) == 0
            assert np.isfinite(rec["p"]).all() and np.abs(rec["p"]).max(initial=0) < 20000, row[species]["name"]
            assert np.allclose(np.linalg.norm(rec["q"][there] / 32767.0, axis=1), 1, atol=1e-3), row[species]["name"]
            assert (((rec["flags"] & P.TELEPORT) != 0) == (n == 0))[there].all(), f"{row[species]['name']}: message {n}"      # placed once, then blended
        assert at == w.cast.n and all(np.isfinite(a).all() for *_, a in rows)


def test_one_seed_is_one_world(scene):
    assert sent(scene.make(), 240, 30) == sent(scene.make(), 240, 30)


def test_nothing_hangs_on_who_looks(scene):
    """The same glass given in another order, one of it twice (a Lab screen), and another eye: the same world to the byte. Open water: wherever the windows are."""
    want = sent(scene.make(), 240, 60)
    assert sent(scene.make(views=LAB), 240, 60) == want
    if not scene.moves_with_windows:
        assert sent(scene.make(views=AWAY), 240, 60) == want


def test_events_and_night(scene):
    w = scene.make()
    for name in getattr(__import__(scene.module, fromlist=["_"]), scene.events, ()):
        assert w.event(name) in (True, False), name
        w.step()
    with pytest.raises(ValueError):
        w.event("no_such_thing")
    for night in (1.0, 0.0, .4):
        w.set_night(night)
        for m in sent(w, 60, 30):
            assert all(np.isfinite(rec["p"]).all() for _, _, rec in parts(m)[2])
    r = w.report()
    assert {"active", "on", "night", "events"} <= set(r) and r["night"] == pytest.approx(.4) and json.loads(json.dumps(r, allow_nan=False))


def test_a_setting_it_does_not_know(scene):
    """The service sends what the Room page has: a name that is not this scene's must do nothing."""
    w = scene.make()
    w.setting("no_such_thing", 1.0)
    w.step()


def test_its_cost(scene):
    """A step and its message. The core's own time, not the clock's: a step that was made to wait for another job is not a slow one."""
    w = scene.first
    sent(w, 60)
    took = []
    for n in range(900):
        t = time.thread_time()
        w.step()
        size = len(w.message(n, n / 60))
        took.append((time.thread_time() - t) * 1000)
    mid, late, worst = np.median(took), np.percentile(took, 95), max(took)
    print(f"\nCOST {scene.name}: {w.cast.n} animals, a tick with its message: middle {mid:.2f} ms, 95 in 100 under {late:.2f}, worst {worst:.2f}; {size} bytes")
    assert mid < scene.ms


# ---------------------------------------------------------------------------------------------------------------- twenty fish on base.py

TWENTY = {
    "events": ["barb_dart"], "settle": 60, "settings": {"pace": {"least": .5, "most": 1.5, "start": 1}}, "seen": {"close": .12, "squash": 1.36},
    "species": [{"id": 3, "name": "barb", "mesh": "/Game/Aquarium/Twenty/SM_Twenty_Barb", "count": 20, "capacity": 32, "wpo_cm": 2, "extra": 1,
                 "length_range": [.05, .07], "variants": 3, "hertz": 4.5, "cruise_bl": 1.9}]}
TWENTY_EVENTS = tuple(TWENTY["events"])
STA = W.Spine.GRID[::8]                         # a small plain fish, in its own lengths (planted_motion.py's cardinal)
TALL, WIDE = np.array([.06, .20, .27, .28, .25, .19, .12, .09, .03]), np.array([.05, .11, .13, .13, .11, .08, .05, .02, .006])
DEEP = np.array([.06, .20, .27, .36, .30, .27, .14, .22, .30])
PER = len(STA) + 2


class TwentyCast(base.Cast):
    view = "twenty"

    def __init__(self, seed, scene=None):
        super().__init__(seed, scene or TWENTY)


class Twenty(base.World):
    """Ten barbs in each of two tanks. They cruise, they look where they will be and turn away with their own bodies, and a glass that is met
    all the same presses back on the piece that meets it."""
    Cast = TwentyCast

    def build(self):
        row, L, n = self.cast.by_name["barb"], self.cast.length, self.cast.n
        self.tanks = tanks(self.views, [TS.Shell(depth=.60)] * 2)
        box = np.array([t.box for t in self.tanks])[np.arange(n) % 2]
        self.of, self.lo, self.hi = np.arange(n) % 2, box[:, ::2] + [0, .07, 0], box[:, 1::2]        # over the bed
        X, yaw = self.rng.uniform(self.lo + .1, self.hi - .1), self.rng.uniform(-np.pi, np.pi, n)
        R = np.stack([np.stack([np.cos(yaw), 0 * yaw, np.sin(yaw)], 1), np.tile([0., 1, 0], (n, 1)), np.stack([-np.sin(yaw), 0 * yaw, np.cos(yaw)], 1)], 2)
        self.pieces = W.Pieces(np.repeat(np.arange(n), PER))
        self.spine = W.Spine(self.pieces, slice(0, n * PER), n, L, (.020, -.0983, .1943), .30, 1.0, STA, DEEP, WIDE, TALL, drag=.03, fins=((.27, .09, -.06, .010, 2.6),), tail_from=.8)
        self.cruise = row["cruise_bl"] * L
        self.motor = W.Motor(self.spine, row["hertz"], self.cruise.mean(), bend_rate=8.0)
        self.spine.phase[:] = self.rng.uniform(0, 1, n)
        self.swim = W.Swim(self.pieces, X, R, righting=self.spine.mass * W.G * .03 * L)
        self.swim.start(-R[:, :, 2] * self.cruise[:, None])
        self.all, self.stroll, self.dart, self.pressed = slice(None), np.zeros((n, 2)), np.zeros(n), np.zeros(n, bool)
        self.motor.sense(self.swim, self.all, self.dt)                               # it looks before it first swims

    def live(self):
        if self.tick % 4 == 1:
            self.look(4 * self.dt)
        h = self.dt / 3
        for _ in range(3):
            self.motor.sense(self.swim, self.all, h)
            self.motor.act(h)
            self.swim.step(h, push=self.walls())

    def look(self, dt):
        """Where each would like to go: on as it was, straying a little, but not to where the glass or another will be in a second."""
        m, X, n = self.motor, self.swim.X, self.cast.n
        self.stroll += -self.stroll * dt / 3 + self.rng.normal(0, .5 * np.sqrt(dt), (n, 2))
        side = np.stack([-m.fwd[:, 2], 0 * m.u, m.fwd[:, 0]], 1)                    # its right
        want = m.fwd + side * self.stroll[:, :1] + np.outer(.6 * self.stroll[:, 1], [0, 1, 0])
        want[:, 1] -= .3 * m.fwd[:, 1]
        there = X + m.vel * .9 + m.fwd * .05
        near = np.clip(1 - (there - self.lo) / .21, 0, 2.5) - np.clip(1 - (self.hi - there) / .21, 0, 2.5)
        want += near * [1.6, 1.2, 1.6]
        ahead = there[:, None] - there[None]                                        # and from each other
        d = np.linalg.norm(ahead, axis=2) + np.where(self.of[:, None] == self.of, 0, 9) + 9 * np.eye(n)
        want += (ahead * (np.clip(1 - d / .10, 0, 1) / np.maximum(d, 1e-3))[:, :, None]).sum(1) * 1.5
        head_on = np.einsum("ij,ij->i", want, m.fwd) < 0                            # what is dead ahead is passed on the side it already leans to
        want += side * np.where(head_on, np.where(np.einsum("ij,ij->i", want, side) < 0, -1.0, 1.0), 0)[:, None]
        off = np.arctan2(np.einsum("ij,ij->i", want, side), np.einsum("ij,ij->i", want[:, ::2], m.fwd[:, ::2]))
        m.turn[:] = np.clip(3.0 * off, -3.0, 3.0)
        m.climb[:] = np.clip(np.arctan2(want[:, 1], np.linalg.norm(want[:, ::2], axis=1)), -.45, .45)
        m.speed[:] = self.cruise * self.settings["pace"] * np.where(self.dart > self.t, 2.0, 1.0)

    def walls(self):
        o, s = self.pieces.owner, self.swim
        r = np.einsum("eij,ej->ei", s.R[o], self.pieces.r)
        at = s.X[o] + r
        deep = np.maximum(self.lo[o] + .004 - at, 0) - np.maximum(at + .004 - self.hi[o], 0)
        hit = deep != 0
        v = s.xi[o, :3] + np.cross(s.xi[o, 3:], r)
        met = hit.any(1).reshape(-1, PER).any(1)
        self.touch("glass", int((met & ~self.pressed).sum()))
        self.pressed = met
        return np.where(hit, self.spine.mass[o, None] * (900 * deep - 12 * v), 0.0)

    def write(self, records):
        s = self.spine
        base.write_bodies(records["barb"], self.swim.X, self.swim.R, s.phase, s.amp, s.bend / 1.3, x=s.lean[:, None] / .4)

    def ask(self, species, what):
        free = np.flatnonzero(self.dart <= self.t)
        if len(free):
            self.dart[free[0]] = self.t + 1.0
        return len(free) > 0

    def doing(self):
        return {int(i): "dart" for i in np.flatnonzero(self.dart > self.t)}

    def stats(self):
        return {"speed": self.motor.u.mean()}


def test_twenty_fish_swim_and_keep_clear():
    """Two minutes. They get about by their tails alone, use their tanks, and hardly ever meet the glass. The base's counts say so."""
    w = Twenty(None, 4, VIEWS)
    X = []
    for n in range(120 * 60):
        w.step()
        if n % 30 == 0:
            X.append(w.bodies().X)
    X = np.array(X)
    out = max((w.lo - X).max(), (X - w.hi).max())
    used = np.ptp(X, axis=0).mean(0) / (w.hi - w.lo)[0]
    r = w.report()
    print(f"\ntwenty: speed {r['speed'] / w.cast.length.mean():.2f} lengths a second, touches of the glass {r['touched']} per fish-minute, "
          f"each uses {np.round(used, 2)} of its tank's width, height, depth; middles {'inside' if out <= 0 else f'{out:.3f} m out'}")
    assert out < 0 and r["touched"].get("glass", 0) < 1.0 and .8 < r["speed"] / w.cast.length.mean() < 4 and (used > .3).all()


def test_the_base_itself():
    w = Twenty(None, 4, VIEWS)
    assert w.t == 1.0 and not w.counts and not w.touches                             # settled, and that is forgotten
    assert w.setting("pace", 9) and w.settings["pace"] == 1.5                        # held to the most
    assert not w.setting("tank_size", 2) and not w.setting("pace", "fast") and not w.setting("pace", float("nan"))
    r = w.report()
    assert r["ignored"] == ["tank_size", "pace"] and r["settings"] == {"pace": 1.5}
    assert w.setting("pace", 1) and w.report()["ignored"] == ["tank_size"]
    assert w.event("barb_dart") and w.report()["on"] == ["barb_dart"] and w.counts == {"asked_barb_dart": 1}
    b = w.bodies()
    assert np.allclose(b.X, w.swim.X, atol=1e-5) and set(b.kind) == {"barb"} and np.allclose(b.half, w.cast.length / 2) and list(b.doing).count("dart") == 1
    felt = type("Touch", (), {"counts": np.zeros((20, 9), int)})()                   # what a solids.Touch has counted so far, taken in once
    for n in (2, 2, 5):
        felt.counts[4, 5] = n
        w.touched_by(felt)
    assert w.touches["bed"] == 5
    w.message(0, 0.0)
    w.teleported[3] = True
    flags = parts(w.message(1, 0.0))[2][0][2]["flags"]
    assert flags[3] == P.TELEPORT and not np.delete(flags, 3).any()
    w.swim.X[2] = np.nan                                                             # a body that has gone wrong is not sent to the engine
    rec = parts(w.message(2, 0.0))[2][0][2]
    assert rec["flags"][2] == P.HIDDEN and np.isfinite(rec["p"]).all() and w.report()["active"] == 19 and 2 not in w.bodies().slot
    assert json.dumps(w.report(), allow_nan=False)
    for fault, words in (({"count": 40}, "capacity"), ({"name": "x", "id": 1, "extra": 99}, "extra"), ({"length": [1, 2]}, "length")):
        bad = json.loads(json.dumps(TWENTY))
        bad["species"][0].update(fault)
        bad["species"][0].pop("length_range") if "length" in fault else None
        with pytest.raises(ValueError, match=words):
            TwentyCast(1, bad)

    class Trap(Twenty):
        def build(self):
            super().build()
            self.water = {"tide": 1}
    with pytest.raises(TypeError, match="swell"):
        Trap(None, 1)


def test_what_settling_pressed_is_forgotten():
    """A solids.Touch's `deepest` (the worst press so far) starts again once the world has settled, as the counts do; the same array, in place."""
    class Pressed(Twenty):
        def build(self):
            super().build()
            self.felt = type("Touch", (), {"counts": np.zeros((20, 9), int), "deepest": np.zeros(20)})()
            self.kept = self.felt.deepest

        def live(self):
            super().live()
            self.felt.deepest[3], self.felt.counts[3, 5] = max(self.felt.deepest[3], .01 * self.tick), self.tick
            self.touched_by(self.felt)
    w = Pressed(None, 4, VIEWS)
    assert not w.felt.deepest.any() and w.felt.deepest is w.kept and not w.touches
    w.step()
    assert w.felt.deepest[3] == pytest.approx(.01 * w.tick) and w.touches["bed"] == 1


def test_points_go_with_the_message():
    """A scene's SHAPE rows ride in the same bytes; with (rows, width) the width stays what it was while there are none."""
    class Points(Twenty):
        there: tuple = ()

        def shapes(self):
            return [(k, 0, None, np.full((8, 4), k + 1.0)) for k in self.there], 8
    w = Points(None, 4, VIEWS)
    for there in ((), (0, 3), ()):
        w.there = there
        m = w.message(1, 2.0, 3)
        (_, _), (h, body) = shapes.split(m)
        assert (h.type, h.flags, h.index, h.time, h.epoch) == (P.SHAPE, 8, len(there), 2.0, 3) and [r[0] for r in shapes.unpack_shapes(h, body)] == list(there)


def test_a_body_on_the_wire_is_the_protocols():
    """write_bodies against protocol.records, which is written from headings: the same place and turn, whatever way up."""
    rng = np.random.default_rng(1)
    yaw, pitch, roll = rng.uniform(-np.pi, np.pi, (3, 5000)) * [[1], [.5], [1]]
    fwd, X = P.heading(yaw, pitch), rng.uniform(-9, 9, (5000, 3))
    level = np.stack([np.cos(yaw), 0 * yaw, np.sin(yaw)], 1)
    up = np.cross(level, fwd)
    right = level * np.cos(roll)[:, None] - up * np.sin(roll)[:, None]                # roll: right side down
    R = np.stack([right, np.cross(right, fwd), -fwd], 2)
    want = P.records(X, yaw, pitch, roll, yaw, roll, pitch, yaw, roll, np.zeros((5000, 3)), 0)
    got = np.zeros(5000, P.REC)
    base.write_bodies(got, X, R, phase=yaw, pect=roll, amp=pitch, pamp=yaw, bend=roll)
    q, r = got["q"].astype(int), want["q"].astype(int)
    assert (q[:, 3] >= 0).all() and np.minimum(np.abs(q - r).max(1), np.abs(q + r).max(1)).max() <= 1
    assert np.allclose(got["p"], want["p"], atol=1e-3) and all((got[f] == want[f]).all() for f in ("phase", "pect", "amp", "pamp", "bend"))


def test_twenty_fish_through_the_runner(tmp_path):
    """The runner's own process, message by message: the bytes that a world made here gives. Then an event, a night, and a child that dies."""
    r, got = WorldRunner(tmp_path, 4, VIEWS, night=.3, world=f"{HERE}:Twenty", cast=f"{HERE}:TwentyCast", events=TWENTY_EVENTS, epoch=7), []
    r.on_state(got.append)

    def until(there, seconds=90):
        end = time.time() + seconds
        while not there() and time.time() < end:
            time.sleep(.05)
        assert there(), r.status()
    r.start()
    try:
        epoch, rows = r.roster()
        assert epoch == 7 and rows.tobytes() == TwentyCast(4).roster().tobytes() and r.species()[0]["extra"] == 1
        until(lambda: len(got) >= 300)
        mine = Twenty(tmp_path, 4, VIEWS, night=.3)
        for n, m in enumerate(got[:300]):
            h = P.unpack_header(m[:P.HEADER_BYTES])
            mine.step()
            assert h.seq == n and m == mine.message(n, h.time, 7), f"message {n}"
        r.event("barb_dart")
        r.set_night(.8)
        r.set_swell(.5)                                                              # it has no sea: nothing happens
        until(lambda: r.status().get("night") == .8 and "asked_barb_dart" in r.status()["counts"])
        s = r.status()
        assert s["animals"] == s["active"] == 20 and s["numbers"] == r.cast.stamp
        print(f"\nTHE RUNNER: {len(got)} messages, a tick {s['p50_ms']} ms at the middle, {s['p99_ms']} at the 99th, late {s['late']}")
        os.kill(s["pid"], signal.SIGKILL)
        n = len(got)
        until(lambda: len(got) > n + 30)
        flags = parts(got[n])[2][0][2]["flags"]
        assert r.status()["restarts"] == 1 and (flags == P.TELEPORT).all() and P.unpack_header(got[n][:P.HEADER_BYTES]).seq == 0
        until(lambda: r.status()["night"] == .8 and r.status()["tick"] <= len(got) - n)             # the new one starts with the night as it is
    finally:
        r.stop()


# ---------------------------------------------------------------------------------------------------------------- a tank behind each TV

def test_tanks():
    shell = TS.Shell(depth=.6)
    two = tanks(VIEWS, [shell, TS.terrarium()])
    assert [len(t.views) for t in two] == [1, 1] and np.allclose([t.origin for t in two], [[-1.99, -.464, 0], [1.99, -.464, 0]])
    assert two[0].shell.width == pytest.approx(1.65) and two[0].box == pytest.approx((-2.815, -1.165, -.464, .464 - TS.TOP, -.6, 0)) and two[1].room["air"]
    lab = tanks(LAB, shell)
    assert len(lab) == 2 and [len(t.views) for t in lab] == [1, 2] and all((a.origin == b.origin).all() for a, b in zip(lab, two))
    one = tanks(VIEWS[:1], [shell] * 2)                                              # a house with one TV: the other tank stands where nobody sees it
    assert not one[1].views and one[1].box[0] - one[0].box[1] > 2 and len(tanks(VIEWS, [shell])) == 1
    big = tanks(VIEWS, shell, size=2.0)                                              # the jellies' tank: 3.3 m each, 3.98 m apart
    assert len(big) == 2 and big[0].shell.width == pytest.approx(3.3) and big[0].box[2] == pytest.approx(-.928)
    round_both = tanks(VIEWS, shell, size=2.5)
    assert len(round_both) == 1 and len(round_both[0].views) == 2 and round_both[0].box[:2] == pytest.approx((-4.0525, 4.0525))
    assert tanks(None, shell)                                                        # the room's own TVs, or a plain pane


# ---------------------------------------------------------------------------------------------------------------- the counter, and kept worlds

def test_the_counter():
    """A minute of the twenty, counted; and what it counts, on places where the answer is plain."""
    from aquarium.tools import encounters as E
    pane = {k: np.array(v, float) for k, v in VIEWS[0].items()}
    X = np.array([[-1.99, 0, -.3], [-1.99, 0, .2], [1.99, 0, -.3], [-1.99 + 1.05, 0, -.5], [-1.99, 0, -30]])
    there, deep = E.picture(X, np.full(5, .01), pane, sight=20.0)
    assert there.tolist() == [True, False, False, True, False] and deep[0] == pytest.approx(.3)      # in it; before the glass; the other TV's; past the edge, deeper in; too far
    assert not E.picture(X[3:4], np.full(1, .01), pane, squash=3.0)[0][0]                             # drawn nearer the glass, it is outside again
    assert E.behind(pane["eye"], X[[0, 3]], np.array([[-1.99, 0, -.1]]), np.array([[.05, .05, .05]])).tolist() == [True, False]
    r = E.run(Twenty, 1.0, 4, panes={"south": pane, "north": {k: np.array(v, float) for k, v in VIEWS[1].items()}}, also=lambda w, seen, tally: tally.update(both=all(map(len, seen.values()))))
    for t in r["tv"].values():
        assert t["an animal in the picture"] == 1 and t["in the picture, middle and most"] == [10, 10] and t["share of the time, by kind"] == {"barb": 1.0} and t["two together"] > 0
    assert r["also"] == {"both": 1.0} and r["numbers"]["squash"] == 1.36
    E.show([r])


def test_a_kept_world_goes_on_as_it_was(tmp_path, monkeypatch):
    from aquarium.tools import kept
    monkeypatch.setattr(kept, "CACHE", tmp_path)
    monkeypatch.setattr(kept, "_BEGAN", time.time())
    straight = Twenty(None, 4, VIEWS)
    while straight.t < 7 - 1e-6:
        straight.step()
    first = kept.world_at(Twenty, 7.0, 4, every=2.0, views=VIEWS)
    assert first.message(0, 0.0) == straight.message(0, 0.0) and [f.stem for f in sorted(tmp_path.glob("*/*.pkl"))] == ["000002000", "000004000", "000006000"]
    made = []
    monkeypatch.setattr(Twenty, "build", lambda self, build=Twenty.build: (made.append(1), build(self))[1])
    again = kept.world_at(Twenty, 7.0, 4, every=2.0, views=VIEWS)
    assert not made and again.t == pytest.approx(7)                                  # from the one of second 6
    a, b = kept.tape(straight, 1.0), kept.tape(again, 1.0)
    assert np.array_equal(a["barb"].X, b["barb"].X) and a["barb"].X.shape == (30, 20, 3)
    k = a.at(straight.t - 1 / 30)
    assert k == 29 and np.allclose(a["barb"].R[k] @ np.swapaxes(a["barb"].R[k], 1, 2), np.eye(3), atol=1e-6)
    now = kept.tape(straight, 1 / 30)["barb"]                                        # one frame: where the bodies are
    assert now.X.shape == (1, 20, 3) and np.abs(now.X[0] - straight.swim.X).max() < .02
    a.save(tmp_path / "a.npz")
    c = kept.Tape.load(tmp_path / "a.npz")
    assert np.array_equal(c["barb"].rec, a["barb"].rec)
    note = next(tmp_path.glob("*/made_of.json"))
    assert "swim.py" in note.read_text() and "base.py" in note.read_text()
    note.write_text(note.read_text().replace('": "', '": "x', 1))                    # one of its files is no longer what it was
    kept.world_at(Twenty, 2.5, 4, every=2.0, views=VIEWS)
    assert made and len(list(tmp_path.glob("*/*.pkl"))) == 1

    class View(Twenty):
        def build(self):
            super().build()
            self.V = self.swim.xi[:, :3]                                             # a view: brought back, it is a copy that stands still

        def write(self, records):
            super().write(records)
            records["barb"]["k"] = base.signed(self.V)
    monkeypatch.setattr(kept.pickle, "dumps", _by_hand(View))
    with pytest.raises(RuntimeError, match="goes on differently"):
        kept.world_at(View, 2.5, 4, every=2.0, views=VIEWS)


def _by_hand(cls):
    """A class made inside a test has no name to be found by: give it one here."""
    import pickle
    globals()["View"], cls.__qualname__ = cls, "View"
    return pickle.dumps
