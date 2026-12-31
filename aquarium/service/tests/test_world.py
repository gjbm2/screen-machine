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
from aquarium.service.world.brain import OUTING_REACH
from aquarium.service.world.cast import Cast
from aquarium.service.world.programme import ALWAYS_ABOUT, GAPS_MIN, QUIET_S, SIZES, Programme
from aquarium.service.world.runner import WorldRunner
from aquarium.service.world.school import ESCAPE
from aquarium.service.world.sim import DT, World
from aquarium.service.world.streams import KINDS, plan
from aquarium.service.world.terrain import Terrain, stand_in
from aquarium.service.world.water import Water

VISITS = tuple(k for k in GAPS_MIN if k in KINDS)
BODY = np.array([0.47, 0.25, 0.0, -0.25, -0.45])
# two televisions on one wall, seen from the middle of the room
TWO = [{"eye": [-1.736, -0.176, 3.196], "ll": [-4.504, -0.7425, 0.0], "lr": [-1.864, -0.7425, 0.0], "ul": [-4.504, 0.7425, 0.0]},
       {"eye": [1.448, -0.176, 3.196], "ll": [1.864, -0.7425, 0.0], "lr": [4.504, -0.7425, 0.0], "ul": [1.864, 0.7425, 0.0]}]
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
    assert (r["slot"] == np.arange(c.n)).all() and len(c.species) == 19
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
    events, was, last = list(events), None, int(seconds / dt)
    for n in range(12 * 60 * 60):
        if events and n % (25 * 60) == 60:
            name = events.pop(0)
            if not w.event(name) and name != "cleaning":    # those who would come are on already: later
                events.append(name)
        w.programme.next = dict.fromkeys(w.programme.next, 1e9)         # nobody comes of its own accord, or it is never empty
        if not events and n > last and not w.passes:
            break
        t = time.thread_time()               # the machine may be busy with something else
        w.step()
        message = w.message(n, w.t)
        seen["ms"].append(1000 * (time.thread_time() - t))
        seen["searched"].append(bool(w.school.due.any()))
        on = np.flatnonzero(a.active)
        nose = P.heading(a.yaw[on], a.pitch[on])
        p = a.pos[on, None] + BODY[:, None] * (a.L[on, None] * nose)[:, None]
        seen["rock"] = min(seen["rock"], w.terrain.sample(p[~w.school.sits[on]])[0].min())     # who sits on corals: test_hawkfish.py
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
            assert sum(len(g[2]) for g in groups) == w.cast.n + sum(len(s.rows(0)) for s in w.settled)
            assert all(np.isfinite(getattr(a, k)).all() for k in ("pos", "yaw", "pitch", "roll", "bend", "amp", "v"))
            small = on[(a.L[on] < 0.3) & ~a.steered[on]]    # those who live here: a school that swims by is on its way
            seen["quiet"].append(float((a.v[small] < 1.2 * a.L[small]).mean()))
            seen["in_view"].append(w.report()["in_view"])
    return seen


@pytest.fixture(scope="module", params=["stand-in", "reef"])
def long_run(request, flat):
    scene = real_reef()
    if request.param == "reef" and scene is None:
        pytest.skip("the reef has not been built here")
    w = World(scene or "", 11, TWO if request.param == "reef" else None, terrain=None if request.param == "reef" else flat)
    return w, watch(w, 25 * len(EVENTS) + 5, EVENTS)


def test_nothing_touches_rock_or_glass_and_nothing_pops(long_run):
    w, seen = long_run
    assert {name for _, name in w.programme.history} >= set(EVENTS) - {"cleaning", "boat"} and not w.passes     # a boat comes only where there is a boat.json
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
    assert 480 <= min(seen["in_view"]) and max(seen["in_view"]) <= 1720
    assert np.mean(seen["quiet"]) > 0.4
    a, b = w.animals, w.brain
    for s in w.cast.species:
        if s["controller"] == "resident":
            k = w.cast.slots(s["name"])
            k = k[a.active[k] & np.isinf(b.guest_until[k]) & ~a.steered[k] & (k != b.client)]
            assert np.linalg.norm((a.base - b.home)[k][:, [0, 2]], axis=1).max() < 1.15 * OUTING_REACH * s["range"] + 0.5, s["name"]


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
    assert w.programme._visit(kind)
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
    for n in range(60 * 60):                        # a frightened cloud stays low for about a minute
        w.step()
        if n % 60 == 59:
            high.append(w.terrain.sample(w.animals.pos[k])[0].mean() / before[k].mean())
    assert min(high[:4]) < 0.5 and high[4] < 0.85 and max(high[25:]) > 0.65       # 0.70 to 0.94 over six seeds and two casts


def test_a_school_opens_round_a_shark_and_closes_behind_it(flat):
    """Nobody is told to: each flees the shark's body and copies its neighbours. A shark swum through the middle of a school."""
    w = World("", 4, terrain=flat)
    w.programme.next = {k: math.inf for k in EVENTS}
    assert w.programme._visit("fusiliers")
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
    for n in range(19 * 60):                        # Bartashevich: 5 to 18 s
        w.step()
    k = k[a.active[k]]
    assert (a.state[k] == ESCAPE).mean() < 0.05 and spread() < 1.5 * before


@pytest.mark.parametrize("views", [None, TWO, TWO[:1], TWO[1:]], ids=["one", "two", "left", "right"])
def test_there_is_a_way_through_for_everybody_whatever_the_windows(views):
    scene = real_reef()
    if scene is None:
        pytest.skip("the reef has not been built here")
    w = World(scene, 1, views)
    for kind, k in KINDS.items():
        size, stops = float(w.animals.L[w.cast.slots(k["species"])].max()), k.get("pause", (None, 0, 0))
        for mood in {None if stops[1] < 1 else stops[0], stops[0] if stops[1] else None}:
            found = [plan(w.rng, kind, w.terrain, w.windows, size, mood) for _ in range(12)]
            assert any(found), (kind, mood)


@pytest.mark.parametrize("count", [130, 300, 1000])
def test_a_big_school_keeps_its_spacing_whatever_its_size(flat, count):
    w = World("", 5, terrain=flat)
    w.programme.next = {k: math.inf for k in EVENTS}
    p, a, rows, was, rock = w.programme._visit("river", count=count), w.animals, [], None, 9.0
    assert p.n == count
    while w.passes:
        w.step()
        assert w.t < p.due + 25, f"{a.active[p.i].sum()} still here"
        now = a.active[p.i].copy(), a.pos[p.i].copy()
        if was is not None:
            for change in (now[0] & ~was[0], was[0] & ~now[0]):
                assert not change.any() or not w.windows.sees(a.pos[p.i][change], 0.4 * a.L[p.i][change]).any()     # nobody pops
            both = now[0] & was[0]
            assert not both.any() or np.linalg.norm(now[1] - was[1], axis=1)[both].max() < 0.06
        was = now
        k = p.i[now[0]]
        if w.tick % 30 == 0 and len(k) > 0.6 * count:
            nose = P.heading(a.yaw[k], a.pitch[k])
            rock = min(rock, w.terrain.distance(a.pos[k, None] + BODY[:, None] * (a.L[k, None] * nose)[:, None]).min())
            d = cKDTree(a.pos[k]).query(a.pos[k], k=2)[0][:, 1] / a.L[k]
            near = cKDTree(a.pos[k]).query(a.pos[k], k=20)[1]
            rows.append((np.median(d), np.percentile(d, 1), np.linalg.norm(nose[near].mean(1), axis=1).mean(), np.linalg.norm(nose.mean(0))))
    space, tight, local, order = np.mean(rows, 0)
    print(count, "spacing %.2f, 1%% %.2f, order among neighbours %.2f, of all %.2f, rock %.3f" % (space, tight, local, order, rock))
    assert rock > 0 and 1.0 < space < 1.4 and tight > 0.4 and 0.85 < local < 0.995 and order > 0.7


def test_a_school_too_wide_for_its_boxes_gets_larger_ones():
    """One fish far off, or a school pulled long: nobody shares a last box with the crowd, and every neighbour is still found."""
    from aquarium.service.world import shoal_core as core
    rng, n, cell = np.random.default_rng(3), 900, 0.2
    p = np.r_[rng.uniform(0, 3, (n - 1, 3)) + [30, 0, 0], [[0.0, -9, -20]]]
    start, order, key = np.zeros(4000, np.int64), np.zeros(n, np.int64), np.zeros(n, np.int64)
    lo, dim, wide = core.grid(np.arange(n), p, cell, start, order, key)
    boxes = int(dim.prod())
    assert wide > cell and boxes < len(start) and start[boxes] == n and sorted(order) == list(range(n))
    at = ((p - lo) / wide).astype(int)
    assert (at < dim).all() and (key == (at[:, 0] * dim[1] + at[:, 1]) * dim[2] + at[:, 2]).all()       # everyone in the box of its place
    pairs = cKDTree(p).query_pairs(cell, output_type="ndarray")
    assert len(pairs) and (abs(at[pairs[:, 0]] - at[pairs[:, 1]]) <= 1).all()                           # neighbours: this box or the next
    small = core.grid(np.arange(n - 1), p, 0.5, start, order, key)
    assert small[2] == 0.5                                                                              # where it fits, nothing changes


def test_a_feeding_school_drifts_by_close_behind_the_glass(flat):
    """Slowly and near, and still behind the glass: nobody is ever seen larger than life."""
    w = World("", 4, terrain=flat)
    w.programme.next = {k: math.inf for k in EVENTS}
    assert w.event("near_school")
    p, a, near = w.passes[-1], w.animals, 0.0
    assert p.kind == "drift" and SIZES["drift"][0] <= p.n <= SIZES["drift"][1]
    while w.passes:
        w.step()
        k = p.i[a.active[p.i]]
        assert w.t < p.due + 25 and (a.pos[k, 2] <= a.z_most[k] + 0.02).all()
        near += w.dt * ((-a.pos[k, 2] < 1.4) & w.windows.sees(a.pos[k], 0.0)).sum() / p.n
    assert near > 5, f"each {near:.1f} s in the picture close by"


def test_a_big_school_opens_for_a_shark(flat):
    w = World("", 5, terrain=flat)
    w.programme.next = {k: math.inf for k in EVENTS}
    p, a = w.programme._visit("river", count=1000), w.animals
    for _ in range(int((p.route.length * 0.55 + 4) / p.pace * 60)):
        w.step()
    k = p.i[p.live]
    middle = np.median(a.pos[k], axis=0)
    shark = w.cast.slots("reef_shark")
    a.place(shark, middle + [0, 0, -4.0], math.pi, 0.8)      # towards the glass, through its side
    a.steered[shark], a.pace[shark] = True, 0.8
    nearest, lit = 9.0, 0
    for _ in range(7 * 60):
        w.step()
        k = p.i[p.live]
        nose = P.heading(a.yaw[shark], a.pitch[shark])
        body = a.pos[shark] + np.linspace(-0.45, 0.45, 9)[:, None] * a.L[shark] * nose
        nearest, lit = min(nearest, np.linalg.norm(a.pos[k][:, None] - body, axis=-1).min()), max(lit, int((p.alarm > 0).sum()))
    print("nearest %.2f m, alarmed at once %d" % (nearest, lit))
    assert nearest > 0.35 and lit > 60
    a.active[shark] = False


def test_a_crowd_of_hunters_does_not_fling_a_big_school_away(flat):
    """Each trevally of a passing shoal once made the fish near it so many times faster: sixty of them, and one left for the stars."""
    w = World("", 5, terrain=flat)
    w.programme.next = {k: math.inf for k in EVENTS}
    p, a = w.programme._visit("river", count=300), w.animals
    for _ in range(int((p.route.length * 0.5 + 3) / p.pace * 60)):
        w.step()
    k, many = p.i[p.live], w.cast.slots("trevally")[:60]
    at = np.median(a.pos[k], axis=0) + w.rng.normal(0, 0.4, (60, 3))
    a.place(many, np.minimum(at, [99, w.terrain.surface_y - 0.5, -1]), math.pi, 1.0)
    a.steered[many], a.pace[many], w.school.menace[many] = True, 1.0, 1.0
    for _ in range(4 * 60):
        w.step()
        k = p.i[p.live]
        assert a.v[k].max() < 8 * a.L[k].max() and np.isfinite(a.pos[k]).all()


def test_a_school_hangs_in_the_open_and_goes(flat):
    w = World("", 5, terrain=flat)
    w.programme.next = {k: math.inf for k in EVENTS}
    p = w.programme._visit("far school", count=400)
    p.stay, most = 60.0, 0
    while w.passes:
        w.step()
        most = max(most, int(p.round.sum()))
        assert w.t < p.due + 25
    assert most > 0.85 * p.n


def test_a_way_for_every_kind_is_waiting(flat):
    w = World("", 7, terrain=flat)
    for _ in range(6000):
        w.programme.ways.step()
    assert set(w.programme.ways.ready) == set(KINDS) and not w.programme.ways.missing()


def test_a_cloud_draws_in_when_it_is_uneasy(flat):
    w = World("", 6, terrain=flat)
    w.programme.next = {k: math.inf for k in EVENTS}
    g = w.cast.group[w.cast.slots("anthias")[0]]
    for _ in range(40):
        w.brain.clouds()
    bold = w.brain.ease[g]
    w.school.shy[w.brain.groups[g]] = 1.0
    for _ in range(10):
        w.brain.clouds()
    assert bold > 0.65 and w.brain.ease[g] < 0.4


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

    def __init__(self, t, kind):
        self.ends, self.kind = t + 60, kind

    def going(self, w):
        return w.t >= self.ends - 20


class FakeWorld:
    def __init__(self, seed):
        self.t, self.rng, self.passes, self.log = 0.0, np.random.default_rng(seed), [], []
        self.night = SimpleNamespace(level=0.0, visits=dict.fromkeys(EVENTS, 1))
        self.boat = SimpleNamespace(there=False, headline=False)


@pytest.mark.parametrize("kind", list(KINDS))
def test_a_visit_ends(flat, kind):
    """One that circles a point of its route would keep every other visitor away for good."""
    w = World(None, 5, terrain=flat)
    w.programme.next = {k: math.inf for k in EVENTS}
    for _ in range(3):
        while not w.programme.start(kind, by_hand=True):
            pass
        w.programme.next[kind], p = math.inf, w.passes[-1]
        while w.passes:
            w.step()
            assert w.t < p.due + 20, f"{w.animals.active[p.i].sum()} {kind} still here"


def test_a_day_of_events_schools_all_day_and_other_visitors_rare():
    w = FakeWorld(3)
    p = Programme(w)
    p.ways.step = lambda: None

    def start(name):
        w.log.append((w.t, name))
        if name in VISITS:
            w.passes.append(FakePass(w.t, name))
        lo, hi = GAPS_MIN[name]
        p.next[name] = w.t + 60 * w.rng.uniform(lo, hi)
        return True
    p.start = start
    for s in range(24 * 3600):
        w.t = float(s)
        w.passes = [e for e in w.passes if e.ends > w.t]
        p.step()
    schools = np.diff([t for t, n in w.log if n == "fusiliers"])
    assert schools.max() <= 60 * GAPS_MIN["fusiliers"][1] + 1, "the other visitors never keep the schools away"
    visits = [(t, n) for t, n in w.log if n in VISITS and n not in ALWAYS_ABOUT]
    gaps = np.diff([t for t, _ in visits])
    assert gaps.min() >= 40 + QUIET_S - 1
    assert 1 - 40 * len(visits) / 86400 > 0.6
    count = {k: sum(n == k for _, n in visits) for k in VISITS if k not in ALWAYS_ABOUT}
    assert all(count.values()) and count["shark"] < count["trevally"]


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
