"""The butterflyfish: pairs on their corals, on the made-up reef of test_features.py, and where the built reef is at hand, there."""
from pathlib import Path

import numpy as np
import pytest

from aquarium.service import config
from aquarium.service.protocol import heading
from aquarium.service.tests.test_features import planted
from aquarium.service.world import brain as B
from aquarium.service.world.butterfly import FREE, FURTHEST_M, MEET, NEAREST_M
from aquarium.service.world.sim import World

BODY = np.array([0.47, 0.25, 0.0, -0.25, -0.45])


def alone(w: World) -> World:
    """Nobody else in the tank, and nobody coming."""
    w.animals.active[np.setdiff1d(np.arange(w.cast.n), w.butterflies.i)] = False
    w.programme.next = dict.fromkeys(w.programme.next, 1e9)
    return w


@pytest.fixture(scope="module")
def reef(tmp_path_factory):
    folder = tmp_path_factory.mktemp("reef")
    return folder, planted(folder)


@pytest.fixture(scope="module")
def world(reef):
    """One tank for all of them, one after the other: every test begins with whatever the last one left."""
    return alone(World(reef[0], 3, terrain=reef[1]))


def go(w, secs, each=lambda: None):
    """Steps the world; the furthest anybody moved in a tick, and the nearest any part of one came to rock."""
    a, i = w.animals, w.butterflies.i
    was, most, least = a.pos[i].copy(), 0.0, np.inf
    for n in range(int(secs * 60)):
        w.step()
        most, was = max(most, float(np.linalg.norm(a.pos[i] - was, axis=1).max())), a.pos[i].copy()
        if n % 10 == 0:
            nose = heading(a.yaw[i], a.pitch[i])
            least = min(least, float(w.terrain.distance(a.pos[i][:, None] + BODY[:, None] * (a.L[i, None] * nose)[:, None]).min()))
        each()
    return most, least


def settled(w):
    f, a, c = w.butterflies, w.animals, w.features.c
    i = f.i[f.pair[f.i] >= 0]
    assert len(i) >= 4 and a.active[i].all() and not a.active[f.i[f.pair[f.i] < 0]].any()
    assert (f.mate[f.mate[i]] == i).all() and (f.pair[f.mate[i]] == f.pair[i]).all()
    assert (w.terrain.distance(a.pos[i]) > 0.3 * a.L[i]).all()
    z = -f.middle[:, 2]
    assert (z > NEAREST_M).all() and (z < FURTHEST_M).all()
    for m in f.menus:
        assert len(m["heads"]) >= 3
        d = w.terrain.distance(m["mouth"])
        assert (d > 0).all() and (w.terrain.distance(m["stand"]) > 0.3 * 0.13).all()          # outside of everything
        h = m["head"]
        off = np.linalg.norm(m["mouth"] - c.at[h], axis=1)
        assert (off < 1.35 * np.hypot(c.R[h], c.H[h]) + 0.02).all()                          # and on their coral


def test_pairs_have_corals_of_their_own(world):
    settled(world)


@pytest.mark.skipif(not (Path(config.built_scene()) / "reef_sdf.npz").exists(), reason="no built reef here")
def test_on_the_built_reef():
    w = alone(World(config.built_scene(), 1))
    settled(w)
    most, least = go(w, 6)
    assert most < 0.03 and least > 0


def test_feeding(world):
    w, f, a, b = world, world.butterflies, world.animals, world.brain
    i = f.i[f.pair[f.i] >= 0]
    off, apart, nips = [], [], np.zeros(w.cast.n)

    def look():
        for k in i:
            if b.mode[k] == B.FEED and f.mouth[k] >= 0:
                nips[k] += 1 / 60
                mouth = a.pos[k] + 0.47 * a.L[k] * heading(a.yaw[k], a.pitch[k])
                off.append(np.linalg.norm(mouth - f.menus[f.pair[k]]["mouth"][f.mouth[k]]))
        apart.append(np.linalg.norm(a.pos[i] - a.pos[f.mate[i]], axis=1).max())
    most, least = go(w, 45, look)
    assert most < 0.03 and least > 0                                # no jumps, nobody in the rock
    assert (nips[i] > 3).all() and np.median(off) < 0.03            # everybody eats, with its mouth on the coral
    assert np.median(apart) < 1.4                                   # and pairs stay pairs
    assert min(np.isfinite(m["eaten"]).sum() for m in f.menus) >= 2  # going from coral to coral


def test_a_fright_sends_them_in_and_they_come_back(world):
    w, f, b = world, world.butterflies, world.brain
    k = f.i[f.pair[f.i] == 0]
    w.school.fright(k, np.array([0.0, 0.15]), np.array([1.0, 1.2]))
    hid = []
    go(w, 6, lambda: hid.append(np.isin(b.mode[k], (B.DIVE, B.HIDE))))
    assert np.any(hid, axis=0).all()
    fed = []
    most, least = go(w, 40, lambda: fed.append(b.mode[k] == B.FEED))
    assert np.any(fed, axis=0).all() and least > 0 and most < 0.03


def test_neighbours_that_meet_settle_it_and_part(world):
    w, f, a = world, world.butterflies, world.animals
    f.cool[:] = 1e9
    f.cool[0, 1] = f.cool[1, 0] = 0                                 # these two pairs have not met of late
    p, q = f.i[f.pair[f.i] == 0][0], f.i[f.pair[f.i] == 1][0]
    middle = w.terrain.to_height(((f.middle[0] + f.middle[1]) / 2 + [0, 0.5, 0])[None], 0.6, 8)[0]
    for k, side in ((p, -0.3), (q, 0.3)):                           # face to face, half way between their grounds
        a.place(k, middle + [side, 0, 0], np.sign(-side) * np.pi / 2)
        f.doing[k], f.mouth[k] = FREE, -1
        w.brain._hold(k, a.base[k].copy(), 5.0, a.yaw[k])
        f.goal[k] = a.aim[k]
    acts, before = set(), len(f.met)
    most, least = go(w, 22, lambda: acts.update(m["act"] for m in f.meetings))
    assert "stare" in acts and acts & {"circle", "chase"} and len(f.met) > before
    assert not f.meetings and not a.steered[f.i].any() and not (f.doing[f.i] == MEET).any()
    assert np.isfinite(f.cool).all() and least > 0 and most < 0.03


def test_night(world):
    w, f, a = world, world.butterflies, world.animals
    i = f.i[f.pair[f.i] >= 0]
    w.set_night(1.0)
    most, least = go(w, 50)
    assert a.asleep[i].mean() > 0.6 and least > 0
    w.set_night(0.0)
    fed = np.zeros(w.cast.n, bool)
    go(w, 35, lambda: fed.__setitem__(i, fed[i] | (w.brain.mode[i] == B.FEED)))
    assert not a.asleep[i].any() and fed[i].mean() > 0.6


def test_no_corals_no_butterflyfish():
    w = World("", 3)
    for _ in range(6):
        w.step()
    assert not w.animals.active[w.butterflies.i].any() and len(w.message(1, 0.5)) > 1000
