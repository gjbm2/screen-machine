"""The watchman goby, its shrimp and their burrow: where they live, that they move without a jump, what frightens them, the night."""
import json
import math
import struct
from types import SimpleNamespace

import numpy as np
import pytest

from aquarium.service import config
from aquarium.service import protocol as P
from aquarium.service.world import watchman as W
from aquarium.service.world.watchman import FLED, ON, SHUT, Watchmen

DT = 1 / 60
AXES = np.array([[0.6, 0, 0.8], [0.8, 0, -0.6], [0, 1.0, 0]])


def men(n=1, seed=3, night=0.0):
    m = Watchmen([(np.array([2.0 * i, -1.0, -2.0]), AXES) for i in range(n)], seed, night)
    for p in m.pairs:
        p.wait = 2.0
    return m


def run(m, seconds, night=0.0, level=0.0, each=None):
    out = []
    for i in range(round(seconds / DT)):
        if i % 6 == 0:
            for p in m.pairs:
                p.danger(level(i * DT) if callable(level) else level)
        m.step(DT, night(i * DT) if callable(night) else night)
        if each:
            out.append(each(m))
    return out


def until(m, what, most=900.0, **k):
    for i in range(round(most / 0.1)):
        if what(m.pairs[0]):
            return i * 0.1
        run(m, 0.1, **k)
    raise AssertionError("never")


def seen(m):
    """(goby, shrimp, sand) as drawn: hidden, place in the burrow's frame, heading."""
    g, s, _ = m.pairs[0].rows()
    return (g[0], *g[1:5], s[0], *s[1:5])


def test_nothing_jumps_and_they_keep_out_of_each_other():
    m = men()
    frights = {200: 1.3, 260: 2.0, 500: 1.2, 640: 2.0}
    r = np.array(run(m, 900, level=lambda t: next((v for a, v in frights.items() if a <= t < a + 0.5), 0.0), each=seen), float)
    for k, fast, turn in ((0, 1.0, 45.0), (5, 0.6, 8.0)):       # metres and radians a second: a small fish's bolt, a shrimp's flight
        there = (r[1:, k] == 0) & (r[:-1, k] == 0)
        step = np.diff(r[:, k + 1:k + 5], axis=0)[there]
        assert np.linalg.norm(step[:, :3], axis=1).max() < fast * DT
        assert np.abs(step[:, 3]).max() < turn * DT
        gone = np.flatnonzero(np.diff(r[:, k]) != 0)            # they come and go in the dark of the hole only
        assert len(gone) and (r[gone, k + 1] < -0.07).all()
    quiet = (r[:, 0] == 0) & (r[:, 5] == 0) & (np.abs(r[:, 4]) < 0.6)           # beside one another, never through
    g, s = r[quiet, 1:5], r[quiet, 6:10]
    for u in np.linspace(-0.030, 0.030, 9):                     # along the goby; along the shrimp
        a = g[:, :2] + u * np.c_[np.cos(g[:, 3]), np.sin(g[:, 3])]
        for v in np.linspace(-0.018, 0.018, 5):
            b = s[:, :2] + v * np.c_[np.cos(s[:, 3]), np.sin(s[:, 3])]
            assert np.linalg.norm(a - b, axis=1).min() > 0.0095
    assert 0.15 < (r[:, 5] == 0).mean() < 0.6                   # it is out a good part of the time, again and again
    assert (np.diff(r[:, 5]) < 0).sum() > 10


def test_a_flick_sends_the_shrimp_in_and_the_goby_stays():
    m = men()
    p = m.pairs[0]
    until(m, lambda p: p.out and p.sx.x > 0.02)
    run(m, 0.2, level=1.3)
    bend = max(abs(k[2]) for k in run(m, 0.3, level=1.3, each=lambda m: tuple(m.pairs[0].gk)))
    assert bend > 0.25                                          # its tail beats
    run(m, 0.4, level=1.3)
    assert p.rows()[1][0] and not p.rows()[0][0] and p.state == ON
    until(m, lambda p: p.out)                                   # and it comes back to its work


def test_a_fright_sends_both_in_head_first_and_the_goby_is_out_first():
    m = men()
    p = m.pairs[0]
    until(m, lambda p: p.out and p.sx.x > 0.02)
    way = run(m, 0.9, level=2.0, each=seen)
    assert p.state == FLED and way[-1][0] and way[-1][5]
    enters = next(w for w in way if w[1] < 0.0)
    assert abs(abs(enters[4]) - math.pi) < 0.3                  # its head goes in before its tail
    run(m, 60, level=1.0)
    assert p.state == FLED                                      # not while anything is about
    until(m, lambda p: not p.rows()[0][0])
    assert p.rows()[1][0] and abs(p.gyaw.x) < 0.2               # the goby, its face first
    a = until(m, lambda p: p.gx.x > 0.028)
    b = until(m, lambda p: not p.rows()[1][0])
    assert a > 5 and b > 8


def test_half_out_it_draws_back():
    m = men(seed=8)
    run(m, 5)
    run(m, 1, level=2.0)
    until(m, lambda p: -0.02 < p.gx.x < 0.008)
    r = np.array(run(m, 0.8, level=2.0, each=seen), float)
    assert r[-1, 0] and np.diff(r[:, 1]).max() < 0.0015 and np.abs(r[:, 4]).max() < 0.3


def test_shut_at_night():
    m = men()
    run(m, 30)
    run(m, 240, night=1.0)
    p = m.pairs[0]
    assert p.state == SHUT and p.rows()[0][0] and p.rows()[1][0] and p.plug.x == 1.0
    until(m, lambda p: p.gx.x > 0.03)                           # and in the morning the sand goes first
    assert p.plug.x == 0.0
    until(m, lambda p: p.out)
    assert men(night=1.0).pairs[0].plug.x == 1.0                # a world that starts at night starts shut


@pytest.mark.parametrize("length, menace, crowd, away, does", [
    (1.5, 1.0, False, 0.8, "in"), (0.6, 0.5, False, 0.7, "flicks"), (0.08, 0.0, False, 0.05, ""), (0.2, 0.0, True, 0.35, ""), (0.25, 0.0, False, 0.6, "")])
def test_what_it_minds(length, menace, crowd, away, does):
    m = men(seed=5)
    m.pairs[0].nerve = 1.0
    at = m.pairs[0].at + [0, 0, away]
    for _ in range(3):
        m.look(0, at[None], np.array([length]), np.array([menace]), np.array([crowd]), np.array([True]), 0.1)
        m.step(DT, 0.0)
    p = m.pairs[0]
    assert ("in" if p.state == FLED else "flicks" if p.flick_t > -1 else "") == does


def tile(path, height, size=121):
    x, z = np.meshgrid(np.linspace(-1.5, 1.5, size), np.linspace(-3, 0, size))
    v = np.stack([x, height(x, z), z], -1).reshape(-1, 3).astype("<f4")
    js = json.dumps({"meshes": [{"primitives": [{"attributes": {"POSITION": 0}}]}], "bufferViews": [{"byteOffset": 0}],
                     "accessors": [{"bufferView": 0, "count": len(v), "min": v.min(0).tolist(), "max": v.max(0).tolist()}]}).encode()
    js += b" " * (-len(js) % 4)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(struct.pack("<5I", 0x46546C67, 2, 28 + len(js) + v.nbytes, len(js), 0x4E4F534A) + js + struct.pack("<2I", v.nbytes, 0x004E4942) + v.tobytes())


def scene(tmp_path, height, things=()):
    tile(tmp_path / "assets" / "framework" / "sand_0_0.glb", height)
    d = tmp_path / "unreal" / "Live_a" / "scene"
    d.mkdir(parents=True)
    o = [{"role": "sand", "asset": "framework/sand_0_0.glb", "unreal": {"location_cm": [0, 0, 0]}}]
    (d / "reef.json").write_text(json.dumps({"objects": o + [{"role": "coral", "radius": r, "unreal": {"location_cm": [-100 * z, 100 * x, -100]}} for x, z, r in things], "features": []}))
    return d


EYE = np.array([0.0, 0.0, 3.0])
PANES = SimpleNamespace(sides=[(EYE, np.array([[0, 0.9, -0.4], [0, -0.9, -0.4], [0.9, 0, -0.4], [-0.9, 0, -0.4]]))], shows=lambda p, t: np.ones(len(np.atleast_2d(p)), bool))
OPEN = SimpleNamespace(distance=lambda p: np.full(len(p), 1.0))


def test_a_place_is_found_on_flat_sand_clear_of_the_corals_or_there_is_none(tmp_path):
    ripple = lambda x, z: -1.0 + 0.003 * np.sin(40 * x)         # noqa: E731
    m = Watchmen.load(scene(tmp_path / "a", ripple, [(0.3, -1.4, 0.2), (-0.5, -1.6, 0.3)]), 1, 0.0, PANES, OPEN)
    assert len(m.pairs) == 1
    p = m.pairs[0]
    assert abs(p.mouth[1] + 1.0) < 0.01 and -W.FAR_M < p.mouth[2] < -W.NEAR_M and p.axes[2][1] > 0.99
    assert np.allclose(np.cross(p.axes[0], p.axes[2]), p.axes[1]) and (EYE - p.mouth) @ p.axes[1] > 0            # the shrimp's side is the viewer's
    assert all(math.hypot(p.mouth[0] - x, p.mouth[2] - z) > r + 0.14 for x, z, r in ((0.3, -1.4, 0.2), (-0.5, -1.6, 0.3)))
    rough = Watchmen.load(scene(tmp_path / "b", lambda x, z: -1.0 + 0.05 * np.sin(25 * x)), 1, 0.0, PANES, OPEN)
    assert rough.n == W.BURROWS and not rough.pairs             # no place: the rows are there, hidden
    assert all((r["flags"] & P.HIDDEN).all() for _, _, r in rough.groups(5))
    rough.look(0, np.zeros((1, 3)), np.ones(1), np.ones(1), np.zeros(1, bool), np.ones(1, bool), 0.1)
    rough.step(DT, 0.0)
    none = Watchmen.load(tmp_path, 1)
    assert none.n == 0 and none.groups(0) == [] and len(none.rows(0)) == 0 and none.control_list() == [] and none.who() == []


def test_the_roster_is_the_same_wherever_they_live(tmp_path):
    d = scene(tmp_path, lambda x, z: -1.0 + 0 * x)
    a, b = Watchmen.load(d, 4), Watchmen.load(d, 4, 0.0, PANES, OPEN)
    assert not a.pairs and b.pairs and (a.rows(7) == b.rows(7)).all()
    g = b.groups(7)
    assert [(s, first, len(r)) for s, first, r in g] == [(W.GOBY, 7, 2), (W.SHRIMP, 9, 4)] and b.rows(7)["slot"].tolist() == list(range(7, 13))
    assert P.unpack_state(P.unpack_header((m := P.pack_state(g, (0,) * 8, seq=1, time=0.0, epoch=1))[:32]), m[32:])[1][1][2]["flags"].shape == (4,)
    q = g[0][2]["q"][0] / 32767
    assert abs(np.linalg.norm(q) - 1) < 1e-3


def test_on_the_real_sand_of_the_built_reef():
    here = config.built_scene()
    if not (here / "reef.json").is_file() or not W.tiles(here)[0]:
        pytest.skip("no built reef on this machine")
    from aquarium.service.views import windows
    from aquarium.service.world.terrain import Terrain
    from aquarium.service.world.window import Windows
    v, t = windows(), Terrain.load(here)
    win = Windows([v[k] for k in v if k.startswith("devtest")] or None)
    m = Watchmen.load(here, 1, 0.0, win, t)
    assert 1 <= len(m.pairs) <= 2
    made = json.loads((here / "reef.json").read_text())
    corals = [(np.array(o["unreal"]["location_cm"])[[1, 2, 0]] * [0.01, 0.01, -0.01], o["radius"]) for o in made["objects"] if o.get("radius") and o["role"] not in ("sand", "rock")]
    for p in m.pairs:
        sand = np.concatenate([W.points(f, p.mouth - 0.3, p.mouth + 0.3) for f in W.tiles(here)[0]]) - p.mouth
        x, y, z = (sand @ p.axes.T).T
        under = (np.abs(x) < 0.12) & (np.abs(y) < 0.05)
        assert under.sum() > 20 and z[under].max() < 0.0035     # no ripple comes up through the way
        round_ = np.hypot(x, y) < 0.13
        assert z[round_].min() > -0.024                         # and the mound's foot reaches the sand everywhere
        spots = np.array([p.world(*a) for a in ((0.036, -0.013, 0.02), (0.07, -0.02, 0.03), (0.05, 0.02, 0.01), (0.10, 0.0, 0.02))])
        assert win.shows(spots[:2], t).all() and (t.distance(spots) > -0.04).all()
        assert (t.distance(spots + [0, 0.25, 0]) > 0.12).all()
        assert all(np.linalg.norm(p.mouth - c) > r for c, r in corals)
