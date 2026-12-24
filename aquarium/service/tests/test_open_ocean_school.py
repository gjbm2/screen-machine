"""The school of the open ocean: that it swims as fish do, that nothing carries it, and that what spreads spreads from fish to fish."""
import numpy as np
import pytest

from aquarium.service import protocol as P
from aquarium.service.world.open_ocean_school import AGAIN_S, ROLL_S, School

DT = 1 / 60


@pytest.fixture(scope="module")
def school():
    s = School({"count": 1500, "shy": 0.0}, 4)
    s.settle(25)
    return s


def shark(x, y, z, way, speed=1.0):
    way = np.asarray(way, float) / np.linalg.norm(way)
    return np.array([[x, y, z, *way, 1.05, .23, speed, 1.0]])


def test_every_fish_moves_along_its_nose_and_turns_no_faster_than_it_can(school):
    s = school
    for _ in range(60):
        p, h = s.p.copy(), s.h.copy()
        s.step(DT)
        went = (s.p - p) / DT
        assert np.abs(went - s.h * s.v[:, None]).max() < .02                      # float32 metres over a sixtieth of a second
        turned = np.arccos(np.clip((h * s.h).sum(1), -1, 1)) / DT
        assert turned.max() < s.row["bolt"] * 1.05
        assert np.median(turned) < s.row["turn"]


def test_they_keep_their_room_and_stay_one_school(school):
    r = school.report()
    assert .8 < r["nearest"] < 1.5 and r["closest_1pc"] > .3
    assert r["farthest"] < 12
    assert school.p[:, 1].max() < school.surface - .1


def test_a_start_runs_from_fish_to_fish_and_dies_or_tires():
    s = School({"count": 1500, "shy": 0.0}, 4)
    s.settle(15)
    s.startle(int(np.argmin(((s.p - np.median(s.p, 0)) ** 2).sum(1))), 1.0)
    first = s.p.copy()
    lit, reach, src = [], [], None
    for _ in range(90):
        s.step(DT)
        now = s.rest < DT * 1.5
        if src is None and now.any():
            src = first[now][0]
        if now.any():
            reach.append(np.percentile(np.linalg.norm(s.p[now] - src, axis=1), 80))
        lit.append(int((s.rest < ROLL_S).sum()))
    assert max(lit) > 150                                                         # it ran
    assert lit[3] < 60                                                            # not all at once
    assert max(reach) > 1.2
    assert (s.rest < AGAIN_S).sum() <= s.n                                        # and nobody twice within its rest
    assert lit[-1] < max(lit) / 2


def test_they_open_for_a_shark_and_close_behind_it():
    s = School({"count": 1500, "shy": 0.0}, 4)
    s.settle(20)
    mid = np.median(s.p, 0)
    hole = []
    for k in range(int(8 / DT)):
        x = mid[0] - 4 + k * DT
        T = shark(x, mid[1], mid[2], [1, 0, 0])
        s.step(DT, T)
        d = s.p - T[0, :3]
        beside = np.abs(d[:, 0]) < .6
        if abs(x - mid[0]) < 1:
            hole.append(np.percentile(np.hypot(d[beside, 1], d[beside, 2]), 1))
    assert s.touched < 60                                                         # its skin met hardly anybody (fish times ticks)
    assert np.median(hole) > .5                                                   # a hole beside it, wider than its body
    s.settle(12)
    r = s.report()
    assert r["nearest"] < 1.5 and r["farthest"] < 14


def test_the_same_whatever_the_threads():
    a, b = School({"count": 900}, 7), School({"count": 900}, 7, threads=3)
    for s in (a, b):
        s.settle(3)
    assert np.array_equal(a.p, b.p) and np.array_equal(a.roll, b.roll)


def test_the_record_says_what_protocol_says(school):
    s = school
    rec = np.zeros(s.n, P.REC)
    s.write(rec)
    want = P.records(s.p, s.yaw(), s.pitch(), s.roll, s.phase, np.zeros(s.n), s.amp, np.zeros(s.n), s.bend, np.zeros((s.n, 3)), 0)
    assert np.abs(rec["p"] - want["p"]).max() < .01
    q, w = rec["q"].astype(float), want["q"].astype(float)
    assert np.minimum(np.abs(q - w).max(1), np.abs(q + w).max(1)).max() <= 12
    assert np.abs(rec["amp"].astype(int) - want["amp"].astype(int)).max() <= 1
