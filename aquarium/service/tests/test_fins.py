"""Bodies that row and hover (aquarium/service/world/fins.py), tried on the four kinds of fins_kinds.py: they hold a place, turn, back, rise, tip and dart by
their own fins, touch the solids seldom and never pass through them, and no reflex shakes."""
from __future__ import annotations

import time

import numpy as np
import pytest

from aquarium.service.tests import fins_kinds as FK
from aquarium.service.world import fins as FN
from aquarium.service.world import solids as SO

DT = 1 / 120
KINDS = ("clown", "mbuna", "discus", "ryukin")
PLACES = {"ahead": (0, 0, -1), "right": (1, 0, 0), "behind": (0, 0, .7), "above": (0, .8, 0), "below": (0, -.8, 0), "up and right": (.7, .6, -.3)}
TURNS = ((30, 0), (90, 0), (180, 0), (150, 1))
#                  how far off its place it hangs, lengths (beside it, up to .55: it cannot shift sideways, and go_to lets it be there); its roll there, degrees; within 12 degrees of a turn of 90, of one of 150 in fright, seconds;
#                  lengths darted in half a second; its nose when it is asked for 35 degrees down
WANTED = {"clown": (.20, 4, 1.7, 1.1, 1.2, -20), "mbuna": (.30, 4, 1.7, 1.1, 1.7, -20), "discus": (.35, 4, 4.4, 4.0, .3, -15), "ryukin": (.35, 6, 1.2, 1.6, .3, -18)}


def nose(b):
    f = -b.R[:, :, 2]
    return np.stack([np.arctan2(f[:, 0], -f[:, 2]), np.arcsin(np.clip(f[:, 1], -1, 1)), np.arcsin(np.clip(b.R[:, 1, 0], -1, 1))], 1)


@pytest.fixture(scope="module")
def tried():
    """Every kind at every case at once, nine seconds: a fish a case."""
    m, t = len(PLACES), len(TURNS)
    n = m + t + 3                                                    # and one that tips, one that darts, one that rests with its fins folded
    b = FK.school(n)
    X0, L, first = b.X.copy(), b.L, np.arange(4) * n
    case = np.arange(4 * n) % n
    to = X0 + np.tile(np.array(list(PLACES.values()) + [(0, 0, 0)] * (t + 3), float), (4, 1)) * L[:, None]
    at = np.nonzero(case < m)[0]
    b.stay[case >= m] = True
    b.face[:] = np.tile(np.radians([0] * m + [d for d, _ in TURNS] + [0, 0, 0]), 4)
    b.urgent[:] = np.tile([0] * m + [u for _, u in TURNS] + [0, 1, 0], 4)
    b.tip[first + m + t] = np.radians(-35)
    dart = first + m + t + 1
    b.stay[dart], b.want[dart, 2] = False, -b.K[:, FN.COL["fastest"]] * L[dart]
    b.folded[first + n - 1] = True
    X, Q, U = [], [], []
    for q in range(int(9 / DT)):
        if q % 6 == 0:
            b.go_to(to[at], who=at)
        b.step(DT)
        X.append((b.X - X0) / L[:, None]), Q.append(nose(b)), U.append(b.controls())
    return dict(X=np.array(X), Q=np.degrees(np.unwrap(np.array(Q), axis=0)), U=np.array(U), to=(to - X0) / L[:, None], n=n, m=m, t=t)


@pytest.mark.parametrize("k", range(4), ids=KINDS)
def test_it_does_what_its_kind_does(tried, k):
    off, roll, quarter, fright, dash, down = WANTED[KINDS[k]]
    n, m, t = tried["n"], tried["m"], tried["t"]
    X, Q = tried["X"][:, k * n:(k + 1) * n], tried["Q"][:, k * n:(k + 1) * n]
    late = slice(int(-1.5 / DT), None)
    for i, name in enumerate(PLACES):
        gone = np.linalg.norm(X[late, i] - tried["to"][k * n + i], axis=1).mean()
        assert gone < (.55 if "right" in name else off), f"{name}: {gone:.2f} lengths off"
        assert np.abs(Q[late, i, 2]).mean() < roll, name
        assert np.abs(Q[late, i, 1]).mean() < 12, name
    back = Q[:, list(PLACES).index("behind"), 0]
    assert np.abs(back).max() < 25                                    # it backed: it did not turn round to go there
    within = lambda i, d: np.argmax(np.abs(np.abs(Q[:, i, 0]) - d) < 12) * DT if (np.abs(np.abs(Q[:, i, 0]) - d) < 12).any() else 99     # noqa: E731
    assert within(m + 1, 90) < quarter and within(m + 3, 150) < fright
    for i, (d, _) in enumerate(TURNS):
        assert abs(np.abs(Q[late, m + i, 0]).mean() - d) < 10, f"a turn of {d}"
        assert np.abs(Q[:, m + i, 0]).max() < d + 30, f"a turn of {d} goes past"
        assert np.abs(Q[:, m + i, 2]).max() < 35, f"a turn of {d} rolls it"
    assert Q[late, m + t, 1].mean() < down
    assert -X[int(.5 / DT), m + t + 1, 2] > dash
    assert np.linalg.norm(X[-1, n - 1]) < .5                           # folded, it only lies there


def test_it_settles_whichever_way_its_place_lies():
    """Twelve of each kind, each with its place a length off or less in another direction and its fins at another point of their beat: none goes on circling it."""
    m = 12
    b = FK.school(m)
    L, way = b.L[:, None], np.tile(np.arange(m) * 2 * np.pi / m, 4)
    to = b.X + np.stack([np.sin(way), .4 * np.sin(3 * way), -np.cos(way)], 1) * L * np.tile([1.0, .7], 2 * m)[:, None]
    off = []
    for q in range(int(14 / DT)):
        if q % 6 == 0:
            b.go_to(to)
        b.step(DT)
        off.append(np.linalg.norm(b.X - to, axis=1) / b.L)
    off = np.array(off[-int(4 / DT):]).reshape(-1, 4, m)
    assert off.max() < .8, np.round(off.max(0), 2)
    assert np.ptp(off, axis=0).max() < .3, np.round(np.ptp(off, axis=0), 2)


def test_no_reflex_shakes(tried):
    shakes = FN.chatter(tried["U"][int(1 / DT):])
    # (a reflex that follows a tail of 7.5 beats a second turns back 15 times a second at most twice over: .25. One that shakes reads .5 to 1)
    assert shakes.max() < .3, np.round(shakes.max(1), 2)
    folded = tried["U"][-1, tried["n"] - 1::tried["n"], :5]
    assert np.abs(folded).max() < .02


def test_the_blade_and_the_record():
    """Its law has no jump in the stroke or in the efforts, and what goes over the wire draws the blade that pushed."""
    B = [.6, .4, .5, 1.35, .5, .42]
    rng = np.random.default_rng(2)
    for _ in range(300):
        p, fw, up, work, br = rng.random(), *rng.uniform(-1, 1, 2), rng.random(), rng.random()
        side = int(rng.integers(2))
        one = np.array(FN.blade_axes(side, *FN.blade(p, side, fw, up, work, br, *B)))
        near = np.array(FN.blade_axes(side, *FN.blade(p + 1e-4, side, fw, up, work, br, *B)))
        assert np.abs(one - near).max() < .02
        assert np.allclose([one[:3] @ one[3:], one[:3] @ one[:3], one[3:] @ one[3:]], [0, 1, 1])
    b = FK.school(2)
    b.stay[:], b.face[:], b.want[:, 1] = True, 1.0, .03
    for _ in range(60):
        b.step(DT)
    s, c = b.state(), b.now.cmd
    up = s["k"][:, 2:] + s["x"][:, :1] * [[1, -1]]
    assert np.allclose(up, c[:, [1, 3]]) and np.allclose(s["k"][:, :2], c[:, [0, 2]])
    assert all(np.abs(s[q]).max() <= 1.0001 for q in ("amp", "bend", "pamp", "k", "x"))
    assert np.isfinite(b.lines()).all()


def wander(b, touch, S, room, seconds, seed=1):
    """A crude mind: each goes to a place of its own choosing, looks for another now and then, some in fright. It sees no solid and no other fish: it does
    everything wrong, so that the touch has work. -> how many steps a middle was inside something, per fish."""
    rng = np.random.default_rng(seed)
    lo, hi = np.array(room[0]), np.array(room[1])
    to, until, inside = rng.uniform(lo, hi, (b.n, 3)), rng.uniform(1, 5, b.n), np.zeros(b.n, int)
    for q in range(int(seconds / DT)):
        if q % 12 == 0:
            new = until < q * DT
            to[new], until[new] = rng.uniform(lo, hi, (new.sum(), 3)), q * DT + rng.uniform(1.5, 7, new.sum())
            b.urgent[:] = np.where(new, rng.random(b.n) < .15, b.urgent * (rng.random(b.n) < .9))
            b.go_to(to)
        b.step(DT, push=touch.press(b.swim, S, DT))
        if q % 12 == 0:
            gap, *_ = SO.nearest_many(b.X, np.zeros(b.n, int), S)
            inside += gap < 0
    return inside


def test_ten_minutes_among_solids():
    """Twelve fish that look where they go not at all, ten minutes among stones and a stem in a small tank: they touch, and nothing passes through anything."""
    room = {"box": (-.6, .6, 0.0, .6, -.5, 0.0), "bed": (.03, .06)}
    S = SO.make([room], [
        {"form": "ellipsoid", "at": (.2, .12, -.25), "half": (.13, .09, .07), "turn": (30, 20, 10)},
        {"form": "ellipsoid", "at": (-.3, .1, -.3), "half": (.1, .12, .08), "turn": (-20, 0, 25)},
        {"form": "capsule", "from": (-.05, .05, -.2), "to": (.1, .55, -.3), "radius": .02}])
    b = FK.school(3)
    b.X[:] = np.stack([np.linspace(-.5, .5, b.n), np.full(b.n, .42), np.full(b.n, -.12)], 1)
    b.swim.X[:] = b.X
    touch = SO.Touch(b.p, 0, b.half, b.tall)
    inside = wander(b, touch, S, ((-.5, .1, -.42), (.5, .5, -.08)), 600)
    print("\ntouches in ten minutes, a fish:", touch.counts.tolist() if hasattr(touch.counts, "tolist") else touch.counts, "deepest, mm:", np.round(1e3 * np.max(touch.deepest), 1))
    assert inside.sum() == 0
    assert np.isfinite(b.X).all() and (b.X[:, 0] > -.6).all() and (b.X[:, 0] < .6).all() and (b.X[:, 1] < .62).all()


def test_a_fish_that_leaves_the_water_falls_back():
    b = FK.school(clown=1, mbuna=1, discus=0, ryukin=0)
    b.X[:, 1] = -.12
    S = SO.make([{"box": (None, None, None, 0.0, None, None), "air": True}])
    touch = SO.Touch(b.p, 0, b.half, b.tall)
    for q in range(int(3 / DT)):
        b.want[:] = [0, .3, -.3]
        b.step(DT, push=touch.press(b.swim, S, DT))
        assert b.X[:, 1].max() < .1
    assert b.X[:, 1].max() < .03


def test_what_it_costs():
    """Forty fish, a tick (two steps), on one core. (The machine is shared: a figure from a busy day is not a cost. So the limit here is loose; the claim is 4 ms.)"""
    b = FK.school(10)
    S = SO.make([{"box": (-20, 20, 0.0, 9, -9, 9.0), "bed": (0, 0)}], [{"form": "ellipsoid", "at": (.1 * q, .1, -1), "half": (.1, .1, .1)} for q in range(20)])
    touch = SO.Touch(b.p, 0, b.half, b.tall)
    b.want[:, 2] = -.05
    for _ in range(5):
        b.step(DT, push=touch.press(b.swim, S, DT))
    took = []
    for _ in range(300):
        t = time.perf_counter()
        for _ in range(2):
            b.step(DT, push=touch.press(b.swim, S, DT))
        took.append(1e3 * (time.perf_counter() - t))
    print(f"\nforty fish, a tick: least {min(took):.2f} ms, half of them under {np.median(took):.2f} ms")
    assert np.percentile(took, 25) < 4.0
