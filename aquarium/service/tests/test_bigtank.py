"""The big tank's world (aquarium/service/world/bigtank.py): it runs, speaks the wire format, and nothing swims through the glass."""
import numpy as np
import pytest

from aquarium.service import protocol as P
from aquarium.service.world import bigtank as B
from aquarium.tools.bigtank_behave import turn

VIEWS = [{"eye": [x - .9, -.07, 2.5], "ll": [x - .825, -.464, 0], "lr": [x + .825, -.464, 0], "ul": [x - .825, .464, 0]} for x in (-1.99, 1.99)]


def test_quat_is_the_protocols():
    rng = np.random.default_rng(1)
    for yaw, pitch, roll in rng.uniform(-3, 3, (200, 3)):
        want = P.unreal_quat(yaw, pitch, roll)
        got = B.quat(turn(yaw, pitch, roll))
        assert min(np.abs(got - want).max(), np.abs(got + want).max()) < 1e-9


def test_cast_and_roster():
    c = B.Cast(3)
    r = c.roster()
    assert c.n == len(r) == sum(s["count"] for s in c.species) and list(r["slot"]) == list(range(c.n))
    assert all(set(s) >= {"id", "name", "mesh", "capacity", "wpo_cm"} for s in c.control_list())


@pytest.fixture(scope="module")
def run():
    """Three minutes of the tank as it runs itself, then every event asked for in turn, with how far each animal reached towards the glass and
    where it went."""
    w = B.World(None, 5, VIEWS)
    reach, low, high, far, seen = -9.0, 9.0, -9.0, 0.0, set()
    ask = list(B.EVENTS) * 2
    for n in range(12 * 60 * 60):
        w.step()
        if n > 3 * 60 * 60 and n % 60 == 0:
            if ask and not any(a.busy() for a in w.animals) and w.event(ask[0]):
                ask.pop(0)
            if not ask and not any(a.busy() for a in w.animals):
                break
        if n % 6 == 0:
            for a in w.animals:
                # the same bound the animals keep themselves to: half the span sideways, the raised or lowered wings, the body's length
                r = a.pos[2] + .5 * a.span * abs(a.A[2, 0]) + a.bl * (max(.51 * a.A[2, 1], -.33 * a.A[2, 1]) * (1 - .7 * a.held) + .60 * abs(a.A[2, 2]))
                reach, low, high, far = max(reach, r), min(low, a.pos[1]), max(high, a.pos[1]), max(far, abs(a.pos[0]), -a.pos[2])
                seen.add(a.do)
    return w, reach, low, high, far, seen


def test_nothing_through_the_glass_or_out_of_the_tank(run):
    w, reach, low, high, far, _ = run
    assert reach < -.05, f"an animal reached {reach:.2f} m past the glass"
    assert low > -1.5 and high < w.tank["surface"], (low, high)
    assert far < 14, far


def test_they_come_to_the_glass(run):
    w, *_, seen = run
    assert {"lap", "sweep", "climb", "bank"} <= seen, seen
    assert not any(a.busy() for a in w.animals), "an animal never finished what it was asked"
    assert len(w.history) >= 3


def test_message_and_event(run):
    w = run[0]
    m = w.message(seq=7, time=1.5)
    h = P.unpack_header(m[:P.HEADER_BYTES])
    surge, groups = P.unpack_state(h, m[P.HEADER_BYTES:])
    assert h.seq == 7 and sum(len(r) for _, _, r in groups) == w.cast.n
    for _, _, r in groups:
        assert np.allclose(np.linalg.norm(r["q"].astype(float) / 32767, axis=1), 1, atol=2e-4)
    assert isinstance(w.event("manta_sweep"), bool)
    with pytest.raises(ValueError):
        w.event("whale")
    assert {"active", "on", "night", "events"} <= set(w.report())
