"""The penguins' pool (aquarium/service/world/penguins.py): what every scene's world must do (test_scenes.py's own checks), and what is this one's:
nothing passes through the glass, the floor, the rock or another bird; every event can be asked; a bird's shape comes through its record; the reflexes do
not chatter; and going in and out of the water does not jolt the others.

    aquarium/tools/builder_cpu.sh python -m pytest -q -s -p no:cacheprovider aquarium/service/tests/test_penguins.py
"""
from __future__ import annotations

import re
from collections import Counter

import numpy as np
import pytest

from aquarium.service.tests import test_scenes as TS
from aquarium.service.world import base
from aquarium.service.world import penguins as PW
from aquarium.service.world import penguins_body as BODY
from aquarium.service.world import penguins_steer as ST
from aquarium.service.world import solids as SO

SCENE = TS.Scene("aquarium.service.world.penguins")
CHECKS = ("who_is_there", "every_mesh_is_a_full_path", "the_message", "one_seed_is_one_world", "nothing_hangs_on_who_looks", "events_and_night", "a_setting_it_does_not_know")


@pytest.fixture(scope="module")
def scene():
    SCENE.name = "penguins"
    SCENE.first = SCENE.make()
    return SCENE


@pytest.mark.parametrize("check", CHECKS)
def test_as_every_scene(scene, check):
    getattr(TS, "test_" + check)(scene)


def test_its_cost(scene):
    """The whole tick with its message under the platform's 6 ms, and the step alone under this view's 4, in the middle; and with half the birds in the water."""
    TS.test_its_cost(scene)


def test_every_number_says_where_it_comes_from():
    def walk(d, where, said=False):
        said = said or any(k.startswith("why") for k in d)
        for k, v in d.items():
            if isinstance(v, dict) and k not in ("need",):
                walk(v, f"{where}.{k}", said)
            elif isinstance(v, (int, float)) and not isinstance(v, bool):
                assert said, f"{where}.{k}"
    sc = base.read("penguins")
    for k in ("eye", "window", "set", "seen", "bubbles"):
        walk(sc[k], k)
    for s in sc["species"]:
        walk(s, s["name"])


def test_ten_minutes_through_nothing():
    """Ten minutes. How deep any piece of any bird has been in anything, how long, and how two birds have met; and that nobody slides, snaps or shivers."""
    w = SCENE.make(seed=11)
    S, floor = w.S, w.pool.floor
    worst, met, apart, wet, still, jump = Counter(), Counter(), [], 0, 0, 0.0
    before, turned, crossing = {}, [], 0
    for n in range(10 * 3600):
        w.step()
        sw = w.swim
        if sw is None:
            before = {}
            continue
        X, who = sw.X, w.who
        assert np.isfinite(X).all()
        for j, i in enumerate(who):
            if i in before:
                jump = max(jump, float(np.linalg.norm(X[j] - before[i][0])) * 60)
                turned.append(float(np.linalg.norm(sw.xi[j, 3:])))
        before = {int(i): (X[j].copy(),) for j, i in enumerate(who)}
        if n % 6:
            continue
        wet += len(who)
        p = sw.p
        at = X[p.owner] + np.einsum("eij,ej->ei", sw.R[p.owner], p.r)
        body = np.tile(np.arange(BODY.PER) < BODY.NS, len(who))
        gap, _, kind, _ = SO.nearest_many(at[body], np.zeros(body.sum(), np.int64), S)
        deep = np.tile(BODY.HALF, len(who))[body] - gap
        for k in range(1, 8):
            q = deep[kind == k]
            if len(q):
                worst[SO.KINDS[k]] = max(worst[SO.KINDS[k]], round(float(q.max()), 3))
                met[SO.KINDS[k]] += int((q > .015).any())
        for a in range(len(who)):
            for b in range(a):
                if np.linalg.norm(X[a] - X[b]) < 1.0:
                    A, B = at[body].reshape(len(who), -1, 3)[a], at[body].reshape(len(who), -1, 3)[b]
                    d = np.linalg.norm(A[:, None] - B[None], axis=2) - BODY.HALF[:BODY.NS, None] - BODY.HALF[None, :BODY.NS]
                    apart.append(-float(d.min()))
                    crossing += d.min() < -.04
    share = {k: round(v / (10 * 600), 5) for k, v in met.items()}
    print(f"\npenguins, ten minutes: deepest {dict(worst)} m, share of looks with somebody over 1.5 cm in {share}; two birds: deepest {max(apart, default=0):.3f} m, "
          f"over 4 cm on {crossing} of {len(apart)} near looks; fastest {jump:.2f} m/s; turning, 99.9 in 100 under {np.percentile(turned, 99.9):.1f} rad/s; {w.touched()}")
    assert max(worst.values(), default=0) < .05 and max(apart, default=0) < .07 and jump < 5.0
    assert crossing <= .01 * max(len(apart), 1)


def test_every_event_can_be_asked_once():
    w = SCENE.make(seed=3)
    for name in PW.EVENTS:
        for _ in range(40):                                                 # it is taken up when a bird can: at once, or when one is in
            if w.event(name):
                break
            for _ in range(60):
                w.step()
        else:
            pytest.fail(name)
    for _ in range(150 * 60):
        w.step()
    done = {re.sub(r"\W", "_", k) for k in w.counts}
    print("\ncounts after asking everything once:", dict(w.counts))
    assert {"plunges", "wades_in"} & done and {"dives", "comes_up", "goes_ashore"} <= done


def test_a_shape_comes_through_its_record():
    from aquarium.tools import penguins_motion as M
    w = SCENE.make(seed=2)
    worst = 0.0
    for _ in range(20):
        for _ in range(30):
            w.step()
        rec = w._write()["humboldt"]
        pose = w.birds.pose()
        for i in w.who[:6]:
            a = M.points(pose, i, w.birds.g)
            b = M.points(M.sent(rec["bend"][i] / 127, rec["k"][i] / 127, rec["x"][i] / 127), gains=w.birds.g)
            worst = max(worst, float(np.linalg.norm(a - b, axis=1).max()))
    print(f"\na bird from its record is within {worst * 100:.1f} cm of the bird, everywhere")
    assert worst < .03


def test_going_in_does_not_jolt_the_others():
    """The bodies in the water are dealt anew when somebody joins or leaves: the rest must feel nothing."""
    a, b = SCENE.make(seed=6), SCENE.make(seed=6)
    for w in (a, b):
        w.life.step = lambda *_, **__: None                                 # the same wishes from here on
    for _ in range(120):
        a.step()
        b.step()
        b._become(np.arange(len(b.who)), np.zeros(0, np.int64), None)
    assert len(a.who) == len(b.who) and np.abs(a.swim.X - b.swim.X).max() < 1e-9 and np.abs(a.swim.xi - b.swim.xi).max() < 1e-8


def test_no_reflex_chatters():
    from aquarium.tools import penguins_motion as M
    assert M.chatter(10.0) < .10


def test_the_night_is_empty():
    w = SCENE.make(seed=4, night=1.0)
    n = []
    for _ in range(5 * 3600):
        w.step()
        n.append(len(w.who))
    print(f"\nat night {np.mean(n):.2f} birds in the water on average")
    assert np.mean(n) < 1.5
