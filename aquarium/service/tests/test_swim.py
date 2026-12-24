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
    old = bigtank.World(None, 3, propel="path")                   # no kind named: every animal on the old motion, whatever the scene file says
    assert not old.waters and not any(getattr(a, "in_water", False) for a in old.animals)


# ------------------------------------------------------------------------------------------------------------ the green turtle

def test_the_turtle_swims_at_its_measured_beat_by_its_flippers_alone():
    """The measured stroke (4.2 s a beat) in, speed out: 0.36 m/s for a metre of shell, a shell length and a half a beat, with a surge on each
    down stroke (bigtank_turtle_swim.py's table). Straight and level with nothing steering it but its own reflex."""
    from aquarium.tools import bigtank_turtle as T
    from aquarium.tools import bigtank_turtle_swim as TS
    p, body, w, m = TS.alone()
    m.slow = m.quick = 1.0                                        # the book beat, without a pause
    log = []
    for i in range(int(40 / DT)):
        m.speed[:] = 5.0
        m.sense(w, WHO, DT)
        m.act(DT)
        w.step(DT, push=m.push())
        fwd = -w.R[0][:, 2]
        log.append((w.xi[0, :3] @ fwd, np.arctan2(fwd[0], -fwd[2]), w.X[0, 1]))
    log = np.array(log)[-int(2 * T.BEAT / DT):]                   # its last two beats
    speed = log[:, 0].mean()
    assert speed == pytest.approx(.36, rel=.12)
    assert 1.3 < speed * T.BEAT < 1.7                             # shell lengths a beat
    assert .08 < np.ptp(log[:, 0]) / 2 / speed < .30              # the surge and the coast within a beat
    assert abs(np.degrees(log[:, 1])).max() < 2 and np.ptp(log[:, 2]) < .3


def test_the_tank_holds_together_with_its_turtle_on_its_own_flippers():
    from aquarium.service.world import bigtank
    from aquarium.tools import bigtank_turtle_swim as TS
    w = bigtank.World(None, 3, propel="turtle")
    turtles = [a for a in w.animals if isinstance(a, TS.SwimTurtle)]
    assert len(turtles) == 1 and len(w.waters) == 1 and isinstance(w.waters[0], TS.Water)
    w.event("turtle_breathe")
    top = -9.0
    for _ in range(60 * 60):
        w.step()
        top = max(top, turtles[0].pos[1])
    t = turtles[0]
    assert np.isfinite(t.pos).all() and np.isfinite(t.A).all()
    assert w.tank["floor"] < t.pos[1] < w.tank["surface"] and t.pos[2] < 0 and top < w.tank["surface"]
    assert 0 <= t.speed < .9
    assert top > t.level + 1.0                                    # asked to breathe, it has climbed by its flippers
    assert len(w.message(1, 0.0)) > 0
    old = bigtank.World(None, 3)                                  # the published scene has no "propel": the live tank's turtle is on the old motion
    assert not any(isinstance(x, TS.Water) for x in old.waters) and not any(isinstance(a, TS.SwimTurtle) for a in old.animals)


@pytest.mark.parametrize("kind", ["sandtiger", "blacktip"])
def test_the_compiled_core_is_the_numpy_one(kind):
    """swim.py's loops are compiled; swim_plain.py is the same arithmetic in numpy. Two identical sharks, one on each, stay together."""
    from aquarium.service.tests import swim_plain as P
    p, sp, w, m = SS.alone(kind)
    p2, sp2, w2, m2 = SS.alone(kind)
    sp2.shape = lambda: P.shape(sp2)
    for x in (w, w2):
        x.start(np.array([[0, 0, -.5]]))
    rng, worst = np.random.default_rng(2), 0.0
    for i in range(600):
        for mm in (m, m2):
            mm.turn[:], mm.climb[:], mm.speed[:] = .25 * np.sin(i / 200), .12 * np.sin(i / 130), mm.u0 * (1 + .4 * np.sin(i / 300))
        push = rng.normal(0, 2.0, p.r.shape) if i % 9 == 0 else None
        m.sense(w, WHO, DT), m.act(DT), w.step(DT, push=push)
        P.sense(m2, w2, WHO, DT), P.act(m2, DT), P.step(w2, DT, push=push)
        worst = max(worst, np.abs(w.xi - w2.xi).max(), np.abs(w.X - w2.X).max(), np.abs(w.R - w2.R).max(), np.abs(sp.fin - sp2.fin).max())
    assert worst < 1e-8, worst


@pytest.mark.parametrize("kind", ["sandtiger", "blacktip"])
def test_its_reflexes_do_not_chatter(kind):
    """A fin that answered the last step's turning would swing back and forth every step (it did: the blacktip's roll reversed on nine steps in
    ten). The fish feels its turning a tenth of a second late (swim.LAG), and its fins and tail move smoothly."""
    p, sp, w, m = SS.alone(kind)
    w.start(np.array([[0, 0, -.6]]))
    log = []
    for i in range(1500):
        m.turn[:] = .2 if 700 < i < 1100 else 0.0
        m.sense(w, WHO, DT), m.act(DT), w.step(DT)
        log.append((sp.fin[0, 0, 0], sp.lean[0], w.xi[0, 3], w.xi[0, 5]))
    d = np.diff(np.array(log)[300:], axis=0)
    reverses = (np.sign(d[1:]) != np.sign(d[:-1])).mean(0)
    assert reverses.max() < .3, reverses
