"""The sea anemones: the world's half (when they open, close and flinch) and the shape that the shader makes of it."""
import shutil

import numpy as np
import pytest

from aquarium.service import protocol as P
from aquarium.service.world.anemones import SORTS, Anemones

DT = 1 / 60
FEATURES = [{"kind": "anemone", "sort": "magnifica" if k % 2 == 0 else "quadricolor", "pos": [1.0 * k, -0.5, -2.0], "normal": [0.1 * k - 0.3, 1, 0.2],
             "radius": 0.28 if k % 2 == 0 else 0.15} for k in range(8)]
NOBODY = np.zeros((0, 3)), np.zeros(0), np.zeros(0, bool), np.zeros((0, 3))


def run(w, seconds, night=0.0, who=NOBODY):
    """What each does (act: 1 open, 0 shut), as sim.py runs them."""
    out = []
    for k in range(round(seconds / DT / 2)):
        w.look(*who)
        w.step(2 * DT, night)
        out.append(w.act.copy())
    return np.array(out)


def test_each_has_its_own_time_and_none_moves_fast():
    w = Anemones(FEATURES, 3)
    o = run(w, 3000)
    shut = o < 0.7
    starts = np.argwhere(np.diff(shut.astype(int), axis=0) == 1)
    assert len(set(starts[:, 1])) >= 7 and np.diff(starts[:, 0]).min() * 2 * DT > 20     # nearly all of them, in 50 minutes, one at a time
    assert shut.sum(1).max() <= 4 and 0.1 < shut.mean() < 0.4                            # one or two are partly shut, as a rule; most are open
    assert np.abs(np.diff(o, axis=0)).max() / (2 * DT) < 0.06                            # of its whole way a second
    assert np.abs(np.diff(o, 2, axis=0)).max() < 4e-5                                    # without a jerk
    assert np.ptp(w.full) > 0.05 and len(set(w.R)) == w.n                                # no two alike


def test_night_closes_them_by_part():
    w = Anemones(FEATURES, 3)
    w.next = 1e9
    run(w, 400, night=1.0)
    assert (w.open < 0.75).all() and (w.open > 0.2).sum() >= 6


def test_a_shark_shuts_the_near_ones_and_they_open_again():
    w = Anemones(FEATURES, 3)
    w.next = 1e9                                                                 # their own rhythm would confuse it
    run(w, 700)
    shark = np.zeros((1, 3)), np.zeros(1), np.zeros(1, bool), w.foot[2:3]              # over the third of the magnificas, which come first
    run(w, 3, who=shark)
    o = run(w, 12)[-1]
    assert o[2] < 0.25 and o[0] > 0.95 and np.sum(o < 0.3) >= 2
    assert run(w, 700)[-1].min() > 0.95


def test_a_fish_in_the_tentacles_is_felt_there_and_forgotten():
    w = Anemones(FEATURES, 3)
    at = w.foot[0] + w.up[0] * 0.16 + w.x[0] * 0.5 * w.R[0]
    run(w, 1, who=(at[None], np.array([0.1]), np.array([False]), np.zeros((0, 3))))
    assert w.touch[0, 2] > 0.6 and w.touch[0, :2] == pytest.approx([0.5, 0], abs=1e-6) and w.touch[1:, 2].max() == 0 and w.nest.max() == 0
    run(w, 30)
    assert w.touch[0, 2] < 0.05
    w.felt(0, at)                                                                # the same, asked for
    run(w, 0.5)
    assert w.touch[0, 2] > 0.6 and w.knock[0] == 0 and w.goal[0] == 1
    run(w, 30)
    run(w, 1, who=(at[None], np.array([0.07]), np.array([True]), np.zeros((0, 3))))      # a clownfish is no stranger
    assert w.touch[0, 2] < 0.05 and w.nest[0, 2] > 0.8


def test_the_clownfish_bed_goes_down_with_the_crown():
    w = Anemones(FEATURES, 3)
    k = w.nearest(np.array([2.1, 0, -2.0]))
    high, wide = w.bed(k)
    w.open[k] = 0.0
    low, narrow = w.bed(k)
    assert w.foot[k, 0] == 2 and np.linalg.norm(low - w.foot[k]) < np.linalg.norm(high - w.foot[k]) and 0 < narrow < wide


def test_rows_and_records():
    w = Anemones(FEATURES, 3)
    rows, groups = w.rows(100), w.groups(100)
    assert list(rows["slot"]) == list(range(100, 108)) and rows["scale"][0] == pytest.approx(0.56, rel=0.11)
    assert [(g[0], g[1], len(g[2])) for g in groups] == [(60, 100, 4), (61, 104, 4)] and [c["id"] for c in w.control_list()] == [60, 61]
    x, y, z, s = groups[0][2]["q"][1] / 32767
    up = np.array([2 * (x * z + s * y), 2 * (y * z - s * x), 1 - 2 * (x * x + y * y)])
    assert up == pytest.approx(P.C @ w.up[1], abs=1e-3)                          # its column stands along the rock's normal
    m = P.pack_state(groups, (1, 0, .2, .1, .9, 0, 0, 0), seq=1, time=0.0, epoch=1)
    assert len(P.unpack_state(P.unpack_header(m[:32]), m[32:])[1]) == 2


def test_a_scene_without_them(tmp_path):
    (tmp_path / "reef.json").write_text('{"features": [{"kind": "anemone", "pos": [0, 0, -2], "radius": 0.2}]}')
    for w in (Anemones.load(tmp_path, 3), Anemones.load(tmp_path / "nowhere", 3)):
        run(w, 0.1)
        assert w.n == 0 and w.nearest(np.zeros(3)) == -1 and not w.groups(5) and not len(w.rows(5)) and not w.control_list()


@pytest.mark.skipif(not shutil.which("g++"), reason="the shader is compiled as C++")
@pytest.mark.parametrize("sort", list(SORTS))
def test_the_shape(sort):
    """The shader's own text: in one piece at any openness, no tentacle longer than it may be, and still from one frame to the next."""
    from aquarium.tools import anemone_shape as A
    v, f = A.names(sort)
    before = None
    for o in np.linspace(1, 0, 41):
        p, n, tell = A.pose(sort, v, open_=o, clock=0.3, amp=1.0, angle=1.0, touch=(0.5, 0.2, 1), nest=(-0.4, 0, 1))
        assert np.isfinite(p).all() and np.linalg.norm(n, axis=1) == pytest.approx(1, abs=1e-3)
        assert np.hypot(p[:, 0], p[:, 1]).max() < 75 and p[:, 2].min() > -26 and p[:, 2].max() < 80
        edges = np.linalg.norm(p[f[:, 0]] - p[f[:, 1]], axis=1)
        assert edges.max() < 14
        if before is not None:
            assert np.linalg.norm(p - before, axis=1).max() < 6                  # a fortieth of the way moves nothing far
        before = p
    rest = A.pose(sort, v)[0]
    for state in (dict(amp=1.0, angle=1.5), dict(amp=1.0, angle=4.6), dict(open_=0.0)):
        assert np.linalg.norm(A.pose(sort, v, **state)[0] - rest, axis=1).max() * 0.6 < 60       # cm at the largest size: the material's limit
    round_ = [A.pose(sort, v, clock=c, amp=1.0, angle=a)[0] for c, a in ((0, 0), (1, 2 * np.pi))]
    assert np.abs(round_[0] - round_[1]).max() < 0.02                            # the clock and the swell may wrap
