"""The animals: never through rock or glass, never popping in or out, smooth, unhurried, and the same for the same seed.

Runs on the stand-in reef, and on the real one if the deployment has a workspace with it (SM_DEPLOYMENT=<id> pytest ...:
the tests read finsbury unless told otherwise).
"""
import json
import math
import os
import signal
import time
from types import SimpleNamespace

import numpy as np
import pytest
from scipy.spatial import cKDTree

from aquarium.service import protocol as P
from aquarium.service.world import EVENTS
from aquarium.service.world.animals import wrap
from aquarium.service.world.cast import Cast
from aquarium.service.world.programme import GAPS_MIN, QUIET_S, Programme
from aquarium.service.world.runner import WorldRunner
from aquarium.service.world.school import ESCAPE
from aquarium.service.world.sim import DT, World
from aquarium.service.world.streams import KINDS
from aquarium.service.world.terrain import Terrain, stand_in
from aquarium.service.world.water import Water

BODY = np.array([0.47, 0.25, 0.0, -0.25, -0.45])
CYCLE = 12                              # ticks after which the step does the same work again


def real_reef():
    try:
        from aquarium.tools.common import workspace
        scene = workspace() / "scene"
    except SystemExit:
        return None
    return scene if (scene / "reef_sdf.npz").is_file() and (scene / "reef.json").is_file() else None


@pytest.fixture(scope="module")
def flat():
    return stand_in()


def test_the_cast():
    c = Cast(3)
    r = c.roster()
    assert (r["slot"] == np.arange(c.n)).all() and len(c.species) == 17
    for s in c.species:
        k = c.slots(s["name"])
        assert (r["species"][k] == s["id"]).all() and len(k) <= s["capacity"]
        assert s["mesh"].startswith("/Game/Aquarium/Fish/")
        # the most a vertex moves: the bend and half a tail beat, or a wing tip
        reach = s["wave"].get("tip_half_amp") or 0.35 + sum(s["wave"]["half_amp"])
        assert s["wpo_cm"] >= 100 * reach * c.length[k].max()
    males = c.variant[c.slots("anthias")] == 1
    assert 0.07 < males.mean() < 0.13 and c.length[c.slots("anthias")][males].mean() > 0.085
    assert json.dumps(c.control_list())


def test_the_surface_is_where_the_scene_has_it(tmp_path):
    np.savez(tmp_path / "reef_sdf.npz", dist=np.ones((4, 4, 4)), origin=[-1.0, -1, -3], cell=1.0)
    for says, is_at in (({"surface_y": 2.0}, 2.0), ({}, 3.0)):
        (tmp_path / "reef.json").write_text(json.dumps({"features": [], **says}))
        assert Terrain.load(tmp_path).surface_y == is_at


def test_the_same_seed_is_the_same_hour(flat):
    def run(seed):
        w = World("", seed, terrain=flat)
        for n in range(400):
            if n == 100:
                w.event("fusiliers")
            w.step()
        return w.message(1, 1.0)
    assert run(4) == run(4) != run(5)


def watch(w: World, seconds: float, events) -> dict:
    """Every tick checked; what is only judged at the end is collected."""
    a, dt = w.animals, DT
    seen = dict(top=-9.0, rock=9.0, glass=-9.0, yaw=0.0, hop=0.0, phase=0.0, quiet=[], in_view=[], heading_at_rest=[], pops=0, ms=[], searched=[])
    events, was = list(events), None
    for n in range(int(seconds / dt)):
        if events and n % (25 * 60) == 60:
            w.event(events.pop(0))
        t = time.thread_time()               # the machine may be busy with something else
        w.step()
        message = w.message(n, w.t)
        seen["ms"].append(1000 * (time.thread_time() - t))
        seen["searched"].append(bool(w.school.due.any()))
        on = np.flatnonzero(a.active)
        nose = P.heading(a.yaw[on], a.pitch[on])
        p = a.pos[on, None] + BODY[:, None] * (a.L[on, None] * nose)[:, None]
        seen["rock"] = min(seen["rock"], w.terrain.sample(p)[0].min())
        seen["top"] = max(seen["top"], p[..., 1].max())
        seen["glass"] = max(seen["glass"], (a.pos[on, 2] + 0.5 * a.L[on]).max())
        if was:
            both = a.active & was["active"]
            for change in (a.active & ~was["active"], was["active"] & ~a.active):
                seen["pops"] += int(w.windows.sees(a.pos[change], 0.4 * a.L[change]).sum())
            seen["yaw"] = max(seen["yaw"], np.abs(wrap(a.yaw - was["yaw"]))[both & (a.state != ESCAPE) & ~a.dart].max())
            seen["hop"] = max(seen["hop"], np.linalg.norm(a.pos - was["pos"], axis=1)[both].max())
            seen["phase"] = max(seen["phase"], ((np.mod(a.phase - was["phase"], 1.0)) / (a.f_high * dt))[both].max())
        was = dict(active=a.active.copy(), yaw=a.yaw.copy(), pos=a.pos.copy(), phase=a.phase.copy())
        if n % 60 == 0:
            _, groups = P.unpack_state(P.unpack_header(message[:32]), message[32:])
            assert sum(len(g[2]) for g in groups) == w.cast.n + w.anemones.n
            assert all(np.isfinite(getattr(a, k)).all() for k in ("pos", "yaw", "pitch", "roll", "bend", "amp", "v"))
            small = on[a.L[on] < 0.3]
            seen["quiet"].append(float((a.v[small] < 1.2 * a.L[small]).mean()))
            seen["in_view"].append(w.report()["in_view"])
    return seen


@pytest.fixture(scope="module", params=["stand-in", "reef"])
def long_run(request, flat):
    scene = real_reef()
    if request.param == "reef" and scene is None:
        pytest.skip("the reef has not been built here")
    w = World(scene or "", 11, terrain=None if request.param == "reef" else flat)
    return w, watch(w, 25 * len(EVENTS) + 5, EVENTS)


def test_nothing_touches_rock_or_glass_and_nothing_pops(long_run):
    w, seen = long_run
    assert {name for _, name in w.programme.history} >= set(EVENTS) - {"cleaning"}
    assert seen["rock"] > 0
    assert seen["glass"] <= -0.3 + 1e-6
    assert seen["top"] < w.terrain.surface_y
    assert seen["pops"] == 0


def test_motion_is_continuous(long_run):
    _, seen = long_run
    assert seen["yaw"] < 0.30                       # radians a tick, calm: turning reef fish reach 730 degrees a second, 0.21
    assert seen["hop"] < 0.06                       # metres a tick: nobody teleports
    assert seen["phase"] <= 1.001                   # the beat never jumps ahead of its own rate


def test_the_tank_is_full_and_mostly_at_ease(long_run):
    w, seen = long_run
    assert 480 <= min(seen["in_view"]) and max(seen["in_view"]) <= 720
    assert np.mean(seen["quiet"]) > 0.4
    a, b = w.animals, w.brain
    for s in w.cast.species:
        if s["controller"] == "resident":
            k = w.cast.slots(s["name"])
            k = k[a.active[k] & np.isinf(b.guest_until[k]) & ~a.steered[k] & (k != b.client)]
            assert np.linalg.norm((a.base - b.home)[k][:, [0, 2]], axis=1).max() < 2 * s["range"] + 0.5, s["name"]


def quick(seen) -> tuple[float, float]:
    """(ms a tick over whole cycles, ms of a tick in which the schools look for their neighbours), the quickest quarter of each.

    Processor time, not elapsed time, and the quick end of it: where every core is shared and busy, the same work takes two or
    three times as many processor milliseconds. Whole cycles, because the work differs from tick to tick (every 2nd, 4th, 6th)."""
    ms, searched = np.array(seen["ms"]), np.array(seen["searched"])
    cycles = ms[:len(ms) // CYCLE * CYCLE].reshape(-1, CYCLE).mean(1)
    return float(np.percentile(cycles, 25)), float(np.percentile(ms[searched], 25))


def test_a_tick_fits_in_its_sixtieth(long_run):
    _, seen = long_run
    cycle, search = quick(seen)
    print(f"a tick {cycle:.2f} ms over whole cycles, {search:.2f} ms with the neighbour search; "
          f"all of them {np.median(seen['ms']):.2f} ms p50, {np.percentile(seen['ms'], 99):.2f} ms p99")
    assert cycle < 5 and search < 7


@pytest.mark.parametrize("kind", ["fusiliers", "trevally"])
def test_a_shoal_holds_together_but_not_in_step(flat, kind):
    w = World("", 2, terrain=flat)
    assert w.event(kind)
    p, a, rows = w.passes[0], w.animals, []
    for n in range(24 * 60):
        w.step()
        k = p.i[a.active[p.i]]
        if n > 240 and n % 30 == 0 and len(k) == len(p.i):
            gap = cKDTree(a.pos[k]).query(a.pos[k], k=2)[0][:, 1] / a.L[k]
            rows.append((np.median(gap), np.hypot(np.cos(a.yaw[k]).mean(), np.sin(a.yaw[k]).mean()), np.ptp(a.rate[k])))
    gap, together, turning = np.mean(rows, 0)
    assert 0.6 < gap < 1.3 and 0.6 < together < 0.999       # lengths to the nearest (Sosna 2019: 1.23 calm, 0.68 alarmed)
    assert turning > 0.05                           # at any moment some turn and some do not


def test_a_fright_sends_the_shoal_into_the_coral_and_it_comes_back_slowly(flat):
    w = World("", 6, terrain=flat)
    for _ in range(300):
        w.step()
    before = w.terrain.sample(w.animals.pos)[0]
    assert w.event("startle")
    hit = np.zeros(w.cast.n, bool)
    for n in range(90):                             # it runs through them from one end
        w.step()
        hit |= w.animals.state == ESCAPE
    k = np.flatnonzero(hit)
    assert len(k) > 20
    high = []
    for n in range(60 * 45):
        w.step()
        if n % 60 == 59:
            high.append(w.terrain.sample(w.animals.pos[k])[0].mean() / before[k].mean())
    assert min(high[:4]) < 0.5 and high[4] < 0.85 and max(high[25:]) > 0.75


def test_a_school_opens_round_a_shark_and_closes_behind_it(flat):
    """Nobody is told to: each flees the shark's body and copies its neighbours. A shark swum through the middle of a school."""
    w = World("", 4, terrain=flat)
    w.programme.next = {k: math.inf for k in EVENTS}
    assert w.event("fusiliers")
    p, a = w.passes[0], w.animals
    for n in range(9 * 60):
        w.step()
    k = p.i[a.active[p.i]]
    spread = lambda: np.percentile(np.linalg.norm(a.pos[k] - np.median(a.pos[k], axis=0), axis=1), 90)      # noqa: E731
    shark, before, middle = w.cast.slots("reef_shark")[0], spread(), np.median(a.pos[k], axis=0)
    way = np.array([1.0, 0.0, 0.0])
    a.place(np.array([shark]), middle - 3.5 * way, math.pi / 2, 0.8)
    a.steered[shark], a.pace[shark] = True, 0.8
    fled, nearest, wide = np.zeros(w.cast.n, bool), 9.0, 0.0
    for n in range(9 * 60):
        w.step()
        fled |= a.state == ESCAPE
        nearest, wide = min(nearest, np.linalg.norm(a.pos[k] - a.pos[shark], axis=1).min()), max(wide, spread())
    assert fled[k].mean() > 0.3 and nearest > 0.4 and wide > 1.15 * before
    a.active[shark] = False
    for n in range(15 * 60):
        w.step()
    k = k[a.active[k]]
    assert (a.state[k] == ESCAPE).mean() < 0.05 and spread() < 1.5 * before


def test_the_fish_ride_the_swell_that_is_sent():
    w = Water(np.random.default_rng(1))
    x, z = np.array([0.3, -4.0]), np.array([-2.0, -9.0])
    for n in range(1, 60 * 3600, 97):
        w.move(n * 97 * DT, 97 * DT)
        t = w.t
        dx, dz, amp, k, om, phase, *_ = np.float32(w.params(t)).astype(float)
        assert np.allclose(amp * np.cos(k * (dx * x + dz * z) - om * t + phase), w.sway(x, z), atol=2e-3)
    assert 0.35 * 0.27 - 0.01 <= w.height <= 0.271


class FakePass:
    """40 s on stage; the last few take 20 s more to go."""

    def __init__(self, t):
        self.ends = t + 60

    def going(self, w):
        return w.t >= self.ends - 20


class FakeWorld:
    def __init__(self, seed):
        self.t, self.rng, self.passes, self.log = 0.0, np.random.default_rng(seed), [], []
        self.night = SimpleNamespace(level=0.0, visits=dict.fromkeys(EVENTS, 1))


@pytest.mark.parametrize("kind", list(KINDS))
def test_a_visit_ends(flat, kind):
    """One that circles a point of its route would keep every other visitor away for good."""
    w = World(None, 5, terrain=flat)
    w.programme.next = {k: math.inf for k in EVENTS}
    for _ in range(3):
        while not w.programme.start(kind):
            pass
        w.programme.next[kind], p = math.inf, w.passes[-1]
        while w.passes:
            w.step()
            assert w.t < p.due + 20, f"{w.animals.active[p.i].sum()} {kind} still here"


def test_a_day_of_events_is_mostly_quiet():
    w = FakeWorld(3)
    p = Programme(w)

    def start(name):
        w.log.append((w.t, name))
        if name in KINDS:
            w.passes = [FakePass(w.t)]
        lo, hi = GAPS_MIN[name]
        p.next[name] = w.t + 60 * w.rng.uniform(lo, hi)
        return True
    p.start = start
    for s in range(24 * 3600):
        w.t = float(s)
        w.passes = [e for e in w.passes if e.ends > w.t]
        p.step()
    visits = [(t, n) for t, n in w.log if n in KINDS]
    gaps = np.diff([t for t, _ in visits])
    assert gaps.min() >= 40 + QUIET_S - 1
    assert 1 - 40 * len(visits) / 86400 > 0.6
    count = {k: sum(n == k for _, n in visits) for k in KINDS}
    assert all(count.values()) and count["shark"] < count["trevally"] < count["fusiliers"]


def test_terrain(tmp_path, caplog):
    assert len(Terrain.load(tmp_path).features) > 5 and "stand-in" in caplog.text
    g = np.stack(np.meshgrid(*[np.arange(12) * 0.5 - 3] * 3, indexing="ij"), -1)
    np.savez(tmp_path / "reef_sdf.npz", dist=(g[..., 1] + 0.25 * g[..., 0]).astype(np.float32), origin=np.full(3, -3.0), cell=0.5)
    (tmp_path / "reef.json").write_text(json.dumps({"features": [{"kind": "crest", "pos": [0, 1, -1], "radius": 1}]}))
    t = Terrain.load(tmp_path)
    d, n = t.sample(np.array([[0.2, 0.7, -0.3], [40.0, 0.8, 0]]))
    assert d == pytest.approx([0.75, 2.0], abs=1e-5) and n[1] == pytest.approx([0, 1, 0], abs=1e-3)
    assert n[0] == pytest.approx(np.array([0.25, 1, 0]) / math.hypot(1, 0.25), abs=1e-4)


def test_the_runner(tmp_path):
    r, got = WorldRunner(tmp_path, 1), []
    r.on_state(lambda m: got.append((r.now(), P.unpack_header(m[:32]), m)))
    r.start()
    try:
        with pytest.raises(ValueError, match="no event"):
            r.event("kraken")
        deadline = time.time() + 40
        while (len(got) < 150 or "tick" not in r.status()) and time.time() < deadline:
            time.sleep(0.05)
        r.event("fusiliers")
        times = np.array([h.time for _, h, _ in got])
        assert len(got) >= 150 and np.allclose(np.diff(times)[-60:], 1 / 60, atol=1e-6)
        assert all(-0.02 < now - h.time < 0.6 for now, h, _ in got[-60:])
        epoch, rows = r.roster()
        assert epoch == got[-1][1].epoch and len(rows) == r.status()["animals"]
        _, groups = P.unpack_state(got[0][1], got[0][2][32:])
        assert (groups[0][2]["flags"] & P.TELEPORT).all()
        os.kill(r.status()["pid"], signal.SIGKILL)              # it comes back by itself
        n, deadline = len(got), time.time() + 40
        while len(got) < n + 30 and time.time() < deadline:
            time.sleep(0.05)
        assert len(got) >= n + 30 and r.status()["restarts"] == 1 and got[-1][1].time > got[n - 1][1].time
    finally:
        r.stop()
    assert not r.status()["running"]
    with pytest.raises(RuntimeError):
        r.event("shark")
