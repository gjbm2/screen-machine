"""The big tank's world (aquarium/service/world/bigtank.py): it runs, speaks the wire format, and nothing swims through the glass."""
import json
from pathlib import Path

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
    glass, low, touch, seen, ask = -9.0, 9.0, (9.0, None), set(), list(w.events)      # this scene's events: those of the species in its cast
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


# ---------------------------------------------------------------------------------------------------------------- the school

SCHOOL_ROW = Path(__file__).with_name("bigtank_school_row.json")     # the row the school was built with, until the scene file has its own


@pytest.fixture(scope="module")
def schooled(tmp_path_factory):
    """Five minutes of the tank with a school in it (the scene's own row, else the one kept beside this file): every fish's snout, middle and tail
    tip against the glass, the sand, the surface and the true outline of every big animal near it, 15 times a second; once a second how the school holds
    together and how near two of its fish come."""
    scene = json.loads(B.SCENE.read_text())
    if not any(s["make"] == "school" for s in scene["species"]):
        scene["species"].append(json.loads(SCHOOL_ROW.read_text()))
    path = tmp_path_factory.mktemp("bigtank") / "big-tank.json"
    path.write_text(json.dumps(scene))
    w = B.World(None, 5, VIEWS, scene=path)
    at, sc = w.schools[0]
    glass, low, high, skin, spread, alone, body = -9.0, 9.0, -9.0, (9.0, None), [], [], 9.0
    for n in range(5 * 60 * 60):
        w.step()
        if n % 4 == 0:
            a, b = sc.ends()
            pts = np.concatenate([a, sc.pos, b])
            glass, low, high = max(glass, pts[:, 2].max()), min(low, pts[:, 1].min()), max(high, pts[:, 1].max())
            for an, kind in zip(w.animals, w.kind):
                near = np.linalg.norm(pts - an.pos, axis=1) < .7 * an.span + 1.0
                if near.any():
                    d = cKDTree(an.hull()[:, :3]).query(pts[near])[0].min()
                    if d < skin[0]:
                        skin = (d, (kind["name"], an.do, round(w.t, 1)))
        if n % 60 == 0:
            D = np.linalg.norm(sc.pos[:, None] - sc.pos[None], axis=-1)
            np.fill_diagonal(D, 9e9)
            spread.append(np.linalg.norm(sc.pos - sc.pos.mean(0), axis=1).mean())
            alone.append(D.min(1)[~sc.pilot].max())                  # a pilot may be off with its host
            i, j = np.nonzero(np.triu(D < .8))
            if len(i):
                e = sc.along(5)
                body = min(body, float(np.linalg.norm(e[i][:, :, None, :] - e[j][:, None, :, :], axis=-1).min()))
    return w, sc, glass, low, high, skin, np.array(spread), np.array(alone), body


def test_school_is_in_the_cast_and_on_the_wire(schooled):
    w, sc = schooled[:2]
    r = w.cast.roster()
    at = w.schools[0][0]
    assert w.cast.n == len(w.animals) + sc.n and list(r["slot"]) == list(range(w.cast.n))
    assert at == len(w.animals) and (r["species"][at:] == sc.row["id"]).all() and np.allclose(r["scale"][at:], sc.len) and (r["variant"][at:] == sc.variant).all()
    assert not hasattr(w.animals[0], "n") and all(a.rank is not None for a in w.animals), "the big animals' list holds only big animals"
    m = w.message(seq=3, time=2.0)
    h = P.unpack_header(m[:P.HEADER_BYTES])
    _, groups = P.unpack_state(h, m[P.HEADER_BYTES:])
    rec = groups[-1][2]
    assert len(rec) == sc.n and np.allclose(np.linalg.norm(rec["q"].astype(float) / 32767, axis=1), 1, atol=2e-4)
    assert np.allclose(rec["p"], P.unreal_pos(sc.pos), atol=1e-2) and "schools" in w.report()


def test_school_goes_through_nothing(schooled):
    w, sc, glass, low, high, skin, *_ = schooled
    assert glass < -.02, f"a fish reached {glass:.2f} m past the glass"
    assert low > w.tank["floor"] + .01 and high < w.tank["surface"] - .01, f"a fish left the water: lowest {low:.2f}, highest {high:.2f}"
    assert skin[0] > .05, f"a fish was in a big animal's outline: {skin}"


def test_school_stays_a_school_and_its_fish_apart(schooled):
    *_, spread, alone, body = schooled
    assert spread.max() < 6.0 and np.median(spread) > 1.0, f"the school's fish lie {np.median(spread):.1f} m from its middle as a rule, {spread.max():.1f} at most"
    assert (alone > 4.0).mean() < .10 and alone.max() < 8.0, \
        f"a fish that is no pilot was more than 4 m from any other {(alone > 4.0).mean():.0%} of the time, {alone.max():.1f} m at most"      # a loose school, not a ball
    assert body > .03, f"two fish's bodies came within {body:.3f} m"


def test_school_is_hardly_ever_stopped(schooled):
    """Keeping clear is steering: the last resort (bigtank_school.limits) should be rare. Per fish-minute."""
    sc = schooled[1]
    per = sc.report()["stopped per fish-minute"]
    assert per["outline"] < .2 and per["glass"] < .05 and per["sand"] < .05 and per["surface"] < .05 and per["walls"] < .05, per


def test_no_school_row_no_school():
    w = B.World(None, 5, VIEWS)
    if not any(s["make"] == "school" for s in w.cast.species):
        assert w.schools == [] and w.cast.n == len(w.animals) and "schools" not in w.report()
