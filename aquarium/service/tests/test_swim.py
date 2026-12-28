"""The swimming core (aquarium/service/world/swim.py): animals move only by what their bodies do to the water."""
import numpy as np
import pytest

from aquarium.tools import bigtank_shark as F
from aquarium.tools import bigtank_shark_swim as SS

DT = 1 / 60
WHO = np.array([0])


def run(kind, seconds, wants=lambda t, m: None, beat=True, coast=False):
    p, sp, w, m = SS.alone(kind)
    if not coast:                                                 # steady beating: the measured figures are for a shark that keeps its tail going
        m.coast = 0.0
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


@pytest.mark.parametrize("kind", ["sandtiger", "blacktip"])
def test_a_shark_beats_and_coasts(kind):
    """Owner, 28 Dec: no animal swims with constant high effort; sometimes they coast. Asked for its cruising speed, a shark beats in runs
    and glides between them, its tail still a third to two thirds of the time, at about the speed asked; it glides a little nose down and
    beats a little nose up, and keeps its balance while it glides."""
    k = F.KINDS[kind]
    p, sp, w, m = SS.alone(kind)
    w.start(np.array([[0, 0, -.6]]))
    log = []
    for i in range(int(60 / DT)):
        m.climb[:] = np.clip(-.6 - w.X[0, 1], -.15, .15)          # keeps its depth, as its behaviour does in the tank
        m.sense(w, WHO, DT), m.act(DT), w.step(DT)
        log.append((float(m.u[0]), float(sp.amp[0]), np.degrees(m.pitch[0]), np.degrees(m.roll[0])))
    u, amp, pitch, roll = np.array(log)[int(20 / DT):].T
    still = (amp < .15).mean()
    assert .3 < still < .7, still
    assert u.mean() == pytest.approx(k.speed, rel=.1)
    edges = np.flatnonzero(np.diff((amp < .15).astype(int)) == 1)
    assert len(edges) >= 3, "it coasts more than once a minute"
    assert np.abs(pitch).max() < 12 and np.percentile(np.abs(roll), 95) < 2, (np.abs(pitch).max(), np.percentile(np.abs(roll), 95))


def test_a_glide_dies_away():
    def wants(t, m):
        m.speed[:] = F.KINDS["sandtiger"].speed if t < 20 else 0.0
    log, w, sp, m = run("sandtiger", 32, wants)
    assert log[-1, 0] < .75 * log[int(20 / DT), 0] and log[-1, 0] > 0


def test_the_tank_holds_together_with_its_sharks_on_their_own_bodies():
    from aquarium.service.world import bigtank
    from aquarium.tools import bigtank_shark_swim as SS
    w = bigtank.World(None, 3, propel="shark")
    sharks = [a for a, k in zip(w.animals, w.kind) if k["make"] == "shark"]                 # the grouper has a water of its own
    assert len(sharks) == sum(k["count"] for k in w.cast.species if k["make"] == "shark")
    assert all(getattr(a, "in_water", False) for a in sharks) and sum(isinstance(x, SS.Water) for x in w.waters) == 1
    for _ in range(40 * 60):
        w.step()
    for a in sharks:
        assert np.isfinite(a.pos).all() and np.isfinite(a.A).all()
        assert w.tank["floor"] < a.pos[1] < w.tank["surface"] and a.pos[2] < 0
        assert .5 * a.k.speed < a.speed < 1.5 * a.k.speed
    assert len(w.message(1, 0.0)) > 0
    old = bigtank.World(None, 3, propel="path")                   # no kind named: the sharks on the old motion, whatever the scene file says
    assert not any(isinstance(x, SS.Water) for x in old.waters) and not any(getattr(a, "in_water", False) for a, k in zip(old.animals, old.kind) if k["make"] == "shark")


# ------------------------------------------------------------------------------------------------------------ the green turtle

def test_the_turtle_swims_at_its_measured_beat_by_its_flippers_alone():
    """The measured stroke (4.2 s a beat) in, speed out: 0.56 m/s for a metre of shell, two and a half shell lengths a beat, with a surge on
    each down stroke (bigtank_turtle_swim.STRIDE). Straight and level with nothing steering it but its own reflex."""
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
    assert speed == pytest.approx(.56, rel=.12)
    assert 2.1 < speed * T.BEAT < 2.7                             # shell lengths a beat
    assert .08 < np.ptp(log[:, 0]) / 2 / speed < .30              # the surge and the coast within a beat
    assert abs(np.degrees(log[:, 1])).max() < 2 and np.ptp(log[:, 2]) < .3


def test_the_tank_holds_together_with_its_turtle_on_its_own_flippers():
    from aquarium.service.world import bigtank
    from aquarium.tools import bigtank_turtle_swim as TS
    w = bigtank.World(None, 3, propel="turtle")
    turtles = [a for a in w.animals if isinstance(a, TS.SwimTurtle)]
    assert len(turtles) == 1 and sum(isinstance(x, TS.Water) for x in w.waters) == 1      # (the grouper has a water of its own)
    w.event("turtle_breathe")
    top = -9.0
    for _ in range(60 * 60):
        w.step()
        top = max(top, turtles[0].pos[1])
    t = turtles[0]
    assert np.isfinite(t.pos).all() and np.isfinite(t.A).all()
    assert w.tank["floor"] < t.pos[1] < w.tank["surface"] and t.pos[2] < 0 and top < w.tank["surface"]
    assert 0 <= t.speed < .9
    assert top > w.tank["surface"] - .6                           # short of air, it has climbed by its flippers
    assert len(w.message(1, 0.0)) > 0
    old = bigtank.World(None, 3, propel="path")                   # the turtle on the old motion when the scene does not name it
    assert not any(isinstance(x, TS.Water) for x in old.waters) and not any(isinstance(a, TS.SwimTurtle) for a in old.animals)


def _two_turtles(Body, Reflex):
    from aquarium.service.world import swim as W
    from aquarium.tools import bigtank_turtle_swim as TS
    p = W.Pieces(np.repeat(np.arange(2), TS.PER))
    b = Body(p, slice(0, 2 * TS.PER), 2, [1.0, .8])
    yaw = np.radians(200)
    A = np.array([[np.cos(yaw), 0, np.sin(yaw)], [0, 1, 0], [-np.sin(yaw), 0, np.cos(yaw)]])
    w = W.Swim(p, [[0, -1.4, -3.0], [2.0, 3.0, -.9]], [np.eye(3), A], sink=np.zeros(2), righting=b.mass * W.G * TS.METACENTRE * b.L)
    w.start(np.array([[0, 0, -.3], -A[:, 2] * .3]))
    return p, b, w, Reflex(b)


def test_the_turtles_compiled_loops_are_the_numpy_ones():
    """bigtank_turtle_swim.py's pieces, reflex and walls are compiled; turtle_plain.py is the same arithmetic in numpy, through the drawn turtle's
    own stroke(). Two turtles of two sizes on each, steered through everything they do (turns, climbs, a folded flipper, settling on the sand,
    breathing at the surface, hanging, the glass), stay together for 600 steps."""
    from aquarium.service.tests import turtle_plain as P
    from aquarium.tools import bigtank_turtle_swim as TS
    a, b = _two_turtles(TS.Turtle, TS.Reflex), _two_turtles(P.Turtle, P.Reflex)
    who, worst, sand, glass = np.arange(2), 0.0, 0, 0
    for k in range(600):
        t = k * DT
        for p, body, w, m in (a, b):
            m.turn[:] = (.3 * np.sin(t * .9), -.5 if 3 < t < 6 else .1)
            m.climb[:] = (-.3 if t < 2 else .2, .35 * np.cos(t * .7))
            m.speed[:] = (.36, .30)
            m.fold[0] = (0, .8) if 4 < t < 7 else (0, 0)
            m.settle[0], m.breathe[1], m.hang[1], m.calm[0] = t > 7.5, 6.5 < t < 8.5, t > 9, t > 9
            m.gaze[0], m.lift[1] = (.3 * np.sin(t), .1), .4 if t < 1 else 0
            m.plunge[0] = 2 < t < 3.5
            m.room[:] = (1.0, .5 if 5 < t < 7 else 1.0)
            m.sense(w, who, DT)
            m.act(DT)
        fa, fb = a[3].push(-1.665, 3.35, -.10), b[3].push(-1.665, 3.35, -.10)
        sand, glass = sand + bool(np.abs(fb[:TS.PER, 0]).max() > 0), glass + bool(fb[TS.PER:, 2].min() < 0)
        for x, y in [(fa, fb), (a[0].r, b[0].r), (a[0].t, b[0].t), (a[0].n, b[0].n), (a[0].b, b[0].b), (a[0].ln, b[0].ln), (a[2].X, b[2].X), (a[2].R, b[2].R),
                     (a[2].xi, b[2].xi), (a[1].look, b[1].look), (a[1].phase, b[1].phase), (a[1].effort, b[1].effort), (a[3].nose, b[3].nose), (a[3].low, b[3].low)]:
            worst = max(worst, float(np.abs(x - y).max()))
        assert a[3].pressed == pytest.approx(b[3].pressed, abs=1e-8)
        a[2].step(DT, push=fa)
        b[2].step(DT, push=fb)
    assert worst < 1e-8
    assert sand > 5 and glass > 5                                 # and they did meet the sand and the glass


def _turtle_in_a_tank(do, seconds):
    from aquarium.tools import bigtank_turtle_swim as TS
    tank = {"floor": -1.665, "surface": 3.35}
    t = TS.SwimTurtle([0.0, .1, -5.0], np.radians(90), 1.0, tank["floor"], tank["surface"], seed=3)
    water = TS.Water([t], tank)
    log = []
    for i in range(int(seconds / DT)):
        if i == 300:
            t.tell(do)
        t.step(DT)
        water.step(DT)
        log.append((t.nose - tank["surface"], t.pos[1] - tank["surface"], np.degrees(t.pitch), t.do == do and t.stage))
    return t, np.array(log)


def test_the_turtle_puts_its_head_out_to_breathe():
    """It comes up nose first by its flippers, its nostrils clear the surface for a second or so by its own angle and its neck (nothing lifts
    it: its middle stays under), and it goes down again."""
    t, log = _turtle_in_a_tank("breathe", 55)
    out = log[:, 0] > .02
    assert out.sum() * DT > 1.0 and log[:, 0].max() > .08         # clearly out, for a second
    assert log[:, 1].max() < -.10                                 # its middle never reaches the surface
    assert 5 < log[out, 2].mean() < 35                            # nose up as it breathes
    assert t.do == "breathe" and t.stage == 2 or t.do == "cruise"  # and down again
    assert log[-1, 0] < -.3
    dive = log[np.nonzero(log[:, 3] == 2)[0][0]:]                 # nose down at once and stroking, as the real ones do (film: 40 degrees in a second or two)
    assert dive[:int(5 / DT), 2].min() < -12 and dive[:int(12 / DT), 1].min() < -1.0


def test_the_turtle_lives_by_its_own_states_in_whatever_room_it_has():
    """Nobody asks it anything. Its air runs low and it goes up; its room is made smaller round it and it swims back in, never jumping."""
    from aquarium.tools import bigtank_turtle_swim as TS
    tank = {"floor": -1.665, "surface": 3.35}
    t = TS.SwimTurtle([14.0, .1, -9.0], np.radians(90), 1.0, tank["floor"], tank["surface"], seed=3)
    t.room, t.air, t.tired, water, was, did = (-16.0, 16.0, -19.0), .35, 0.0, TS.Water([t], tank), t.pos.copy(), set()
    for i in range(int(100 / DT)):
        if i == 60:
            t.room = (-10.5, 10.5, -15.0)
        t.step(DT)
        water.step(DT)
        assert np.linalg.norm(t.pos - was) < .02
        was = t.pos.copy()
        did.add(t.do)
    assert "breathe" in did and t.air > .3
    assert abs(t.pos[0]) < 10.5 and -15 < t.pos[2] < 0


def test_a_touching_skin_presses_the_turtle_off_gently():
    """Contact is a force on its shell, and a last resort (it steers clear by looking ahead: bigtank_ahead.py). Told of a skin 3 cm off its right
    side it is eased to its left: no jump, and never as fast as a slide the eye would notice (0.10 m/s). Beyond 4 cm there is no force at all."""
    from aquarium.tools import bigtank_turtle_swim as TS
    went = []
    for gap in (None, .06, .03):
        t = TS.SwimTurtle([0.0, .1, -5.0], 0.0, 1.0, -1.665, 3.35, seed=3)
        water = TS.Water([t], {"floor": -1.665, "surface": 3.35})
        was, slide = t.pos.copy(), 0.0
        for i in range(60):
            t.step(DT)
            if gap is not None:
                t.bump(np.array([-1.0, 0.0, 0.0]), gap - t.pos[0])       # the skin stays where it is
            water.step(DT)
            assert np.linalg.norm(t.pos - was) < .02              # a body gathers speed: it does not jump
            was, slide = t.pos.copy(), max(slide, abs(float(water.swim.xi[0, :3] @ t.A[:, 0])))
        went.append(t.pos[0])
        assert slide < .10
    assert went[1] == went[0] and went[2] < went[0] - .005        # eased off, until there is a finger's water between them


def test_the_turtle_glides_level_and_leans_into_its_turns():
    """It weighs next to nothing in the water. At its cruise and slower it glides about half the time with its shell level, and slower means fewer
    strokes; in a turn it leans to the inside, is pulled round by its flippers' lift, and does not slide."""
    from aquarium.tools import bigtank_turtle_swim as TS
    beats = []
    for speed, turn in ((.46, 0.0), (.28, 0.0), (.46, .2)):
        p, body, w, m = TS.alone()
        w.start(np.array([[0, 0, -.35]]))
        log = []
        for i in range(int(50 / DT)):
            m.speed[:], m.turn[:], m.climb[:] = speed, turn, 0.0
            m.sense(w, WHO, DT)
            m.act(DT)
            w.step(DT, push=m.push())
            R = w.R[0]
            log.append((m.now[0], body.phase[0], np.degrees(m.pitch[0]), np.degrees(np.arcsin(-R[1, 0])), w.xi[0, :3] @ R[:, 0], body.held[0], np.degrees(-w.xi[0, 4]), w.sink[0]))
        log = np.array(log)[int(15 / DT):]
        beats.append((log[-1, 1] - log[0, 1]) / 35)
        assert log[:, 0].mean() > .85 * speed and np.abs(log[:, 4]).max() < .10 and np.abs(log[:, 7]).max() < 6      # metres a second, newtons
        if turn == 0:
            assert abs(log[:, 2].mean()) < 3 and log[:, 2].std() < 5 and (log[:, 5] > .5).mean() > .35
        else:
            assert 20 < log[:, 3].mean() < 60 and log[:, 6].mean() > 5
    assert beats[1] < .75 * beats[0] < .75 * .20


def test_the_turtle_starts_softly():
    """From rest its first strokes are small, so that its nose stays within ten degrees of level, and after nine seconds it is under way."""
    from aquarium.tools import bigtank_turtle_swim as TS
    p, body, w, m = TS.alone()
    m.speed[:] = TS.SwimTurtle.CRUISE
    pitch = []
    for i in range(int(9 / DT)):
        m.sense(w, WHO, DT)
        m.act(DT)
        w.step(DT, push=m.push())
        pitch.append(np.degrees(np.arcsin(-w.R[0][1, 2])))
    assert -8 < min(pitch) and max(pitch) < 10.5
    assert m.u[0] > .30                                           # and it is under way


def test_the_turtle_turns_as_hard_as_it_is_asked():
    """Asked for 35 degrees a second it gets there, and comes out of it. (A 250 kg green turtle in an aquarium turned about at up to 40 degrees a
    second, on a radius of 0.7 of its length: S. Licht, MIT/WHOI thesis 2008-13, known here from a summary of it only.)"""
    from aquarium.tools import bigtank_turtle_swim as TS
    p, body, w, m = TS.alone()
    m.speed[:] = TS.SwimTurtle.CRUISE
    rate = []
    for i in range(int(49 / DT)):
        m.turn[:] = np.radians(35) if 25 <= i * DT < 37 else 0.0
        m.sense(w, WHO, DT)
        m.act(DT)
        w.step(DT, push=m.push())
        rate.append(np.degrees(-w.xi[0, 4]))
    rate = np.array(rate)
    assert rate[int(30 / DT):int(37 / DT)].mean() > 30            # to the right, as asked
    assert abs(rate[-int(4 / DT):].mean()) < 3 and m.u[0] > .25   # straight again, and swimming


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
    m.coast = 0.0                                                 # its reflexes beating; a coasting shark's are test_a_shark_beats_and_coasts's
    w.start(np.array([[0, 0, -.6]]))
    log = []
    for i in range(1500):
        m.turn[:] = .2 if 700 < i < 1100 else 0.0
        m.sense(w, WHO, DT), m.act(DT), w.step(DT)
        log.append((sp.fin[0, 0, 0], sp.lean[0], w.xi[0, 3], w.xi[0, 5]))
    d = np.diff(np.array(log)[300:], axis=0)
    reverses = (np.sign(d[1:]) != np.sign(d[:-1])).mean(0)
    assert reverses.max() < .3, reverses
