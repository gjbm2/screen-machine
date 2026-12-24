"""Animals and their corals, the second part: round a coral, at an intruder, the cleaner's station, anemones left alone."""
from types import SimpleNamespace

import numpy as np

from aquarium.service.protocol import heading
from aquarium.service.tests.test_features import planted, reef  # noqa: F401  (the fixture)
from aquarium.service.world.brain import FEED, HOLD, MOVE, PICK
from aquarium.service.world.features import LOOKER, OWNER
from aquarium.service.world.sim import World


def test_they_go_round_a_coral_and_the_angelfish_picks_at_it(reef):  # noqa: F811
    folder, terrain = reef
    w = World(folder, 3, terrain=terrain)
    a, b, f, c = w.animals, w.brain, w.features, w.features.c
    k = np.flatnonzero(f.role == LOOKER)
    angel = np.isin(w.cast.sp, [w.cast.by_name["angelfish"]["id"]])
    assert angel[k].any() and (~angel[k]).any()
    about, bites, turns = [], [], {}
    for n in range(150 * 60):
        w.step()
        if n % 30:
            continue
        for i in k[(f.tour[k, 0] >= 0) & np.isin(b.mode[k], (MOVE, HOLD, FEED))]:
            h = f.tours[w.cast.group[i]][0][f.tour[i, 0]]
            off = a.base[i] - c.at[h]
            about.append(np.hypot(off[0], off[2]) - c.R[h] - a.L[i])
            turns.setdefault((i, h), set()).add(int(f.tour[i, 1]))
            if b.mode[i] == FEED:
                assert angel[i]
                mouth = a.base[i] + 0.47 * a.L[i] * heading(a.yaw[i], a.pitch[i])
                bites.append(abs(float(terrain.distance(mouth[None])[0])))
    assert len(about) > 40 and np.median(about) < 0.3 and max(map(len, turns.values())) >= 4
    assert bites and np.median(bites) < 0.08


def test_a_rush_is_short_and_rare_and_the_grazer_moves_on(reef):  # noqa: F811
    folder, terrain = reef
    w = World(folder, 3, terrain=terrain)
    a, b, f = w.animals, w.brain, w.features
    k = np.flatnonzero((f.role == OWNER) & (w.cast.sp == w.cast.by_name["dascyllus"]["id"]))
    s, j = w.cast.by_name["dascyllus"], int(w.cast.slots("parrotfish")[0])
    done = 0
    for i in k:
        h = f.head_of[w.cast.group[i]][b.place[i]]
        a.base[j], b.mode[j], b.mode[i] = a.base[i] + [0.0, 0.1, 0.35], MOVE, HOLD
        w.near[i, 0], w.near_d[i, 0] = j, 0.36
        was = a.base[j].copy()
        if f._rush(i, s):
            done += 1
            assert b.mode[i] == PICK and np.linalg.norm(a.aim[i] - a.base[i]) <= 0.5 + 1e-6
            assert np.linalg.norm(a.aim[j] - f.c.top[h]) > np.linalg.norm(was - f.c.top[h])
            b.mode[i], b.mode[j] = HOLD, MOVE
            assert not f._rush(i, s) and f.calm_until[h] >= w.t + 240            # not again for minutes
    assert 1 <= done <= len(np.unique(w.cast.group[k]))


def test_the_cleaner_is_at_a_big_coral_and_nobody_swims_into_an_anemone(reef):  # noqa: F811
    folder, terrain = reef
    w = World(folder, 3, terrain=terrain)
    f, crew = w.features, w.cast.slots("cleaner_wrasse")
    at = w.brain.home[crew]
    d = np.linalg.norm(at[:, None] - f.c.top, axis=-1).min(1)
    assert (d < 0.6).all() and np.ptp(at, axis=0).max() < 0.4
    foot = terrain.to_height(np.array([[0.0, 0.0, -3.0]]), 0.0, 8)
    w.anemones = SimpleNamespace(n=1, foot=foot, up=np.array([[0.0, 1.0, 0.0]]), R=np.array([0.25]))
    fish, clown = int(w.cast.slots("wrasse")[0]), int(w.cast.slots("clownfish")[0])
    p = foot[0] + [0.05, 0.2, 0.0]
    assert (f.keep_off(clown, p) == p).all()
    q = f.keep_off(fish, p)
    assert np.linalg.norm(q - foot[0] - [0, 0.2, 0]) >= 1.2 * 0.25
    far = p + [1.5, 0.3, 0]
    assert (f.keep_off(fish, far) == far).all()
