"""The fishing boat (world/boat.py): nothing passes through its wood, whoever steers the fish, and nobody is flung about for it."""
import pickle

import numpy as np
import pytest

from aquarium.service import protocol as P
from aquarium.service.world.boat import AWAY, LEAVING, LYING, ROOM_M
from aquarium.service.world.sim import DT, World
from aquarium.service.world.terrain import stand_in

BODY = np.array([0.47, 0.25, 0.0, -0.25, -0.45])


def moor(w, at, state=LYING) -> None:
    """Lay it at a place, in whatever water: its waterline becomes the surface as far as it knows."""
    b = w.boat
    b.there, b.state, b.until, b.side, b.yaw, b.on = True, state, 1e9, 1.0, np.radians(84), 0.0
    b.surface_y, b.pos[:] = at[1], at


def wood(b, p):
    """How far p (n, 3) is off the hull itself, across its length; the hull as the plug-in has it (SMHullBottom, its keel): inside less than 0."""
    nose = P.heading(b.yaw, 0.0)
    d = p - b.pos
    s = d @ nose
    side, deep = np.abs(d @ np.array([-nose[2], 0, nose[0]])), -d[:, 1]
    u = np.clip((s + 2.8) / 5.6, 0, 1)
    on = np.abs(s) < 2.8
    beam = np.where(u < 0.42, 0.93 * (1 - 0.36 * ((0.42 - u) / 0.42) ** 2), 0.93 * (1 - np.clip((u - 0.42) / 0.58, 0, 1) ** 2.1))
    draught = np.where(u < 0.45, 0.09 + 0.25 * (1 - ((0.45 - u) / 0.45) ** 2), 0.34 * np.clip(1 - np.clip((u - 0.45) / 0.55, 0, 1) ** 3, 0, 1) ** 0.6)
    bottom = draught * np.clip(1 - np.clip(side / np.maximum(beam, 1e-3), 0, 1) ** 2.3, 0, 1) ** 0.62
    inside = on & (side < beam) & (deep < bottom) & (deep > 0)
    keel = (side < 0.045) & (s > -2.52) & (s < 2.3) & (deep > 0) & (deep < 0.30 + 0.30 * (2.3 - s) / 4.85)
    rudder = (side < 0.03) & (s > -3.10) & (s < -2.76) & (deep > 0) & (deep < 0.60)
    return inside | keel | rudder


def swim(w, seconds) -> dict:
    a, b, out = w.animals, w.boat, dict(hits=0, hop=0.0, near=0)
    was, on = a.pos.copy(), a.active.copy()
    for _ in range(round(seconds / DT)):
        w.step()
        i = np.flatnonzero(a.active)
        p = a.pos[i, None] + BODY[:, None] * (a.L[i, None] * P.heading(a.yaw[i], a.pitch[i]))[:, None]
        out["hits"] += int(wood(b, p.reshape(-1, 3)).sum())
        out["near"] = max(out["near"], int((np.linalg.norm(b.off(a.pos[i]), axis=1) < 1.0).sum()))
        both = a.active & on & (was[:, 1] < b.pos[1])           # the boat hangs in the middle of the water here: over its waterline would be air
        out["hop"] = max(out["hop"], float(np.linalg.norm(a.pos - was, axis=1)[both].max()))
        was, on = a.pos.copy(), a.active.copy()
    return out


@pytest.mark.parametrize("state", [LYING, LEAVING])
def test_a_big_school_goes_round_it(state):
    """It lies across the very way that they take."""
    w = World(None, 5, terrain=stand_in())
    w.programme.next = {k: 1e9 for k in w.programme.next}
    while not w.event("fusiliers"):
        w.step()
    s = w.passes[-1]
    moor(w, s.route.p[len(s.route.p) // 2] + [0, 0.25, 0], state)
    seen = swim(w, 40 if state == LYING else 12)
    assert seen["near"] > 8, "they never came near it"
    assert seen["hits"] == 0
    assert seen["hop"] < 0.075, "flung"


def test_those_who_live_there_keep_off_it_and_stay_where_they_were_put():
    w = World(None, 5, terrain=stand_in())
    w.programme.next = {k: 1e9 for k in w.programme.next}
    a = w.animals
    crowd = np.flatnonzero(a.active & ~a.flown & (a.L < 0.4))
    moor(w, np.median(a.pos[crowd], axis=0) + [0, 0.2, 0])
    for _ in range(120):                                    # it was put down on their heads: they get out first
        w.step()
    seen = swim(w, 30)
    assert seen["near"] > 3 and seen["hits"] == 0


def test_a_push_is_not_forgotten():
    """The fault of 24 December: only pos was moved, which is made again from base each tick."""
    w = World(None, 5, terrain=stand_in())
    a = w.animals
    k = int(np.flatnonzero(a.active & ~a.flown & (a.L < 0.2))[0])
    moor(w, a.pos[k] + [0, 0.1, 0])
    base = a.base[k].copy()
    w.boat._solid(w, DT)
    assert np.linalg.norm(a.base[k] - base) > 0.1 and wood(w.boat, a.pos[k][None]).sum() == 0


def test_it_lies_where_it_stopped():
    """The fault of 25 December: 3 cm/s one way for four minutes, and its engine started out of sight."""
    w = World(None, 5, terrain=stand_in())
    b = w.boat
    moor(w, np.array([-8.0, w.terrain.surface_y, -6.2]))
    b.v, b.until, b._solid = 0.05, 420.0, lambda *_: None
    far = 0.0
    while w.t < b.until - 1:
        w.t += DT
        b.live(w)
        far = max(far, float(np.linalg.norm(b.pos - [-8.0, b.surface_y, -6.2])))
    assert b.state == LYING and far < 0.8


def test_no_boat_nothing_moves():
    w = World(None, 5, terrain=stand_in())
    assert w.boat.state == AWAY and not w.event("boat") and len(w.boat.threat()) == 0 and ROOM_M > 0


def test_a_visit_in_a_world_that_is_read_back_is_the_same():
    """world/saved.py keeps a fresh world. The boat is one of settled.py's and w.boat too, and stays one and the same."""
    w = World(None, 5, terrain=stand_in())
    a, b = (pickle.loads(pickle.dumps(w, 5)) for _ in range(2))
    assert a.boat is not w.boat and any(s is a.boat for s in a.settled)
    b.warm()                                                # moves nothing
    for x in (a, b, w):
        moor(x, np.array([0.0, x.terrain.surface_y, -6.2]), LEAVING)
    for k in range(150):
        a.step(), b.step(), w.step()
        assert a.message(k, k * DT) == b.message(k, k * DT) == w.message(k, k * DT)
    assert a.boat.v > 0.1 and a.boat.rps > 1
