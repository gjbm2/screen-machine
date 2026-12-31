"""The solids of a set and the touch (aquarium/service/world/solids.py)."""
from __future__ import annotations

import subprocess
import sys
import time

import numpy as np

from aquarium.service.world import solids as SO
from aquarium.service.world import swim as W

TANK = {"box": (-.8, .8, 0.0, .92, -.6, 0.0), "bed": (.03, .09)}


def a_set(**kw):
    return SO.make([TANK], [
        {"form": "ellipsoid", "at": (.2, .15, -.3), "half": (.12, .08, .05), "turn": (30, 20, 10), "what": 4},
        {"form": "block", "at": (-.4, .2, -.3), "half": (.05, .1, .08), "turn": (20, 0, 0)},
        {"form": "capsule", "from": (0, .1, -.5), "to": (.3, .6, -.1), "radius": .02}], **kw)


def skin(S, j, n=40000, rng=np.random.default_rng(3)):
    """Points on solid j's skin, by brute force."""
    v = rng.normal(size=(n, 3))
    v /= np.linalg.norm(v, axis=1, keepdims=True)
    r = S.r[j]
    if S.form[j] == SO.ELLIPSOID:
        p = v * r
    elif S.form[j] == SO.CAPSULE:
        p = v * r[0]
        p[:, 1] = rng.uniform(-r[1], r[1], n)
        end = rng.random(n) < .4
        p[end] = (v * r[0] + np.sign(v[:, 1:2]) * [0, r[1], 0])[end]
        side = ~end
        p[side, 0], p[side, 2] = (r[0] * v[side, i] / np.hypot(v[side, 0], v[side, 2]) for i in (0, 2))
    else:
        p = rng.uniform(-1, 1, (n, 3))
        k = rng.integers(0, 3, n)
        p[np.arange(n), k] = np.sign(p[np.arange(n), k])
        p = p * r
    return p @ S.q[j].T + S.c[j]


def test_how_far_and_which_way():
    S = a_set()
    rng = np.random.default_rng(1)
    for j in range(3):
        only = S._replace(c=S.c[j:j + 1], r=S.r[j:j + 1], q=S.q[j:j + 1], form=S.form[j:j + 1], room=S.room[j:j + 1], what=S.what[j:j + 1], big=S.big[j:j + 1],
                          bed=np.zeros((1, 7)), box=np.array([[-9, 9, -np.inf, 9, -9, 9.0]]))
        P = S.c[j] + rng.uniform(-.35, .35, (300, 3))
        gap, way, kind, index = SO.nearest_many(P, 0, only, solids_only=True)
        Q = skin(S, j)
        far = np.array([np.linalg.norm(Q - p, axis=1).min() for p in P])
        out = gap > 0
        assert (kind == SO.SOLID).all() and (index == 0).all() and out.sum() > 200
        assert np.abs(gap - far)[out].max() < .005                          # (the brute force's own grain is a few millimetres)
        assert np.allclose(np.linalg.norm(way, axis=1), 1)
        there, *_ = SO.nearest_many(P[out] - way[out] * gap[out, None], 0, only, solids_only=True)      # back along the way out: its skin
        assert np.abs(there).max() < 1e-3
        inside = gap < 0
        if inside.any():
            g2, *_ = SO.nearest_many(P[inside] + way[inside] * .002, 0, only, solids_only=True)
            assert (g2 > gap[inside]).all()


def test_the_box_the_bed_and_what_is_not_there():
    S = a_set()
    mid = np.array([[-.1, .5, -.02], [-.1, .5, -.59], [-.79, .5, -.3], [.79, .5, -.3], [-.1, .91, -.3], [-.1, .07, -.3]])
    gap, way, kind, _ = SO.nearest_many(mid, 0, S)
    assert list(kind) == [SO.GLASS, SO.BACK, SO.END, SO.END, SO.SURFACE, SO.BED]
    assert np.allclose(gap[:5], [.02, .01, .01, .01, .01]) and abs(gap[5] - .01) < 1e-3
    assert np.allclose(way[:5], [[0, 0, -1], [0, 0, 1], [1, 0, 0], [-1, 0, 0], [0, -1, 0]])
    assert way[5, 1] > .99 and way[5, 2] > 0                                # the bed rises to the back: its way out leans to the glass
    sea = SO.make([{"box": (None, None, None, 0.0, None, 0.0), "air": True}])
    gap, _, kind, _ = SO.nearest_many([[0, 5, -9.0]], 0, sea)
    assert kind[0] == SO.GLASS and gap[0] == 9
    assert SO.nearest_many([[0, 5, 9.0]], 0, SO.make([{}]))[2][0] == SO.NOTHING


def test_a_stem_moves_and_rooms_are_apart():
    S = SO.make([TANK, TANK], [{"at": (0, .5, -.3), "half": .05, "room": 1}], moving=1)
    p = [[.0, .5, -.3]]
    assert SO.nearest_many(p, 0, S)[2][0] != SO.SOLID and SO.nearest_many(p, 1, S)[2][0] == SO.SOLID
    S.m_a[0], S.m_b[0], S.m_r[0], S.m_room[0] = (.1, 0, -.3), (.1, .9, -.3), .01, 0
    gap, way, kind, _ = SO.nearest_many(p, 0, S)
    assert kind[0] == SO.STEM and abs(gap[0] - .09) < 1e-9 and np.allclose(way[0], [-1, 0, 0])


def bodies(n, L=.1):
    """Plain stiff little fish: nine stations each."""
    s = np.linspace(-.5, .5, 9)
    p = W.Pieces(np.repeat(np.arange(n), 9))
    p.r[:, 2] = np.tile(s, n) * L
    p.was = p.r.copy()
    girth = np.tile(np.sqrt(np.maximum(1 - (2 * s) ** 2, .02)), n) * L
    p.mu[:] = 1000 * np.pi / 4 * .3 * girth * .15 * girth * L / 9
    p.mn[:], p.mb[:] = 1000 * np.pi / 4 * (.4 * girth) ** 2 * L / 9, 1000 * np.pi / 4 * (.15 * girth) ** 2 * L / 9
    p.kn[:], p.kb[:], p.kt[:] = 500 * .4 * girth * L / 9, 500 * .15 * girth * L / 9, 500 * .02 * girth * L / 9
    p.iroll[:], p.kroll[:] = p.mu * (.2 * L) ** 2, 1e-7
    return p, .075 * girth, .16 * girth


def test_thrown_at_everything_nothing_goes_through():
    """Two hundred fish shot at one to fifteen lengths a second in all directions: none is ever deep in
    anything, none ends outside, a touch takes speed away and never gives any."""
    S = a_set(moving=2)
    S.m_a[:], S.m_b[:], S.m_r[:], S.m_room[:] = [(-.2, 0, -.2), (.5, 0, -.45)], [(-.2, .9, -.2), (.5, .9, -.45)], .008, 0
    rng = np.random.default_rng(0)
    n = 24
    p, half, tall = bodies(n)
    X = np.zeros((n, 3))
    for i in range(n):
        while True:
            X[i] = rng.uniform([-.7, .15, -.5], [.7, .8, -.1])
            if SO.nearest_many(X[i:i + 1], 0, S)[0][0] > .08 and (i == 0 or np.linalg.norm(X[:i] - X[i], axis=1).min() > .11):
                break
    sw = W.Swim(p, X, np.array([SO.axes(*rng.uniform(-180, 180, 1), *rng.uniform(-40, 40, 1), 0) for _ in range(n)]))
    T = SO.Touch(p, 0, half, tall)
    dt, worst = 1 / 120, 0.0
    for shot in range(8):
        v = rng.normal(size=(n, 3))
        sw.start(v / np.linalg.norm(v, axis=1, keepdims=True) * np.geomspace(.1, 1.5, n)[:, None])
        gave, had = 0.0, None
        for _ in range(60):
            arm = np.einsum("eij,ej->ei", sw.R[p.owner], p.r)
            goes = lambda: sw.xi[p.owner, :3] + np.cross(sw.xi[p.owner, 3:], arm)                                    # noqa: E731, B023
            before, push = goes(), T.press(sw, S, dt)
            sw.step(dt, push=push)
            gave += (push * (before + goes()) / 2).sum() * dt               # the work the pushes did (the energy of a body itself is no measure: swim.py's
            had = had or .5 * (sw.xi * sw.Pi).sum()                         # step adds some to a stiff one thrown sideways at thirty lengths a second)
            assert gave < .01 * had
            gap, *_ = SO.nearest_many(sw.X[p.owner] + np.einsum("eij,ej->ei", sw.R[p.owner], p.r), 0, S)
            worst = min(worst, gap.min())
    assert worst > -.012, worst                                             # a middle line at most 12 mm in, at one and a half metres a second: one step's way
    assert T.counts[:, SO.GLASS].sum() > 0 and T.counts[:, SO.SOLID].sum() > 0 and T.counts[:, SO.STEM].sum() > 0 and T.counts[:, SO.ANIMAL].sum() > 0
    print("worst", worst, T.report(), "deepest skin", T.deepest.max())


def test_both_feel_a_bump():
    S = SO.make([{}])
    p, half, tall = bodies(2)
    sw = W.Swim(p, [[0, 0, 0], [.0, 0.01, -.12]], np.array([np.eye(3)] * 2))
    sw.start([[0, 0, -.3], [0, 0, 0]])
    T = SO.Touch(p, 0, half, tall)
    push = T.press(sw, S, 1 / 120)
    for _ in range(24):
        push = T.press(sw, S, 1 / 120)
        assert np.allclose(push.sum(0), 0, atol=1e-12)
        sw.step(1 / 120, push=push)
    assert sw.xi[0, 2] > -.2 and sw.xi[1, 2] < -.05 and T.counts[0, SO.ANIMAL] == T.counts[1, SO.ANIMAL] == 1


def test_it_lies_still_on_the_bed_and_a_grip_holds_it_in_a_swell():
    S = a_set()
    p, half, tall = bodies(1)
    sw = W.Swim(p, [[-.1, .12, -.3]], [np.eye(3)], sink=[.01], righting=[1e-4])
    T = SO.Touch(p, 0, half, tall)
    for k in range(600):
        sw.step(1 / 120, push=T.press(sw, S, 1 / 120))
    assert np.abs(sw.xi[0, :3]).max() < 3e-3 and np.abs(sw.xi[0, 3:]).max() < .2 and T.counts[0, SO.BED] == 1, (sw.xi, T.counts)     # (it still nods, half a degree)
    lies = sw.X[0].copy()
    for k in range(1200):
        sw.step(1 / 120, push=T.press(sw, S, 1 / 120))
    assert np.linalg.norm(sw.X[0] - lies) < 5e-4                            # on a slope, ten seconds, and it has not crept
    T.grip[0] = 1.0
    for k in range(600):
        flow = np.tile([.12 * np.sin(k / 120 * 1.2), .03 * np.cos(k / 120 * 1.2), 0], (9, 1))
        sw.step(1 / 120, water=lambda at: flow, push=T.press(sw, S, 1 / 120))
    assert np.linalg.norm(sw.X[0] - lies) < .02


def test_out_of_the_water_it_falls_back():
    S = SO.make([{"box": (None, None, -2, 0.0, None, None), "air": True}])
    p, half, tall = bodies(1)
    sw = W.Swim(p, [[0, -.15, 0]], [SO.axes(0, 60, 0)])
    sw.start(-sw.R[:, :, 2] * 3.2)
    T = SO.Touch(p, 0, half, tall)
    high, wet = -1, []
    for k in range(240):
        push = T.press(sw, S, 1 / 120)
        T.thin()
        wet.append(T.wet.mean())
        sw.step(1 / 120, push=push)
        high = max(high, sw.X[0, 1])
    assert .05 < high < .35 and min(wet) == 0 and sw.X[0, 1] < .02, (high, min(wet), sw.X)


def test_what_it_costs():
    rng = np.random.default_rng(5)
    S = SO.make([TANK], [{"at": rng.uniform([-.7, .05, -.55], [.7, .4, -.05]), "half": rng.uniform(.03, .12, 3), "turn": rng.uniform(0, 90, 3)} for _ in range(40)])
    P = rng.uniform([-.8, .1, -.6], [.8, .9, 0], (20000, 3))
    SO.nearest_many(P[:2], 0, S)
    t = time.perf_counter()
    SO.nearest_many(P, 0, S)
    each = (time.perf_counter() - t) / len(P)
    p, half, tall = bodies(40)
    sw = W.Swim(p, rng.uniform([-.7, .1, -.5], [.7, .8, -.1], (40, 3)), np.array([np.eye(3)] * 40))
    T = SO.Touch(p, 0, half, tall)
    T.press(sw, S, 1 / 120)
    t = time.perf_counter()
    for _ in range(100):
        T.press(sw, S, 1 / 120)
    step = (time.perf_counter() - t) / 100
    print(f"nearest {each * 1e6:.2f} us with 40 solids; press {step * 1e6:.0f} us for 40 fish")
    assert each < 5e-6 and step < 1.5e-3


def test_a_second_start_does_not_compile_again():
    code = ("import time; import numpy as np; from aquarium.service.world import solids as SO; S = SO.make([{}]); t = time.time(); "
            "SO.nearest_many(np.zeros((1, 3)), 0, S); print(time.time() - t)")
    took = [float(subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout) for _ in range(2)]
    assert took[1] < 1.0, took
