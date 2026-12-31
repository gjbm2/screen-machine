"""The deep sea's world (aquarium/service/world/deep_sea.py): what a viewer must never see, measured on ten minutes of it.

    aquarium/tools/builder_cpu.sh python -m pytest -q -s -p no:cacheprovider aquarium/service/tests/test_deep_sea.py
"""
from __future__ import annotations

import time

import numpy as np
import pytest

from aquarium.service import protocol as P
from aquarium.service.tests import test_scenes as T
from aquarium.service.world import deep_sea as D
from aquarium.service.world import deep_sea_angler as AN
from aquarium.service.world import fins as FN

STEP_MS = 4.0                                   # a whole step of everybody (the view's brief), the middle one
SKIN = .02                                      # metres: how far a soft body may be pressed into a thing before it reads as passing through it
LIMP = .035                                     # the same for a limp fin's edge or a string


# ---------------------------------------------------------------------------------------------------------------- what every scene must do

@pytest.fixture(scope="module")
def scene():
    s = T.Scene("aquarium.service.world.deep_sea", ms=STEP_MS + 1.0, moves_with_windows=False)          # a step and its message
    s.name, s.first = "deep-sea", s.make()
    return s


@pytest.mark.parametrize("check", ["who_is_there", "every_mesh_is_a_full_path", "the_message", "one_seed_is_one_world", "nothing_hangs_on_who_looks", "events_and_night",
                                   "a_setting_it_does_not_know", "its_cost"])
def test_as_every_scene(scene, check):
    getattr(T, "test_" + check)(scene)


# ---------------------------------------------------------------------------------------------------------------- ten minutes

def clear_of(P_, gear):
    """Metres from points to the nearest thing of the sphere's gear (negative inside it): plain numpy, not the world's own sums."""
    best = np.full(len(P_), 9.0)
    for g in gear:
        if g["form"] == "capsule":
            a, b = np.array(g["from"], float), np.array(g["to"], float)
            s = np.clip((P_ - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
            d = np.linalg.norm(P_ - a - s[:, None] * (b - a), axis=1) - g["radius"]
        elif g["form"] == "block":
            q = np.abs(P_ - g["at"]) - g["half"]
            d = np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0)
        else:
            d = np.linalg.norm(P_ - g["at"], axis=1) - g["half"][0]
        best = np.minimum(best, d)
    return best


@pytest.fixture(scope="module")
def ten():
    """Ten minutes of one world, looked at ten times a second."""
    w = D.World(None, 3)
    nA, nC, p, A = w.A.n, w.C.n, w.p, w.A
    gear, face = w.scene["set"], w.face
    half = np.concatenate([w.A.half, w.C.half])
    low = {k: 9.0 for k in ("fish to glass", "fins to glass", "fish to gear", "fins to gear", "comb to glass", "comb to gear", "lanternfish to glass", "lanternfish to gear",
                            "string to glass", "string to gear", "angler to angler", "angler to comb", "comb to comb", "lanternfish to angler", "string to angler")}
    body = np.zeros(len(p.owner), bool)
    body[:nA * AN.PER] = np.tile(np.arange(AN.PER) < AN.NS, nA)
    fins, combs = np.zeros_like(body), np.zeros_like(body)
    fins[:nA * AN.PER] = ~body[:nA * AN.PER]
    combs[nA * AN.PER:] = np.tile(np.arange(D.CB.PER) < D.CB.NS, nC)
    log = {"y": [], "speed": [], "comb": [], "stretch": 0.0, "jump": 0.0, "ms": [], "under": []}
    was = None
    for n in range(36000):
        t0 = time.thread_time()
        w.step()
        log["ms"].append(1000 * (time.thread_time() - t0))
        X = w.swim.X
        if was is not None:
            step = np.linalg.norm(X - was, axis=1)
            log["jump"] = max(log["jump"], step[step < 1].max())                    # a body that the current carried out comes in 17 m away: that is not a jump a viewer sees
        was = X.copy()
        if n % 6:
            continue
        r = np.einsum("eij,ej->ei", w.swim.R[p.owner], p.r)
        at = X[p.owner] + r
        side = np.abs(np.einsum("eij,ej->ei", w.swim.R[p.owner], p.n)[:, 2]) * half + np.abs(np.einsum("eij,ej->ei", w.swim.R[p.owner], p.b)[:, 2]) * np.concatenate([A.tall, w.C.tall])
        glass, gap = face - at[:, 2] - side, clear_of(at, gear) - half
        for name, who in (("fish", body), ("fins", fins), ("comb", combs)):
            low[name + " to glass"] = min(low[name + " to glass"], glass[who].min())
            low[name + " to gear"] = min(low[name + " to gear"], gap[who].min())
        F = w.F.X
        low["lanternfish to glass"] = min(low["lanternfish to glass"], (face - F[:, 2]).min() - .005)
        low["lanternfish to gear"] = min(low["lanternfish to gear"], clear_of(F, gear).min() - .005)
        low["string to glass"] = min(low["string to glass"], (face - w.S.P[:, 2]).min())
        low["string to gear"] = min(low["string to gear"], clear_of(w.S.P, gear).min())
        ball = .115 * w.cast.length[w.s_ang] / AN.FULL                                # the skull's half width and a little
        near = lambda a, b, ra, rb: (np.linalg.norm(a[:, None] - b[None], axis=2) - ra[:, None] - rb[None])          # noqa: E731
        d = near(X[:nA], X[:nA], ball, ball) + 9 * np.eye(nA)
        low["angler to angler"] = min(low["angler to angler"], d.min())
        egg = .23 * w.C.L
        low["angler to comb"] = min(low["angler to comb"], near(X[:nA], X[nA:], ball, egg).min())
        low["comb to comb"] = min(low["comb to comb"], (near(X[nA:], X[nA:], egg, egg) + 9 * np.eye(nC)).min())
        low["lanternfish to angler"] = min(low["lanternfish to angler"], near(X[:nA], F, ball, np.full(len(F), .005)).min())
        low["string to angler"] = min(low["string to angler"], near(X[:nA], w.S.P, ball, np.zeros(len(w.S.P))).min())
        log["y"].append(X[:nA, 1].copy())
        U = w.swim.R[:nA, 1, :]                                                       # the world's up in each anglerfish's own axes
        log["under"].append((np.abs(np.arctan2(U[:, 0], U[:, 1])) > np.radians(100)) & (np.hypot(U[:, 0], U[:, 1]) > .5))
        water = w.water.velocity(X, w.t)
        log["speed"].append(np.linalg.norm(w.swim.xi[:, :3] - water, axis=1))
        for c in range(w.S.n):
            q = w.S.points(c)
            long = w.S.N[c, D.ST.SIZE] * w.S.N[c, D.ST.DRAWN] / (len(q) - 1)
            log["stretch"] = max(log["stretch"], float(np.abs(np.linalg.norm(np.diff(q, axis=0), axis=1) / long - 1).max()))
    log["y"], log["speed"] = np.array(log["y"]), np.array(log["speed"])
    print("\nnearest in ten minutes, metres:", {k: round(float(v), 3) for k, v in low.items()})
    print("anglerfish's depths, least, middle, most:", np.round(np.percentile(log["y"], [0, 50, 100]), 2), " speeds through the water, cm/s:", np.round(100 * np.median(log["speed"][:, :nA], 0), 1),
          "most", np.round(100 * log["speed"][:, :nA].max(), 1))
    print("comb jellies, cm/s:", np.round(100 * np.median(log["speed"][:, nA:], 0), 2), "; links out of length by at most", round(log["stretch"], 4))
    print("a step, ms: middle", round(float(np.median(log["ms"])), 2), "95 in 100 under", round(float(np.percentile(log["ms"], 95)), 2), "worst", round(max(log["ms"]), 1))
    print(w.report())
    return w, low, log


def test_nothing_passes_through_anything(ten):
    _, low, log = ten
    for k, v in low.items():
        assert v > -(LIMP if "fins" in k or "string" in k else SKIN), f"{k}: {-100 * v:.1f} cm in"
    assert log["jump"] < .01                                                      # metres in one tick: nobody is ever put anywhere in view


def test_the_anglerfish_keep_their_depth_and_their_pace(ten):
    w, _, log = ten
    y, nA = log["y"], w.A.n
    assert y.min() > w.yband[0] - .3 and y.max() < w.yband[1] + .3
    assert abs(y[-600:].mean() - y[:600].mean()) < .45                            # it neither sinks away nor rises away
    v = np.median(log["speed"][:, :nA], 0) / w.cast.length[w.s_ang]
    assert (.02 < v).all() and (v < .20).all(), v                                 # lengths a second: the film's fish slides at about a tenth


def test_the_anglerfish_keep_their_backs_up(ten):
    """Rolled past 100 degrees and not head down (belly up, the rod under it, seen across): before run 5's righting, 3 to 6 % of the time for each fish."""
    under = np.array(ten[2]["under"]).mean(0)
    print("\nbelly up, share of the time:", np.round(under, 3))
    assert under.max() < .015


def test_the_soft_ones(ten):
    w, _, log = ten
    v = 100 * np.median(log["speed"][:, w.A.n:], 0)
    assert .3 < v.min() and v.max() < 3.0                                         # comb jellies: about 1 to 2 cm/s
    assert log["stretch"] < .05 and np.isfinite(w.S.P).all()


def test_every_event_can_be_asked_once():
    w = D.World(None, 4)
    for name in D.EVENTS:
        assert w.event(name), name
        for _ in range(30):
            w.step()
        assert w.counts["asked_" + name] == 1


def test_no_reflex_chatters():
    """The share of steps on which each control turns back on itself, over 20 s of the whole world."""
    w = D.World(None, 5)
    fins, turn, lf = [], [], []
    for _ in range(1200):
        w.step()
        N = w.A.N
        fins.append(N[:, [AN.PHI, AN.PHI + 1, AN.PSI, AN.PSI + 1, AN.BIAS, AN.AMP, AN.EFFORT, AN.ROD, AN.GAPE]].copy())
        turn.append(w.swim.xi[:, 3:].copy())
        lf.append(w.F.controls().copy())
    a, b, c = FN.chatter(fins).max(0), FN.chatter(turn).max(1), FN.chatter(lf)
    print("\nchatter: the anglerfish's fins", np.round(a, 3), "; turning, anglerfish", np.round(b[:w.A.n], 3), "comb jellies", np.round(b[w.A.n:].max(), 3), "; lanternfish's controls, middle and most",
          np.round(np.median(c), 3), np.round(c.max(), 3))
    assert a.max() < .15 and b.max() < .20 and np.median(c) < .15


def test_the_record_says_the_pose():
    """What the material is told gives back the fish's own numbers, and the strings' points are the strings."""
    w = D.World(None, 6)
    for _ in range(200):
        w.step()
    _, _, groups, rows = T.parts(w.message(1, 1.0))
    by = {s["id"]: s["name"] for s in w.cast.species}
    rec = {by[s]: r for s, _, r in groups}
    a, N = rec["angler"], w.A.N
    x = a["x"] / 127.0
    pose = AN.pose(a["phase"] / 65536.0, a["amp"] / 255.0, a["bend"] / 127.0, a["k"] / 127.0, x)
    off = lambda p, q: np.abs((p - q + .5) % 1 - .5).max()                       # noqa: E731
    assert off(pose["q"], N[:, AN.Q]) < 1e-4
    for got, col, many, near in (("amp", AN.AMP, 0, .003), ("bias", AN.BIAS, 0, .003), ("fan", AN.FAN, 3, .005), ("phi", AN.PHI, 2, .005), ("psi", AN.PSI, 2, .005), ("open", AN.OPEN, 2, .005),
                                 ("rod", AN.ROD, 0, .005), ("prate", AN.PRATE, 2, .02), ("wash", AN.WASHED, 3, .004)):
        assert np.allclose(pose[got], N[:, col:col + many] if many else N[:, col], atol=near), got
    turn = np.angle(np.exp(1j * (pose["plane"] - N[:, AN.PLANE:AN.PLANE + 2])))
    assert np.abs(turn).max() < .02
    got = {r[0]: r[-1] for r in rows}
    q = got[2][:40]
    at = np.stack([q[:, 1], q[:, 2], -q[:, 0]], 1) / 100 + np.array([rec["nanomia"]["p"][0, 1], rec["nanomia"]["p"][0, 2], -rec["nanomia"]["p"][0, 0]]) / 100
    assert np.abs(at - w.S.points(0)).max() < 2e-3
    q = got[0]
    at = np.stack([q[:, 1], q[:, 2], -q[:, 0]], 1) / 100 + np.array([rec["rope"]["p"][0, 1], rec["rope"]["p"][0, 2], -rec["rope"]["p"][0, 0]]) / 100
    assert np.abs(at - w.S.points(int(np.flatnonzero(w.S.kind == 1)[0]))).max() < 2e-3
    assert (rec["comb"]["flags"] & P.HIDDEN == 0).all()


def test_the_wave_is_one_with_the_drawings():
    """The compiled middle line is the one that the drawing (and the material) uses."""
    from aquarium.tools import deep_sea_motion as M
    beta, cx, cz = np.empty(AN.NG), np.empty(AN.NG), np.empty(AN.NG)
    for amp, bias, q in ((.8, .2, .1), (.3, -.5, .7)):
        AN._line(amp, bias, q, beta, cx, cz)
        want = M.line(amp, bias, q)
        assert all(np.allclose(a, b, atol=1e-12) for a, b in zip((beta, cx, cz), want))
        for at in ((0.0, .05, .01), (.02, .03, .2), (0.0, .0, .43)):
            P_, b = M.bend(np.array([at]), want)
            assert np.allclose([*P_[0], b[0]], AN._bent(*at, beta, cx, cz), atol=1e-9)


def test_it_can_be_kept(tmp_path, monkeypatch):
    from aquarium.tools import kept
    monkeypatch.setattr(kept, "CACHE", tmp_path)
    monkeypatch.setattr(kept, "_BEGAN", time.time() + 9)
    w = kept.world_at(D.World, 6.0, 4, every=2.0)                                 # kept.py itself tries a kept one beside the one it was made from
    assert w.t == pytest.approx(6.0) and list(tmp_path.glob("*/*.pkl"))


# ---------------------------------------------------------------------------------------------------------------- the lamps (Run 5)

def test_the_lamps_go_down_now_and_then():
    """Now and then, for a minute or so; the same spell wherever it is asked; "always on" never; the service is told only of a change."""
    from aquarium.service.world import deep_sea_lamps as L
    day = L.spells(0, 86400)
    long = [b - a for a, b in day]
    assert 8 <= len(day) <= 40 and min(long) >= L._N["for_s"][0] and max(long) <= L._N["for_s"][1]
    a, b = day[0]
    assert L.level((a + b) / 2) == pytest.approx(L._N["least"]) and L.level(a - 30) == 1.0 and L.level((a + b) / 2, follows="always on") == 1.0
    t = [a - 10.0]
    lamps = L.Lamps(now=lambda: t[0])
    assert lamps.step(0) == {} and lamps.step(0, at_once=True) == {L.PATH: 1.0}
    t[0] = (a + b) / 2
    assert lamps.step(0) == {L.PATH: L._N["least"]} and lamps.step(0) == {}
    lamps.follow("always on")
    assert lamps.step(0) == {L.PATH: 1.0}
