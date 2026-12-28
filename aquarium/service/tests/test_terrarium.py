"""The terrarium's world: nothing goes through anything in ten minutes, its events, its record, its cost, one seed one world, no reflex that shakes.

    aquarium/tools/builder_cpu.sh python -m pytest -q -s -p no:cacheprovider aquarium/service/tests/test_terrarium.py
"""
from __future__ import annotations

import time

import numpy as np
import pytest

from aquarium.service import protocol as P
from aquarium.service import shapes
from aquarium.service.tests import test_scenes as TSC
from aquarium.service.world import fins as FN
from aquarium.service.world import solids as SO
from aquarium.service.world import terrarium as Q
from aquarium.service.world import terrarium_small as SM
from aquarium.service.world import terrarium_turtle as TT
from aquarium.tools import terrarium_turtle as TU

VIEWS = TSC.VIEWS


@pytest.fixture(scope="module")
def scene():
    s = TSC.Scene("aquarium.service.world.terrarium")
    s.name = "terrarium"
    s.first = s.make()
    return s


# the checks every scene has (test_scenes.py; its own table gets the line `"terrarium": Scene("aquarium.service.world.terrarium")` from whoever keeps it)
test_who_is_there, test_every_mesh_is_a_full_path, test_the_message = TSC.test_who_is_there, TSC.test_every_mesh_is_a_full_path, TSC.test_the_message
test_one_seed_is_one_world, test_nothing_hangs_on_who_looks, test_events_and_night = TSC.test_one_seed_is_one_world, TSC.test_nothing_hangs_on_who_looks, TSC.test_events_and_night
test_a_setting_it_does_not_know = TSC.test_a_setting_it_does_not_know


@pytest.fixture(scope="module")
def ten():
    """Ten minutes of it, with what was found at each half second and the reflexes of a few seconds."""
    w = Q.World(None, 3, VIEWS)
    worst = {"fish in the set": 0.0, "fish out of the water": -9.0, "frog in the ground": 0.0, "boa in the branch": 0.0, "turtle fastest": 0.0, "fish in fish": 0.0, "fish in turtle": 0.0}
    log, asks, took, legs, mesh = [], [], [], [], TU.build()
    for n in range(36000):
        if n % 3000 == 1500:
            w.event(w.events[(n // 3000) % len(w.events)])
        t = time.thread_time()
        w.step()
        took.append((time.thread_time() - t) * 1e3)
        if 6000 <= n < 6600:
            log.append(w.b.controls().copy())
            asks.append(np.concatenate([w.turtles.ask[:, :7], w.turtles.look], 1))
        if n % 240 == 0:                                           # the drawn legs, elbow to toes: how much of each is inside the shell; inside what is around
            q, t = w.turtles.frame(), w.turtles
            for i in range(t.n):
                R, L = t.swim.R[i], t.L[i]
                P = TU.pose(mesh, ankle=q["ankle"][i] / L, toe=q["toe"][i], palm=q["palm"][i], spread=q["spread"][i], out=float(q["out"][i]), look=q["look"][i], up=R[1])
                legs.append(TU.hidden(mesh, P, R, t.swim.X[i], L, lambda p, k=t.room[i]: t.pools[k].touch(p)[0]))
        if n % 30:
            continue
        X = np.ascontiguousarray(w.b.X)
        gap, _, kind, _ = SO.nearest_many(X, w.F_room, w.S)
        assert np.isfinite(X).all() and np.isfinite(w.turtles.swim.X).all()
        stem = kind == SO.STEM
        worst["fish in the set"] = max(worst["fish in the set"], float(-gap[~stem].min(initial=0)))
        worst["fish in turtle"] = max(worst["fish in turtle"], float(-gap[stem].min(initial=0)))
        worst["fish out of the water"] = max(worst["fish out of the water"], float((X[:, 1] - np.array([b[3] for b in w.box])[w.F_room]).max()))
        d = np.linalg.norm(X[:, None] - X[None], axis=2) + 9 * np.eye(len(X)) + 9 * (w.F_room[:, None] != w.F_room[None])
        half = .5 * w.b.L * np.where(w.cast.length[w.F] > .08, .13, .13)
        worst["fish in fish"] = max(worst["fish in fish"], float((half[:, None] + half[None] - d).max()))
        g = SO.nearest_many(np.ascontiguousarray(w.frogs.X), np.full(w.frogs.n, w.frogs.room), w.S, True)
        worst["frog in the ground"] = max(worst["frog in the ground"], float((SM.TALL - g[0][g[2] != SO.STEM]).max(initial=0)))
        g = SO.nearest_many(np.ascontiguousarray(w.boa.P[3:]), np.zeros(SM.NODES - 3, np.int64), w.S, True)[0]
        worst["boa in the branch"] = max(worst["boa in the branch"], float((w.boa.girth[3:] - g).max()))
        worst["turtle fastest"] = max(worst["turtle fastest"], float(np.linalg.norm(w.turtles.swim.xi[:, :3], axis=1).max()))
    return w, worst, np.array(log), np.array(asks), np.array(legs), np.array(took)


def test_nothing_goes_through_anything(ten):
    w, worst, *_ = ten
    deep = dict(zip(("sand", "wood", "rock", "glass", "another turtle"), w.turtles.deepest.max(0).round(4)))
    print("\nTEN MINUTES", w.report()["counts"], "\n  deepest, m:", {**{f"turtle in {k}": v for k, v in deep.items()}, **{k: round(v, 4) for k, v in worst.items()}}, "\n  fish pieces deepest", w.felt.deepest.max().round(4))
    assert max(deep["sand"], deep["wood"], deep["rock"], deep["glass"]) < .030 and deep["another turtle"] < .045       # its shell and the thing both give a little
    for k, m in enumerate(w.box):
        X = w.turtles.swim.X[w.turtles.room == k] + w.middle[k]
        assert ((X > [m[0] + .05, m[2], m[4] + .05]) & (X < [m[1] - .05, m[3] + .6, m[5] - .05])).all()
    assert worst["fish in the set"] < .002 and worst["fish out of the water"] < 0 and worst["frog in the ground"] < .008
    assert worst["fish in turtle"] < .02 and worst["fish in fish"] < .012 and worst["boa in the branch"] < .012 and worst["turtle fastest"] < 1.6


def test_its_reflexes_do_not_chatter(ten):
    log, asks = ten[2:4]
    fish, turtles = FN.chatter(log), FN.chatter(asks)
    print("\nCHATTER fish", fish.mean(0).round(2), "turtles", turtles.mean(0).round(2))
    assert np.median(fish) < .2 and turtles.mean() < .2


def test_no_leg_disappears(ten):
    """The owner, 24 Dec: "check that legs don't disappear". Every turtle's four legs every four seconds: climbing, lying, swimming."""
    h = ten[4]
    print("\nLEGS inside the shell, inside what is around: mean", h.mean((0, 1)).round(3), "over a quarter", (h > .25).mean((0, 1)).round(4), "over half", (h > .5).mean((0, 1)).round(4), "most", h.max((0, 1)).round(2))
    # a leg drawn in beside the shell, or a foot pressed on sand, is partly hidden in the photographs too; none may be gone, and few may be mostly gone
    assert h.sum(2).max() < .92 and (h.sum(2) > .5).mean() < .02 and (h.sum(2) > .25).mean() < .15


def test_its_cost_over_ten_minutes(ten):
    took = ten[-1]
    print(f"\nSTEP middle {np.median(took):.2f} ms, 95 in 100 under {np.percentile(took, 95):.2f}, worst {took.max():.1f}")
    assert np.median(took) < 4.0


def test_the_record_comes_back(scene):
    """What the engine reads is where the bodies are: places to a tenth of a millimetre, axes, the turtles' feet, the boa's line."""
    w = Q.World(None, 4, VIEWS)
    for _ in range(300):
        w.step()
    from aquarium.tools.kept import axes
    got = shapes.split(w.message(5, 2.0))
    groups = P.unpack_state(*got[0])[1]
    t = w.turtles
    rec = groups[0][2]
    X = np.stack([rec["p"][:, 1], rec["p"][:, 2], -rec["p"][:, 0]], 1) / 100
    assert np.abs(X - t.swim.X - w.middle[w.T_room]).max() < 1e-4 and np.abs(axes(rec["q"] / 32767.0) - t.swim.R).max() < 2e-3
    feet = rec["x"][:, 3:15].reshape(-1, 4, 3) / 127 * 1.25 * TT.REC_LEG[None, :, None] * t.L[:, None, None] + TT.REC_HIP[None] * t.L[:, None, None]
    assert np.abs(feet - t.ankle).max() < .003
    rows = {r[0]: r[3] for r in shapes.unpack_shapes(*got[1])}
    line, thick = w.boa.line()
    assert set(rows) == {0, 1, 2} and all(a.shape == (64, 4) for a in rows.values())
    assert np.abs(np.stack([rows[0][:, 1], rows[0][:, 2], -rows[0][:, 0]], 1) / 100 - line).max() < 1e-3 and np.abs(rows[0][:, 3] / 100 - thick).max() < 1e-3
    head = groups[1][2]
    assert np.abs(np.stack([head["p"][:, 1], head["p"][:, 2], -head["p"][:, 0]], 1) / 100 - line[-1]).max() < 2e-3
