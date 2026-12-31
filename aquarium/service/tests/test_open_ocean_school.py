"""The school of the open ocean: that it swims as fish do, that nothing carries it, and that what spreads spreads from fish to fish."""
import math

import numpy as np
import pytest

from aquarium.service import protocol as P
from aquarium.service.world.open_ocean_school import AGAIN_S, CALM, ROLL_S, School

DT = 1 / 60


@pytest.fixture(scope="module")
def school():
    s = School({"count": 1500, "shy": 0.0}, 4)
    s.settle(25)
    return s


def shark(x, y, z, way, speed=1.0):
    way = np.asarray(way, float) / np.linalg.norm(way)
    return np.array([[x, y, z, *way, 1.05, .23, speed, 1.0]])


def test_every_fish_moves_along_its_nose_and_turns_no_faster_than_it_can(school):
    s = school
    for _ in range(60):
        p, h = s.p.copy(), s.h.copy()
        s.step(DT)
        went = (s.p - p) / DT
        assert np.abs(went - s.h * s.v[:, None]).max() < .02                      # float32 metres over a sixtieth of a second
        turned = np.arccos(np.clip((h * s.h).sum(1), -1, 1)) / DT
        assert turned.max() < s.row["bolt"] * 1.05
        assert np.median(turned) < s.row["turn"]


def test_they_keep_their_room_and_stay_one_school(school):
    r = school.report()
    assert .55 < r["nearest"] < 1.0 and r["closest_1pc"] > .25
    assert r["farthest"] < 7
    assert school.p[:, 1].max() < school.surface - .1


def test_a_start_runs_from_fish_to_fish_and_dies_or_tires():
    s = School({"count": 1500, "shy": 0.0}, 4)
    s.settle(15)
    s.startle(int(np.argmin(((s.p - np.median(s.p, 0)) ** 2).sum(1))), 1.0)
    first = s.p.copy()
    lit, reach, src = [], [], None
    for _ in range(90):
        s.step(DT)
        now = s.rest < DT * 1.5
        if src is None and now.any():
            src = first[now][0]
        if now.any():
            reach.append(np.percentile(np.linalg.norm(s.p[now] - src, axis=1), 80))
        lit.append(int((s.rest < ROLL_S).sum()))
    assert max(lit) > 150                                                         # it ran
    assert lit[3] < 60                                                            # not all at once
    assert max(reach) > 1.2
    assert (s.rest < AGAIN_S).sum() <= s.n                                        # and nobody twice within its rest
    assert lit[-1] < max(lit) / 2


def test_they_open_for_a_shark_and_close_behind_it():
    s = School({"count": 1500, "shy": 0.0}, 4)
    s.settle(20)
    mid = np.median(s.p, 0)
    hole = []
    for k in range(int(8 / DT)):
        x = mid[0] - 4 + k * DT
        T = shark(x, mid[1], mid[2], [1, 0, 0])
        s.step(DT, T)
        d = s.p - T[0, :3]
        beside = np.abs(d[:, 0]) < .6
        if abs(x - mid[0]) < 1:
            hole.append(np.percentile(np.hypot(d[beside, 1], d[beside, 2]), 1))
    assert s.touched < 60                                                         # its skin met hardly anybody (fish times ticks)
    assert np.median(hole) > .5                                                   # a hole beside it, wider than its body
    s.settle(12)
    r = s.report()
    assert r["nearest"] < 1.0 and r["farthest"] < 8


def test_the_same_whatever_the_threads():
    a, b = School({"count": 900}, 7), School({"count": 900}, 7, threads=3)
    for s in (a, b):
        s.settle(3)
    assert np.array_equal(a.p, b.p) and np.array_equal(a.roll, b.roll)


def test_the_record_says_what_protocol_says(school):
    s = school
    rec = np.zeros(s.n, P.REC)
    s.write(rec)
    want = P.records(s.p, s.yaw(), s.pitch(), s.roll, s.phase, np.zeros(s.n), s.amp, np.zeros(s.n), s.bend, np.zeros((s.n, 3)), 0)
    assert np.abs(rec["p"] - want["p"]).max() < .01
    q, w = rec["q"].astype(float), want["q"].astype(float)
    assert np.minimum(np.abs(q - w).max(1), np.abs(q + w).max(1)).max() <= 12
    assert np.abs(rec["amp"].astype(int) - want["amp"].astype(int)).max() <= 1


def test_nobody_sees_through_the_thick_of_it():
    """Straight sight lines through the middle of 6,000 fish: hardly one that meets no fish. (A fish as a rod .13 of its length thick.)"""
    s = School({"count": 6000}, 2)
    s.settle(20)
    mid, rng = np.median(s.p, 0), np.random.default_rng(0)
    clear = 0
    for _ in range(200):
        at = s.p[rng.integers(s.n)] * .3 + mid * .7                                # through the inner third, along z as a viewer looks
        rel = s.p[:, :2] - at[:2]
        nose = s.h[:, :2]
        k = np.clip(-(rel * nose).sum(1) / np.maximum((nose ** 2).sum(1), 1e-6), -.38 * s.L, .42 * s.L)
        clear += not (np.linalg.norm(rel + k[:, None] * nose, axis=1) < .065 * s.L).any()
    assert clear < 200 * .2


def test_a_calm_fish_that_goes_as_another_goes_still_swims_by_itself():
    """Those who look for themselves at every third turn only: they are many, they keep their room, and they turn no quicker than the rest."""
    s = School({"count": 3000, "shy": 0.0}, 5)
    s.settle(20)
    calm = s.calm_in == CALM
    assert .3 < calm.mean() < .98
    turned = []
    for _ in range(30):
        h = s.h.copy()
        s.step(DT)
        turned.append(np.arccos(np.clip((h * s.h).sum(1), -1, 1)) / DT)
    turned = np.mean(turned, 0)
    assert np.median(turned[calm]) <= 1.1 * np.median(turned[~calm])
    assert np.percentile(s.near[calm] / s.L[calm], 1) > .25


def test_a_hungry_shark_rushes_through_and_is_then_fed():
    from aquarium.tools.open_ocean_sharks import Sharks
    s = School({"count": 2500, "shy": 0.0}, 4)
    s.settle(10)
    hunt = Sharks(1, 3, s.surface, s.row["water"], seed=3)
    one = hunt.all[0]
    one.hunger, quick, lit, nearest = 1.05, 0.0, 0, 9.0
    for n in range(90 * 60):
        hunt.step(DT, s)
        s.step(DT, hunt.hunters())
        quick, lit = max(quick, one.speed), max(lit, int((s.rest < ROLL_S).sum()))
        nearest = min(nearest, float(np.linalg.norm(s.p - one.pos, axis=1).min()))
        if one.rushes and not one.rush:
            break
    assert one.rushes == 1 and one.hunger < .1                                    # it went, by itself, and that was that
    assert quick > 1.7 and lit > .15 * s.n and nearest < 1.2                      # quick, close, and the school lit up
    assert s.touched < 3000                                                       # fish times ticks


def test_there_is_room_beside_each_fish_for_one_more():
    """The free place that the record's `k` tells: further from the others than chance would have it, near its own fish, slow, and the same in the record."""
    from scipy.spatial import cKDTree
    from aquarium.service.world.open_ocean_school import BESIDE, KEEP_M
    s = School({"count": 3000, "shy": 0.0}, 6)
    s.settle(20)
    off = np.linalg.norm(s.place, axis=1) / s.L
    assert off.max() < BESIDE * 1.02 and np.median(off) > .3

    def crowded(place):                                                         # the share of second fish whose middle line is within a body's width of somebody's
        all_p, all_h = np.r_[s.p, s.p + place], np.r_[s.h, s.h]
        i = np.arange(s.n, 2 * s.n)
        near = cKDTree(all_p).query(all_p[i], 12)[1][:, 1:]
        gap = np.full(s.n, 9.0)
        for m in range(near.shape[1]):
            for a in np.linspace(-.4, .4, 5):
                for b in np.linspace(-.4, .4, 5):
                    gap = np.minimum(gap, np.linalg.norm(all_p[i] + a * .19 * all_h[i] - all_p[near[:, m]] - b * .19 * all_h[near[:, m]], axis=1))
        return (gap < .10 * .19).mean()
    way = np.random.default_rng(0).normal(size=(s.n, 3))
    assert crowded(s.place) < .8 * crowded(way / np.linalg.norm(way, axis=1)[:, None] * (off * s.L)[:, None])
    rec = np.zeros(s.n, P.REC)
    s.write(rec)
    said = rec["k"] / 127 * KEEP_M                                              # along the engine's axes: -z, x, y
    assert np.abs(np.stack([said[:, 1], said[:, 2], -said[:, 0]], 1) - s.place).max() < .002
    was, moved = s.place.copy(), []
    for _ in range(60):
        s.step(DT)
    moved = np.linalg.norm(s.place - was, axis=1)
    assert np.median(moved) < .06                                               # m in a second


# ---- the cabins that somebody looks out of: a pair of windows that stand in the open water, as a record's `around` puts them

PAIR = [{"eye": [x * 5.0205, -.3, -.9795], "ll": [x * 4.2426 - .5834, -.464, -1.7574 - x * -.5834], "lr": [x * 4.2426 + .5834, -.464, -1.7574 + x * -.5834],
         "ul": [x * 4.2426 - .5834, .464, -1.7574 - x * -.5834]} for x in (-1, 1)]


def test_the_eye_and_the_glass_are_a_cabin():
    from aquarium.service.world.open_ocean import cabins
    from aquarium.service.world.open_ocean_school import _off
    c = cabins([*PAIR, PAIR[0]])
    assert c.shape == (2, 8) and (cabins([{**v, "eye": [0, 0, 9]} for v in PAIR[::-1]]) == c).all() and cabins(None).shape == (0, 8)       # the same glass is one cabin, whoever looks
    for v in PAIR:
        ll, lr, ul, eye = (np.array(v[k], float) for k in ("ll", "lr", "ul", "eye"))
        mid, into = (lr + ul) / 2, np.cross(ul - ll, lr - ll) / np.linalg.norm(ul - ll) / np.linalg.norm(lr - ll)
        near = [_off(*p, c[0 if v is PAIR[0] else 1]) for p in (mid, eye, mid + .5 * into, ul + .3 * into)]
        assert np.allclose([n[0] for n in near[::2]] + [near[3][0]], [0, .5, .3], atol=2e-3) and near[1][0] < -.05 and np.allclose(near[2][1:], into, atol=2e-3)


def test_no_shark_comes_through_a_glass_however_it_heads_for_it():
    from aquarium.service.world.open_ocean import cabins
    from aquarium.service.world.open_ocean_school import _off
    from aquarium.tools.open_ocean_sharks import HULL, Sharks
    rng, passed = np.random.default_rng(1), []
    for k in range(16):
        c = cabins(PAIR[:1])
        hunt = Sharks(1, k, 2.2, (-3.7, 3.7, -9.0, -3.0), depth=(.8, 4.4), seed=k, cabins=c)
        s, turn = hunt.all[0], rng.uniform(-math.pi, math.pi)
        c[0, :5] = *(s.pos - s.A[:, 2] * rng.uniform(3.5, 6)), math.cos(turn), math.sin(turn)        # right ahead of it, seen from anywhere round it
        if k % 3 == 0:                                                      # and some of them in a rush
            s.hunger, s.rush, s.spends, s.keen = 1.1, 2.8, .25, True
        assert (s.cabins == c).all()
        passed.append(min(min(_off(*p, c[0])[0] for p in s.body(HULL)) for _ in range(420) if hunt.step(1 / 60) is None))
    assert min(passed) > .03 and hunt.touched == 0 and min(passed) < 1.0, passed            # never in it, and near enough to be worth seeing


def test_no_fish_swims_into_a_cabin():
    from aquarium.service.world.open_ocean import cabins
    from aquarium.service.world.open_ocean_school import _off
    c = cabins(PAIR)
    c[:, [0, 2]] = [[-1.5, -5.0], [1.5, -6.5]]                              # in the thick of their water, where they cannot but meet them
    s = School({"count": 2500}, 4, cabins=c)
    s.settle(8)                                                             # some may begin inside
    inside = 0
    for _ in range(600):
        s.step(1 / 60)
        inside += sum(_off(*p, k)[0] < 0 for k in c for p in s.p[np.linalg.norm(s.p - k[:3], axis=1) < 1.2].astype(float))
    assert inside == 0
