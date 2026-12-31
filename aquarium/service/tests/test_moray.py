"""The moray: its holes stand in the built reef, it never leaps, it goes in and comes out, and the shader does what the service thinks."""
import json
import math
import shutil

import numpy as np
import pytest

from aquarium.service import protocol as P
from aquarium.service.world import moray as W
from aquarium.service.world.moray import DREAD_M, OUT, Hole, Moray
from aquarium.service.world.terrain import Terrain


def real_reef():
    try:
        from aquarium.tools.common import workspace
        scene = workspace() / "scene"
    except SystemExit:
        return None
    return scene if (scene / "reef_sdf.npz").is_file() and (scene / "reef.json").is_file() else None


HOLE = dict(lip=[-3.0, -0.8, -1.8], way=[0.3, 0.1, 0.95], most=0.34, rest=0.18, aim=[[0.02, -.1, .1, -.1, .1], [0.1, -.4, .5, -.3, .3], [0.34, -.5, .5, -.3, .3]],
            turn=[-0.9, 0.9], nod=[-0.4, 0.4], **{"in": -0.10}, near=[["brain_1.glb", -3.1, -0.9, -1.9]])
OTHER = {**HOLE, "lip": [2.5, -0.7, -2.2]}


def nobody():
    return np.zeros((0, 3)), np.zeros(0), np.zeros(0), np.zeros(0), np.zeros(0, int)


def one(at, length=0.2, speed=0.1, menace=0.0):
    return lambda: (np.atleast_2d(at).astype(float), np.array([length]), np.array([speed]), np.array([menace]), np.array([7]))


def run(m, seconds, who=nobody, night=0.0, each=None):
    for _ in range(int(seconds * 60)):
        m.step(1 / 60, night, 0.3, who)
        if each:
            each()


def scene(folder, at=(-3.1, -0.9, -1.9)):
    x, y, z = at
    (folder / "reef.json").write_text(json.dumps({"objects": [{"asset": "corals/brain_1.glb", "unreal": {"location_cm": [-100 * z, 100 * x, 100 * y]}}]}))
    (folder / "holes.json").write_text(json.dumps({"holes": [HOLE]}))
    return folder


def test_only_where_the_hole_still_is(tmp_path):
    assert Moray.load(scene(tmp_path), 1, holes=tmp_path / "holes.json").n == 1
    for m in (Moray.load(scene(tmp_path, (-3.1, -0.85, -1.9)), 1, holes=tmp_path / "holes.json"), Moray.load(tmp_path / "nowhere", 1), Moray([], 1)):
        run(m, 0.2)
        assert m.n == 0 and not m.groups(5) and not len(m.rows(5)) and not m.control_list() and not m.who()


def test_never_leaps_and_keeps_to_its_room():
    m = Moray([HOLE], 3)
    rng, fish, last = np.random.default_rng(1), np.array([[-2.7, -0.6, -1.3]]), [None, None]
    worst = [0.0, 0.0]

    def look():
        fish[0] += rng.normal(0, 0.01, 3) + 0.004 * (np.array([-2.7, -0.6, -1.3]) - fish[0])
        r = m.groups(0)[0][2][0]
        m._where()
        if m.gone or r["flags"] & P.TELEPORT:
            last[:] = [None, None]
            return
        if last[0] is not None:
            worst[0] = max(worst[0], np.linalg.norm(m.snout - last[0]))
            worst[1] = max(worst[1], math.acos(min(1.0, float(m.facing @ last[1]))))
        last[:] = [m.snout.copy(), m.facing.copy()]
        assert m.h.inside - 0.012 < m.x[OUT] < m.h.most + 0.012
    run(m, 60, one(fish), each=look)
    run(m, 6, one(fish + [0, 0.3, 0.3], 1.5, 0.8, 1.0), each=look)                  # a shark, for a while
    run(m, 40, one(fish), each=look)
    assert 0.006 < worst[0] < 0.016 and worst[1] < 0.06                          # m and rad a sixtieth of a second: 0.9 m/s as it bolts


def test_a_shark_sends_it_in_and_it_comes_out_by_degrees():
    m = Moray([HOLE], 5)
    m.hunger = 0.0
    run(m, 5)
    assert m.x[OUT] > 0.10
    shark = one(m.head + m.h.f * 0.6 * DREAD_M + [0.4, 0, 0], 1.45, 0.7, 1.0)
    run(m, 1.2, shark)
    assert m.x[OUT] < -0.03
    run(m, 20, shark)
    assert m.x[OUT] < m.h.inside + 0.01
    t0, seen = m.t, {}

    def note():
        for out in (0.0, 0.10):
            if m.x[OUT] > out:
                seen.setdefault(out, m.t - t0)
    run(m, 120, each=note)
    assert 5 < seen[0.0] < 60 and seen[0.10] - seen[0.0] > 3 and m.x[OUT] > 0.10


def test_what_does_not_frighten_it():
    m = Moray([HOLE], 5)
    run(m, 5)
    before = m.x[OUT]
    many = lambda: (m.head + np.random.default_rng(0).normal(0, 0.25, (400, 3)) + m.h.f * 0.9, np.full(400, 0.23), np.full(400, 0.4), np.zeros(400), np.arange(400))        # noqa: E731
    run(m, 10, many)                                                              # a big school going by
    assert m.fear == 0 and m.x[OUT] > before - 0.06
    run(m, 5, one(m.head + m.h.f * 0.22, 0.45, 0.1, 0.0))                         # a big fish right on it: it draws back, but not away
    assert m.fear == 0 and m.x[OUT] < before - 0.03


def test_it_looks_at_what_goes_by_and_gets_used_to_it():
    m = Moray([HOLE], 5)
    run(m, 3)
    at = m.head + m.h.f * 0.4 + m.h.r * 0.3
    def angle():
        m._where()
        return math.acos(float(m.facing @ (at - m.head)) / np.linalg.norm(at - m.head))
    was = angle()
    run(m, 2.5, one(at, 0.3, 0.4))
    assert m.watch == 7 and angle() < 0.5 * was
    run(m, 25, one(at, 0.3, 0.4))
    assert m.watch == -1


def test_it_moves_house_and_hunts_at_night():
    m = Moray([HOLE, OTHER], 2)
    m.leaves = 1.0
    for _ in range(120):                                                          # it may be back within the two minutes
        if m.gone:
            break
        run(m, 1)
    assert m.gone and m.groups(0)[0][2]["flags"][0] & P.HIDDEN
    seen = []
    m.back = m.t + 1
    run(m, 1.2, each=lambda: seen.append(int(m.groups(0)[0][2]["flags"][0])))
    assert any(f == P.TELEPORT for f in seen) and seen[-1] == 0 and m.x[OUT] < 0
    run(m, 90)
    assert m.x[OUT] > 0.08
    away = 0
    for seed in range(4):
        m = Moray([HOLE, OTHER], seed, night=1.0)
        for _ in range(240):                                                      # forty minutes, its mind only
            m.t += 10
            m._mind(10, 1.0)
            m.x[OUT] = m.h.inside if m.mood == "leave" else m.x[OUT]
            away += m.gone
    assert away > 400


@pytest.mark.skipif(not shutil.which("g++"), reason="the shader is compiled as C++")
def test_the_shader_puts_the_head_where_the_service_has_it():
    from aquarium.tools import moray_shape as M
    m = Moray([HOLE], 8)
    old, steps = None, []

    def check():
        nonlocal old
        r = m.groups(0)[0][2][0]
        m._where()
        p, spin, _ = M.pose(np.array([[50.0, 0, 0], [50.0 - W.SKULL[0], 0, 0]]), np.zeros(2), **M.from_record(r))
        x, y, z, w = r["q"] / 32767.0
        R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                      [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
        assert np.linalg.det(R) == pytest.approx(1, abs=1e-3)
        q = ((p * W.FRONT_M) @ R.T + r["p"]) @ P.C / 100
        assert np.linalg.norm(q[0] - m.snout) < 0.0008                             # what the bytes round off is under a pixel
        ahead = (q[0] - q[1]) / np.linalg.norm(q[0] - q[1])
        assert ahead @ m.facing > 0.9995
        if old is not None:
            steps.append(np.linalg.norm(q[0] - old))
        old = q[0]
    run(m, 20, each=check)
    assert max(steps) < 0.0025                                                     # no stairs while it sways


def test_the_holes_in_the_scene_file():
    """Each is a proved one: rock round it, dark within, nothing of the animal in sight when it is in; and none lies in another's room."""
    holes = json.loads(W.HOLES.read_text())["holes"]
    assert len(holes) >= 4 and {h["screen"] for h in holes} == {"devtest-l", "devtest-r"}
    for h in holes:
        p, o = h["proof"], Hole(h)
        assert p["sides"] >= 0.72 and p["deep_m"] >= 0.10 and p["open_in_2_6_12_cm"][1] <= 0.32 and p["hidden_when_in"] > 0.985
        assert 1.1 < p["behind_glass_m"] < 4.4 and h["most"] >= 0.17 and o.inside < 0
        for a in np.linspace(0, h["most"], 9):
            lo, hi, dn, up = o.limits(a)
            assert lo <= hi and dn <= up
    m = Moray(holes, 1)
    run(m, 1)
    assert m.n == 1


@pytest.mark.skipif(real_reef() is None, reason="needs the built reef")
def test_every_hole_stands_in_the_built_reef():
    """The neighbours are where they were; and by the reef's own distance grid the way out is water, and the far end of the body in or at rock."""
    m = Moray.load(real_reef(), 1)
    assert len(m.holes) == len(json.loads(W.HOLES.read_text())["holes"])
    ground = Terrain.load(real_reef())
    for h in m.holes:
        out, back = ground.distance(np.stack([h.lip + h.f * 0.10, h.lip + h.f * h.most])), ground.distance(np.stack([h.lip - h.f * a for a in (0.05, 0.1, 0.15, 0.2)]))
        print(h.lip.round(2), out.round(3), back.round(3))
        assert out.min() > -0.02 and back.min() < 0.12
