"""The hawkfish on the built reef: they sit on real corals, hop, hide and come out, and never jump, slide or go through anything.
A world of just these four and one shark to steer by hand: up in seconds."""
import json
from types import SimpleNamespace as NS

import numpy as np
import pytest

from aquarium.service import config
from aquarium.service.views import windows
from aquarium.service.world import cast as C
from aquarium.service.world import animals, features, terrain, water, window
from aquarium.service.world import hawkfish as H

DT = 1 / 60


@pytest.fixture(scope="module")
def reef():
    scene = config.built_scene()
    if not scene or not (scene / "reef.json").is_file():
        pytest.skip("no reef has been built on this machine")
    return scene, terrain.Terrain.load(scene)


def world(tmp_path, scene, rock, seed=1, night=0.0):
    rows = [s for s in json.loads(C.SPECIES.read_text())["species"] if s["name"] in ("hawkfish", "reef_shark")]
    rows = [{**s, "id": k} for k, s in enumerate(sorted(rows, key=lambda s: s["name"]))]
    (tmp_path / "species.json").write_text(json.dumps({"species": rows}))
    w = NS(cast=C.Cast(seed, tmp_path / "species.json"), rng=np.random.default_rng(seed), terrain=rock, tick=0, t=0.0, night=NS(level=night))
    v = windows()
    w.windows, w.water = window.Windows([v["devtest-l"], v["devtest-r"]]), water.Water(w.rng)
    w.animals, n = animals.Animals(w.cast, w.rng, rock.surface_y), w.cast.n
    col = lambda key: np.array([s["school"].get(key, 0) for s in w.cast.species], float)[w.cast.sp]
    w.school = NS(menace=col("menace"), react=col("react"), mild=np.zeros(n, bool), hunter=np.zeros(n, int), close=np.full(n, np.inf),
                  gap=np.full(n, np.inf), away=np.zeros((n, 3)))
    w.features = NS(c=features.Colonies.load(scene), used=[], _lived_in=lambda p, r: np.zeros(len(p), bool))
    w.hawkfish, w.shark = H.Hawkfish(w, scene, seed), int(w.cast.slots("reef_shark")[0])

    def run(seconds, each=None):
        for _ in range(round(seconds / DT)):
            w.tick, w.t = w.tick + 1, w.t + DT
            w.water.move(w.t, DT)
            w.hawkfish.step()
            if each:
                each()
    w.run = run
    return w


@pytest.fixture(scope="module")
def w(reef, tmp_path_factory):
    return world(tmp_path_factory.mktemp("cast"), *reef)


def test_each_sits_on_a_coral_that_a_window_shows(w):
    F, a = w.hawkfish.fish, w.animals
    assert 3 <= len(F) <= 4 and a.active[w.hawkfish.i].all()
    for f in F:
        assert 1.1 < -f.middle[2] < 4.0 and w.windows.shows(f.middle[None] + [0, 0.06, 0], w.terrain)[0]
        s = np.array([k for ways in f.home.perch for k in ways])
        assert len(f.home.perch) >= 4 and (s[:, H.CORAL] >= 0).all() and (w.hawkfish.corals.likes[s[:, H.CORAL].astype(int)] > 0).all()
        off = f.home.patch.spare(s[:, :6], f.L)                              # it touches, and is in it by no more than a skin
        assert np.abs(off).max() < 0.0015
    at = np.array([f.middle for f in F])
    assert np.linalg.norm(at[:, None] - at, axis=2)[~np.eye(len(F), dtype=bool)].min() > 0.99


def test_minutes_of_sitting_and_hopping(w):
    a, i, F = w.animals, w.hawkfish.i, w.hawkfish.fish
    was, most, still, spare = [a.pos[i].copy(), a.yaw[i].copy()], [0.0, 0.0], [], []
    lean = []
    first = [f.moves for f in F]

    def each():
        d = np.linalg.norm(a.pos[i] - was[0], axis=1)
        most[0], most[1] = max(most[0], d.max()), max(most[1], np.abs(H.wrap(a.yaw[i] - was[1])).max())
        still.append(d == 0)
        was[:] = a.pos[i].copy(), a.yaw[i].copy()
        if w.tick % 7 == 0:
            spare.append([f.home.patch.spare(row[None, :6], f.L)[0] for f, row in zip(F, w.hawkfish.rows)])
            lean.append(np.abs(a.roll[i] - w.hawkfish.rows[:, 5]).max())
    w.run(420, each)
    assert most[0] < 0.027 and most[1] < 0.37                                # metres, radians in a sixtieth: no jump
    assert np.mean(still) > 0.90                                            # what it does is sit, and it does not creep
    assert 3 <= np.mean([f.moves - k for f, k in zip(F, first)]) <= 10      # Coker et al. 2017: 5.6 in seven minutes
    assert np.min(spare) > -0.0045 and 0.005 < np.max(lean) < 0.08           # never into the coral, sitting or on its way; the surge rocks it a little
    assert all(np.linalg.norm(f.seat[:3] - f.middle) < 0.95 for f in F)


def test_a_shark_sends_it_down_and_it_comes_back(w):
    a, fled = w.animals, 0
    for f in w.hawkfish.fish:
        at, t0 = f.seat[:3].copy(), w.t
        a.active[w.shark], a.yaw[w.shark] = True, np.pi / 2

        def swim():
            a.pos[w.shark] = at + [-4 + 0.55 * (w.t - t0), 0.45, 0.25]
        w.run(9, swim)
        a.active[w.shark] = False
        fled += f.hid and f.at < 0
        assert f.hid
        w.run(1)
        assert f.seat[H.HOLLOW] > 0 or f.at >= 0
    assert fled >= len(w.hawkfish.fish) - 1                                 # one may find no way in: it lies still where it is
    w.run(90)
    assert not any(f.hid for f in w.hawkfish.fish)


def test_night_puts_them_to_bed_and_day_gets_them_up(w):
    w.night.level = 1.0
    w.run(75)
    a, i = w.animals, w.hawkfish.i
    assert all(f.abed and f.hid for f in w.hawkfish.fish) and a.asleep[i].all()
    at = a.pos[i].copy()
    w.run(60)
    assert (a.pos[i] == at).all()
    w.night.level = 0.0
    w.run(170)
    assert not any(f.hid or f.abed for f in w.hawkfish.fish)


def test_a_world_that_begins_at_night_and_one_without_corals(reef, tmp_path):
    scene, rock = reef
    w = world(tmp_path, scene, rock, 5, night=1.0)
    assert all(f.abed for f in w.hawkfish.fish)
    empty = tmp_path / "bare"
    empty.mkdir()
    (empty / "reef.json").write_text(json.dumps({"objects": []}))
    w = world(tmp_path, empty, rock)
    w.run(1)
    assert not w.hawkfish.fish and not w.animals.active[w.cast.slots("hawkfish")].any()
