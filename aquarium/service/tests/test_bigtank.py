"""The big tank's world (aquarium/service/world/bigtank.py): it runs, speaks the wire format, and nothing swims through the glass."""
import numpy as np
import pytest
from scipy.spatial import cKDTree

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
    """A minute of the tank as it runs itself, then every event asked for once, with each animal's true outline against the glass, the sand and
    every other animal, four times a second."""
    w = B.World(None, 5, VIEWS)
    glass, low, touch, seen, ask = -9.0, 9.0, (9.0, None), set(), list(B.EVENTS)
    for n in range(9 * 60 * 60):
        w.step()
        if n > 60 * 60 and n % 60 == 0:
            w.next = {k: 1e9 for k in w.next}                     # from here only what is asked for happens
            ask = [e for e in ask if not w.event(e)]
            if not ask and not any(a.busy() for a in w.animals):
                break
        if n % 15 == 0:
            hulls = [a.hull()[:, :3] for a in w.animals]
            glass, low = max(glass, max(h[:, 2].max() for h in hulls)), min(low, min(h[:, 1].min() for h in hulls))
            seen.update(f"{s['name']}_{a.do}" for a, s in zip(w.animals, w.kind))
            for i in range(len(hulls)):
                for j in range(i + 1, len(hulls)):
                    if np.linalg.norm(w.animals[i].pos - w.animals[j].pos) < 4.5:
                        d = cKDTree(hulls[i]).query(hulls[j])[0].min()
                        if d < touch[0]:
                            touch = (d, (w.kind[i]["name"], w.kind[j]["name"], round(w.t, 1)))
    return w, glass, low, touch, seen, ask


def test_nothing_through_the_glass_the_sand_or_each_other(run):
    w, glass, low, touch, _, _ = run
    assert glass < -.02, f"an animal reached {glass:.2f} m past the glass"
    assert low > w.tank["floor"] - .01, f"an animal went {w.tank['floor'] - low:.2f} m into the sand"
    assert touch[0] > .03, f"two animals touched: {touch}"


def test_every_event_happens(run):
    w, *_, seen, ask = run
    assert not ask, f"never begun: {ask}"
    assert {"manta_sweep", "manta_climb", "manta_bank", "sandtiger_pass", "blacktip_pass", "turtle_glass", "turtle_breathe", "turtle_rest"} <= seen, seen
    assert not any(a.busy() for a in w.animals), "an animal never finished what it was asked"


def test_message_and_event(run):
    w = run[0]
    m = w.message(seq=7, time=1.5)
    h = P.unpack_header(m[:P.HEADER_BYTES])
    surge, groups = P.unpack_state(h, m[P.HEADER_BYTES:])
    assert h.seq == 7 and sum(len(r) for _, _, r in groups) == w.cast.n
    for _, _, r in groups:
        assert np.allclose(np.linalg.norm(r["q"].astype(float) / 32767, axis=1), 1, atol=2e-4)
    assert isinstance(w.event("manta_sweep"), bool)
    assert all(len(r) == s["count"] for (_, _, r), s in zip(groups, w.cast.species))
    with pytest.raises(ValueError):
        w.event("whale")
    assert {"active", "on", "night", "events"} <= set(w.report())
