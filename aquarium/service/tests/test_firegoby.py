"""The fire gobies: their holes in the sand, hanging over them, bolting in, coming out by degrees, the night."""
import json
from types import SimpleNamespace as NS

import numpy as np
import pytest

from aquarium.service import protocol as P
from aquarium.service.world import firegoby as F
from aquarium.service.world.terrain import Terrain
from aquarium.service.world.water import Water
from aquarium.service.world.window import Windows

DT = 1 / 60
NOBODY = NS(L=np.array([0.3, 1.45, 0.06]), pos=np.full((3, 3), -20.0), v=np.zeros(3), active=np.ones(3, bool))
MENACE = np.array([0.0, 1.0, 0.0])


@pytest.fixture(scope="module")
def reef(tmp_path_factory):
    """A floor of sand with three rocks on it, and rubble on the sand; the folder says where."""
    lo, cell = np.array([-4.0, -1.8, -5.0]), 0.1
    g = lo + cell * np.stack(np.meshgrid(np.arange(81), np.arange(30), np.arange(51), indexing="ij"), -1)
    rock = [np.linalg.norm(g - c, axis=-1) - r for c, r in (((-1.6, -1.0, -2.6), 0.6), ((1.5, -1.1, -2.2), 0.5), ((0.0, -0.9, -4.2), 0.8))]
    t = Terrain(np.minimum(np.min(rock, 0), g[..., 1] + 1.2), lo, cell, [])
    rng = np.random.default_rng(1)
    p = np.c_[rng.uniform(-3, 3, 2500), np.full(2500, -1.0), rng.uniform(-4.4, -0.8, 2500)]
    for _ in range(8):
        p[:, 1] -= np.clip(t.distance(p), -0.1, 0.3)
    p = p[p[:, 1] < -1.1]
    d = tmp_path_factory.mktemp("reef")
    objects = [{"role": "rubble", "unreal": {"location_cm": [-100 * z, 100 * x, 100 * y]}} for x, y, z in p]
    (d / "reef.json").write_text(json.dumps({"objects": objects, "features": []}))
    return d, NS(terrain=t, windows=Windows(None), anemones=None)


def alone(n=2, night=0.0, seed=3):
    """Pairs over holes in open sand, without a reef."""
    holes = [((3.0 * k, -1.0, -2.0), (0.0, 1.0, 0.0), 2.5 + k) for k in range(n)]
    w = F.FireGobies(holes, seed, night)
    w.watch(NOBODY.L, MENACE, np.zeros(3, bool))
    w.water = Water(np.random.default_rng(5))
    w.now = 0.0
    return w


def run(w, seconds, night=0.0, who=None):
    """Every tick: middle, nose and state of each."""
    out = []
    for _ in range(round(seconds / DT)):
        w.now += DT
        w.water.move(w.now, DT)
        if who is not None:
            w.look(who)
        w.step(DT, night, w.water)
        out.append([(g.x, g.y, g.z, g.yaw, g.pitch, g.state, g.hidden, g.fold) for g in w.fish])
    return np.array(out, float)


def shark(at, v=0.6):
    a = NS(**{**vars(NOBODY), "pos": NOBODY.pos.copy(), "v": np.array([0.0, v, 0.0])})
    a.pos[1] = at
    return a


def test_holes_are_in_sand_that_a_window_shows(reef):
    d, w = reef
    for seed in range(3):
        g = F.FireGobies.load(d, seed, 0.0, w)
        assert len(g.holes) == 2 and len(g.fish) == 4 and g.n == 6
        for h in g.holes:
            assert abs(float(w.terrain.distance(h.at + [0, F.GRID_M, 0]))) < 0.01 and h.up[1] > 0.95 and h.at[1] < -1.1        # on it, not in it, and level
            assert -4 <= h.at[2] <= -1.1 and w.windows.shows(h.at[None] + [0, 0.1, 0], w.terrain)[0]
        assert np.linalg.norm(g.holes[0].at - g.holes[1].at) > 1.2
        assert min(float(w.terrain.distance(np.array([f.x, f.y, f.z]))) for f in g.fish) > 0.05


def test_without_sand_there_are_none(reef, tmp_path):
    _, w = reef
    assert F.FireGobies.load(tmp_path, 1, 0.0, w).n == 0                         # no scene at all
    (tmp_path / "reef.json").write_text(json.dumps({"objects": [{"role": "rock"}], "features": []}))
    g = F.FireGobies.load(tmp_path, 1, 0.0, w)
    g.look(NOBODY)
    g.step(DT, 0.0, Water(np.random.default_rng(1)))
    assert g.n == 0 and g.groups(5) == [] and g.control_list() == [] and len(g.rows(5)) == 0


def test_the_service_knows_who_there_is_without_a_reef(reef):
    d, w = reef
    a, b = F.FireGobies.load(d, 5), F.FireGobies.load(d, 5, 0.0, w)
    assert (a.rows(9) == b.rows(9)).all() and a.control_list() == b.control_list() and not a.holes and len(b.holes) == 2
    assert (a.groups(9)[0][2]["flags"] == P.HIDDEN).all() and len(a.groups(9)[0][2]) == 6
    a.look(NOBODY)
    a.step(DT, 0.0, Water(np.random.default_rng(1)))


def test_they_hang_over_the_hole_head_to_the_stream():
    w = alone()
    w.water.current[:] = 0
    o = run(w, 60)
    first = o[:300]
    assert np.linalg.norm(first[:, 0, :3] - first[:, 1, :3], axis=1).min() > 0.03   # nor at the start
    o = o[1200:]
    assert (o[..., 5] == F.HOVER).all()
    for i, g in enumerate(w.fish):
        d = o[:, i, :3] - w.holes[g.hole].at
        assert (np.hypot(d[:, 0], d[:, 2]) < 0.17).all() and 0.08 < d[:, 1].min() and d[:, 1].max() < 0.28 and d[:, 1].mean() > 0.11
    up_stream = np.arctan2(-w.water.current[0], w.water.current[2])
    assert np.abs(F.np.angle(np.exp(1j * (o[-1, :, 3] - up_stream)))).max() < 1.2
    apart = np.linalg.norm(o[:, 0, :3] - o[:, 1, :3], axis=1)
    assert apart.min() > 0.05                                                    # not through each other
    assert (o[..., 7].max(0) > 0.4).all() and (o[..., 7].mean(0) < 0.3).all()       # the fin flicks, and stands most of the time


def test_a_shark_sends_them_in_and_they_come_out_one_at_a_time():
    w = alone(1)
    run(w, 40, who=NOBODY)
    o = run(w, 1.2, who=shark((0.0, -0.3, -2.0), 1.5))
    assert o[-1, :, 6].all()                                                     # both inside in a second
    step = np.linalg.norm(np.diff(o[..., :3], axis=0), axis=-1)
    assert step.max() < 1.02 * F.TOP_M_S * DT + 0.0015
    both = (o[:, 0, 6] + o[:, 1, 6]) == 0
    assert np.linalg.norm(o[both, 0, :3] - o[both, 1, :3], axis=1).min() > 0.03
    o = run(w, 20, who=shark((0.0, -0.3, -2.0), 0.3))
    assert o[..., 6].all()                                                       # and stay there while it does
    o = run(w, 200, who=NOBODY)
    out = [int(np.argmax(o[:, i, 5] == F.OUT)) for i in range(2)]
    first = min(out)
    assert first * DT > 5 and abs(out[0] - out[1]) * DT > 3 and (o[-1, :, 5] == F.HOVER).all()
    i = int(np.argmin(out))
    high = o[first:, i, 1] - w.holes[0].mouth[1]
    assert np.argmax(high > 0.06) * DT > 4 and np.argmax(high > 0.11) * DT > 12     # by degrees
    a = np.diff(o[..., :3], 2, axis=0) / DT**2
    assert np.abs(a).max() < 16                                                   # nothing jerks


def test_nothing_jumps_whatever_happens():
    w = alone(2)
    rng = np.random.default_rng(2)
    o = []
    for k in range(14):
        near = rng.random() < 0.5
        o.append(run(w, rng.uniform(1, 25), who=shark((rng.uniform(-1, 4), -0.3, -2.0), 1.5) if near else NOBODY))
    o = np.concatenate(o)
    seen = (o[1:, :, 6] == 0) & (o[:-1, :, 6] == 0)
    move = np.linalg.norm(np.diff(o[..., :3], axis=0), axis=-1)
    assert np.isfinite(o).all() and move[seen].max() < 0.021
    nose = P.heading(o[..., 3], o[..., 4])
    turn = np.degrees(np.arccos(np.clip((nose[1:] * nose[:-1]).sum(-1), -1, 1)))
    assert turn[seen].max() < 60                                                 # a C-start, in five ticks, not in one
    below = o[..., 1] - np.repeat([h.mouth[1] for h in w.holes], 2)
    off = np.stack([np.hypot(*(o[:, i, [0, 2]] - w.holes[g.hole].at[[0, 2]]).T) for i, g in enumerate(w.fish)], 1)
    assert off[below < 0.0].max() < 0.08                                         # under the sand only down the hole


def test_night_in_the_hole_and_out_in_the_morning():
    w = alone(2)
    run(w, 20)
    o = run(w, 120, night=1.0)
    assert o[-1, :, 6].all() and np.linalg.norm(np.diff(o[..., :3], axis=0), axis=-1).max() < 0.006           # they go to bed without haste
    assert run(w, 20, night=1.0)[..., 6].all()
    o = run(w, 240, night=0.0)
    assert (o[-1, :, 5] == F.HOVER).all()
    assert alone(2, night=1.0).fish[0].hidden


def test_what_unreal_gets():
    w = alone(2)
    run(w, 3)
    (species, first, r), = w.groups(40, w.water)
    row = w.rows(40)
    assert species == F.ID and first == 40 and len(r) == len(row) == 6 <= F.CAPACITY and row["variant"].tolist() == [0, 0, 0, 0, 1, 1]
    assert (r["flags"] == 0).all() and (r["bend"][:4] >= 0).all() and (r["amp"][4:] == 0).all() and len(w.who()) == 6
    g = w.fish[1]
    same = P.records(np.array([[g.x, g.y, g.z]]), *(np.array([v]) for v in (g.yaw, g.pitch, g.roll, g.phase, g.pect, g.amp, g.pamp, g.fold)), np.array([g.c]) * P.FULL_K, 0)
    assert abs(w.groups(40)[0][2][1:2].view("u1").astype(int) - same.view("u1")).max() <= 1                  # packed as the protocol packs
    q = r["q"][4].astype(float) / 32767                                         # the hole stands upright, its low side the way it says
    assert np.allclose(q[:2], 0, atol=1e-3)
