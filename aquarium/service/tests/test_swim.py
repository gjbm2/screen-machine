"""The swimming core (aquarium/service/world/swim.py): animals move only by what their bodies do to the water."""
import numpy as np
import pytest

from aquarium.tools import bigtank_shark as F
from aquarium.tools import bigtank_shark_swim as SS

DT = 1 / 60
WHO = np.array([0])


def run(kind, seconds, wants=lambda t, m: None, beat=True):
    p, sp, w, m = SS.alone(kind)
    log = []
    for i in range(int(seconds / DT)):
        wants(i * DT, m)
        if beat:
            m.sense(w, WHO, DT)
            m.act(DT)
        w.step(DT)
        fwd = -w.R[0][:, 2]
        log.append((w.xi[0, :3] @ fwd, np.arctan2(fwd[0], -fwd[2]), np.arcsin(fwd[1]), w.X[0, 1]))
    return np.array(log), w, sp, m


def test_a_still_body_stays_where_it_is():
    """No beat, no weight in water, no current: nothing moves it."""
    log, w, sp, m = run("sandtiger", 5, beat=False)
    assert np.abs(w.X[0]).max() < 1e-6 and np.abs(log[:, 0]).max() < 1e-6


def test_the_sand_tiger_swims_at_its_measured_speed_by_its_tail_alone():
    """Beat rate and tail swing in, speed out: 0.65 m/s at 0.37 Hz is the measured figure (big-tank-propulsion.md), within a tenth."""
    k = F.KINDS["sandtiger"]
    log, w, sp, m = run("sandtiger", 45)
    speed = log[int(30 / DT):, 0].mean()
    assert speed == pytest.approx(k.speed, rel=.1)
    assert .65 < speed / m.hz[0] / k.metres < .9                  # body lengths a beat
    assert abs(np.degrees(log[int(30 / DT):, 2]).mean()) < 2      # level
    assert np.ptp(log[int(30 / DT):, 3]) < .1


def test_a_bent_spine_turns_it_and_a_wish_to_climb_lifts_it():
    def wants(t, m):
        m.turn[:] = np.radians(8) if 15 <= t < 25 else 0.0
        m.climb[:] = np.radians(8) if 28 <= t < 36 else 0.0
    log, w, sp, m = run("blacktip", 36, wants)
    turned = np.degrees(np.unwrap(log[:, 1])[int(25 / DT)] - np.unwrap(log[:, 1])[int(15 / DT)])
    assert 60 < turned < 100                                      # asked for 80 degrees to the right
    rose = log[-1, 3] - log[int(28 / DT), 3]
    assert .5 < rose < 1.3                                        # 8 s at 0.85 m/s up an 8 degree slope is 0.95 m


def test_a_glide_dies_away():
    def wants(t, m):
        m.speed[:] = F.KINDS["sandtiger"].speed if t < 20 else 0.0
    log, w, sp, m = run("sandtiger", 32, wants)
    assert log[-1, 0] < .75 * log[int(20 / DT), 0] and log[-1, 0] > 0


def test_the_tank_holds_together_with_its_sharks_on_their_own_bodies():
    from aquarium.service.world import bigtank
    w = bigtank.World(None, 3, propel="shark")
    sharks = [a for a in w.animals if getattr(a, "in_water", False)]
    assert len(sharks) == 3 and len(w.waters) == 1
    for _ in range(40 * 60):
        w.step()
    for a in sharks:
        assert np.isfinite(a.pos).all() and np.isfinite(a.A).all()
        assert w.tank["floor"] < a.pos[1] < w.tank["surface"] and a.pos[2] < 0
        assert .5 * a.k.speed < a.speed < 1.5 * a.k.speed
    assert len(w.message(1, 0.0)) > 0
    old = bigtank.World(None, 3)                                  # the published scene has no "propel": the live tank is on the old motion
    assert not old.waters
