"""The home reef's world (aquarium/service/world/home_reef.py): the checks every scene must pass, taken from test_scenes.py, and what is this scene's own:
nothing goes through the glass, the sand, the set or another animal over ten simulated minutes; every event is taken up; no reflex chatters, nothing snaps.

    aquarium/tools/builder_cpu.sh python -m pytest -q -s -p no:cacheprovider aquarium/service/tests/test_home_reef.py

AQ_MINUTES: how long the long run is, in the tanks' own minutes (ten: about four minutes of a processor). What it found stands in
aquarium/handover/wip/home-reef/world.md.
"""
from __future__ import annotations

import os

import numpy as np
import pytest

from aquarium.service import protocol as P
from aquarium.service import shapes
from aquarium.service.tests import test_scenes as T
from aquarium.service.tests.test_scenes import (test_events_and_night, test_every_mesh_is_a_full_path, test_its_cost, test_nothing_hangs_on_who_looks,      # noqa: F401
                                                test_one_seed_is_one_world, test_the_message, test_who_is_there, test_a_setting_it_does_not_know)
from aquarium.service.world import fins as FN
from aquarium.service.world import home_reef as H
from aquarium.service.world import solids as SO

MINUTES = float(os.environ.get("AQ_MINUTES", 10))
# how far a body's skin may be found inside a thing, metres: a touch gives by millimetres, and the thin tip of a tail, which would fold, by a little more
BODY, TAIL, OUT = .010, .025, .008
JOLT, SNAPS = 25.0, .001                        # metres a second squared from one step to the next; and the share of steps that may go over it
CHATTER = .25                                   # a side fin that beats 6.5 times a second, as the mandarin's does, honestly turns back in .215 of the steps; one that shakes reads .5 to 1 (test_fins.py)


@pytest.fixture(scope="module")
def scene():
    s = T.Scene("aquarium.service.world.home_reef", ms=T.STEP_MS)
    s.name = "home-reef"
    s.first = s.make()
    return s


def upright(w):
    """The seahorses' pieces in the world: (middle, half thickness, whose)."""
    p = w.hp
    solid = np.flatnonzero(w.touch_h.half > 0)
    own = p.owner[solid]
    return w.hswim.X[own] + np.einsum("eij,ej->ei", w.hswim.R[own], p.r[solid]), w.touch_h.half[solid], own + w.ho0


@pytest.fixture(scope="module")
def lived():
    """Ten minutes of both tanks, looked at ten times a second."""
    w = H.World(None, 1, T.VIEWS)
    b, S = w.b, w.S
    own = b.p.owner
    soft = np.flatnonzero(b.half > 0)                                      # the body's stations: not its fins
    tip = soft - b.first_piece[own[soft]] == FN.NS - 1
    worst = {k: (-1.0, "") for k in ("body", "tail", "out", "pair", "horse", "shrimp")}

    def put(key, deep, who):
        m = int(np.argmax(deep))
        if deep[m] > worst[key][0]:
            worst[key] = (float(deep[m]), f"{who(m)} at {w.t:.1f} s")
    name = lambda i: f"{w.life.name[i]}{i}"                                # noqa: E731
    log, last, going, jolt = [], w.lX.copy(), np.zeros_like(w.lX), []
    finite = True
    for k in range(int(MINUTES * 3600)):
        w.step()
        v = (w.lX - last) * 60
        jolt.append(np.linalg.norm(v - going, axis=1) * 60)
        last, going = w.lX.copy(), v
        if 1200 <= k < 2400:
            log.append(b.controls())
        if k % 6:
            continue
        at = b.X[own] + np.einsum("eij,ej->ei", b.R[own], b.p.r)
        q, room = np.ascontiguousarray(at[soft]), w.room[own[soft]]
        gap, _, kind, which = SO.nearest_many(q, room, w.still)
        into = b.half[soft] - gap
        about = lambda ix: (lambda m: f"{name(own[soft][ix][m])} in {SO.KINDS[kind[ix][m]]} {which[ix][m]}")      # noqa: E731,B023
        put("body", into[~tip], about(~tip)), put("tail", into[tip], about(tip))
        box = np.array([w.tanks[r].box for r in room])
        put("out", np.maximum(box[:, ::2] - q, q - box[:, 1::2]).max(1), lambda m: name(own[soft][m]))      # noqa: B023
        hx, hr, ho = upright(w)
        put("horse", hr - SO.nearest_many(np.ascontiguousarray(hx), w.room[ho], w.still)[0], lambda m: name(ho[m]))      # noqa: B023
        # everybody's thick parts against everybody else's
        n = w.n_shrimp
        c = np.concatenate([q[~tip], hx, w.lX[w.sh0:w.sh0 + n]])
        r = np.concatenate([b.half[soft][~tip], hr, .13 * w.sh_L])
        o = np.concatenate([own[soft][~tip], ho, w.sh0 + np.arange(n)])
        d = r[:, None] + r - np.linalg.norm(c[:, None] - c[None], axis=2) - 9 * ((o[:, None] == o) | (w.room[o][:, None] != w.room[o]))
        m = int(np.argmax(d))
        put("pair", d.ravel(), lambda m: f"{name(o[m // len(o)])} and {name(o[m % len(o)])}")      # noqa: B023
        put("shrimp", np.abs(SO.nearest_many(np.ascontiguousarray(w.sh_pos), w.sh_tank, w.still)[0]), lambda m: f"shrimp {m} off its ground")
        finite = finite and all(np.isfinite(a).all() for a in (w.lX, w.nx, b.xi, w.hswim.xi))
    chatter = FN.chatter(np.array(log))
    jolt = np.array(jolt[60:])
    print(f"\n{MINUTES:g} minutes. Deepest, mm: " + "; ".join(f"{k} {1000 * v:.1f} ({who})" for k, (v, who) in worst.items()))
    print("the steps that turn back, by control (worst fish):", np.round(chatter.max(0) if chatter.ndim > 1 else chatter, 3))
    for k, s in enumerate(w.life.names):
        ix = w.life.who[k]
        print(f"  {s}: jolts, m/s2: middle {np.median(jolt[:, ix]):.1f}, 99.9 in 100 under {np.percentile(jolt[:, ix], 99.9):.1f}, worst {jolt[:, ix].max():.1f}")
    print("touches an animal a minute", w.touched(), "\ncounts", dict(w.counts), "\ntime spent", w.life.spent())
    return {"w": w, "worst": worst, "chatter": chatter, "jolt": jolt, "finite": finite}


def test_nothing_goes_through_anything(lived):
    w = lived["worst"]
    assert lived["finite"]
    assert w["body"][0] < BODY and w["tail"][0] < TAIL and w["out"][0] < OUT, w
    assert w["pair"][0] < BODY, w["pair"]
    assert w["horse"][0] < BODY, w["horse"]
    assert w["shrimp"][0] < .012, w["shrimp"]                              # where two stones meet it steps from one to the other


def test_no_reflex_shakes(lived):
    assert lived["chatter"].max() < CHATTER, np.round(lived["chatter"], 3)


def test_nothing_snaps(lived):
    share = (lived["jolt"] > JOLT).mean(0)
    assert share.max() < SNAPS, share


def test_they_live(lived):
    """Each kind did its everyday things, and the clownfish kept to their anemone."""
    w = lived["w"]
    for what in ("pump_gust", "clown goes out", "clown sees off", "tang peck", "mandarin peck", "shrimp walks", "seahorse lets go", "seahorse holds on", "seahorse snaps"):
        assert w.counts.get(what, 0) > 0, (what, dict(w.counts))
    for i in range(3):
        assert np.linalg.norm(w.lX[i] - w.mid[0]) < .45


def test_every_event_is_taken_up():
    """Asked once, each is done within a minute and a half (a quarrel or a greeting needs somebody near enough)."""
    w = H.World(None, 2, T.VIEWS)
    does = {"clown_out": "clown goes out", "clown_see_off": "clown sees off", "tang_clean": "tang is cleaned", "mandarin_rise": "mandarin rises", "shrimp_walk": "shrimp walks",
            "shrimp_move": "shrimp changes ledge", "seahorse_snap": "seahorse snaps", "seahorse_move": "seahorse lets go", "pump_gust": "pump_gust"}
    for name in H.EVENTS:
        for _ in range(60 * 60):                                          # one busy with it already is asked again
            if w.event(name):
                break
            w.step()
        else:
            raise AssertionError(f"{name} was never heard")
        kind, _, what = name.partition("_")
        had = w.counts[does.get(name, "")]
        for _ in range(60 * 90):
            w.step()
            if w.counts[does[name]] > had if name in does else what in [w.life.on[i] for i in w.life.who[w.life.names.index(kind)]]:
                break
        else:
            raise AssertionError(f"{name} was never done")
    with pytest.raises(ValueError):
        w.event("no_such_thing")


def test_the_records_say_what_is_there():
    w = H.World(None, 3, T.VIEWS)
    for _ in range(90):
        w.step()
    h, _, groups, rows = T.parts(w.message(7, 1.5, epoch=4))
    assert h.seq == 7 and [g[0] for g in groups] == [s["id"] for s in w.cast.species]
    at = {a["slot"]: a for a in w.animals()}
    for (sid, first, got), s in zip(groups, w.cast.species):
        assert len(got) == s["count"] and got.dtype == P.rec_with(s["extra"])
        for j in range(len(got)):
            if first + j in at:
                assert np.allclose(got["p"][j], P.unreal_pos(at[first + j]["pos"]), atol=.01)
    assert {n for key in H.RECORDS for n in key.split(", ")} - {"the SHAPE message"} == {s["name"] for s in w.cast.species}      # what every field means is written down
    # the fingers: nine rows, a column a finger, to a tenth of a millimetre
    assert len(rows) == 9
    for j, row in enumerate(rows):
        a = np.asarray(row[-1])
        assert np.allclose(a[:, 1], 100 * w.nx[:, j, 0], atol=.01) and np.allclose(a[:, 2], 100 * w.nx[:, j, 1], atol=.01), j


def test_the_night():
    w = H.World(None, 4, T.VIEWS, night=1.0)
    for _ in range(900):
        w.step()
    assert float(w.nem_open.max()) < .75                                  # the anemones draw in
    assert w.life.asleep[:w.F].all() and w.counts["clown goes out"] == 0
    w.set_night(0.0)
    w.step()
    assert not w.life.asleep.any()
