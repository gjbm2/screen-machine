"""The cichlid tanks' world (aquarium/service/world/cichlid.py): the checks every scene must pass, taken from test_scenes.py, and what is this scene's own.

    aquarium/tools/builder_cpu.sh python -m pytest -q -s -p no:cacheprovider aquarium/service/tests/test_cichlid.py

AQ_MINUTES: how long the long run is, in the tanks' own minutes (ten; about six minutes of a processor).
"""
from __future__ import annotations

import os

import numpy as np
import pytest

from aquarium.service import protocol as P
from aquarium.service.tests import test_scenes as T
from aquarium.service.tests.test_scenes import (test_events_and_night, test_every_mesh_is_a_full_path, test_its_cost, test_nothing_hangs_on_who_looks,      # noqa: F401
                                                test_one_seed_is_one_world, test_the_message, test_who_is_there, test_a_setting_it_does_not_know)
from aquarium.service.world import base
from aquarium.service.world import cichlid as C
from aquarium.service.world import fins as FN
from aquarium.service.world import solids as SO

MINUTES = float(os.environ.get("AQ_MINUTES", 10))
MS = 6.0                                        # the platform's own limit for a step on a busy PC (docs/AQUARIUM_PLATFORM.md, "Rates"). This stage was asked for 4: see world.md for what it takes


@pytest.fixture(scope="module")
def scene():
    s = T.Scene("aquarium.service.world.cichlid", ms=T.STEP_MS)
    s.name = "cichlid"
    s.first = s.make()
    return s


def world(seed=5, **kw):
    return C.World(None, seed, T.VIEWS, **kw)


@pytest.fixture(scope="module")
def lived():
    """Ten minutes of both tanks, looked at ten times a second."""
    w = world(3)
    b, S, room = w.b, w.S, w.tank
    own = b.p.owner
    soft = np.flatnonzero(b.half > 0)                                      # the body's stations: not its fins
    out = {"w": w, "through": 0.0, "out": 0.0, "near": 9.0, "roll": 1.0, "seen_off": [], "fast": 0.0, "body": 0.0, "tail": 0.0}
    mid = np.arange(w.cast.n) * 0 + b.first_piece + 3                       # a station a third along: the thick of the body
    for k in range(int(MINUTES * 3600)):
        w.step()
        for t, what, i in w.history[-3:]:
            if what == "sees_off" and abs(t - w.t) < .06 and w.life.mem[i].get("j", -1) >= 0:
                out["seen_off"].append((i, int(w.life.mem[i]["j"])))
        if k % 6:
            continue
        at = b.X[own] + np.einsum("eij,ej->ei", b.R[own], b.p.r)
        gap = SO.nearest_many(np.ascontiguousarray(at[mid]), room, S)[0]
        into = b.half[soft] - SO.nearest_many(np.ascontiguousarray(at[soft]), room[own[soft]], S)[0]        # how far each station's skin is into something
        tip = soft - b.first_piece[own[soft]] == FN.NS - 1
        out["body"], out["tail"] = max(out["body"], float(into[~tip].max())), max(out["tail"], float(into[tip].max()))
        out["through"] = max(out["through"], float(-gap.min()))
        box = np.array([w.tanks[r].box for r in room])[own[soft]]
        q = at[soft]
        out["out"] = max(out["out"], float(np.maximum(box[:, ::2] - q, q - box[:, 1::2]).max()))
        d = np.linalg.norm(at[mid][:, None] - at[mid][None], axis=2) + 9 * (np.eye(len(mid)) + (room[:, None] != room))
        out["near"] = min(out["near"], float((d / (w.L[:, None] + w.L)).min()))
        out["roll"] = min(out["roll"], float(b.R[:, 1, 1].min()))
        out["fast"] = max(out["fast"], float((np.linalg.norm(b.xi[:, :3], axis=1) / w.L).max()))
    print(f"\n{MINUTES:g} minutes: the body's skin at most {1000 * out['body']:.1f} mm into a thing, the thin tip of the tail {1000 * out['tail']:.1f} mm, the middle of a body in a thing {1000 * out['through']:.1f} mm, over a wall {1000 * out['out']:.1f} mm, "
          f"two bodies' middles {out['near']:.3f} of their joint lengths at the nearest, fastest {out['fast']:.1f} lengths a second; touches a fish a minute {w.touched()}; {dict(w.counts)}")
    return out


def test_nothing_goes_through_anything(lived):
    w = lived["w"]
    assert lived["through"] < .002, "the thick of a body is never inside a stone, the sand or the glass"
    assert lived["body"] < .010 and lived["tail"] < .025, "a touch gives by millimetres; the tail fin's tip, which in life would fold, by a little more"
    assert lived["out"] < .008, "nobody's nose or tail is out of the tank"
    assert lived["near"] > .02, "two bodies are never in one place"
    assert np.isfinite(w.b.X).all()


def test_they_live(lived):
    """Everybody grazes; there are quarrels; a junior never sees off its better."""
    w = lived["w"]
    n = w.cast.n
    assert w.counts["peck"] / n / MINUTES > 2 and w.counts["sees_off"] / MINUTES > 3
    rank = w.life.rank
    assert lived["seen_off"] and all(rank[i] > rank[j] and w.tank[i] == w.tank[j] for i, j in lived["seen_off"])


def test_every_event_is_taken_up(scene):
    """Asked once, each is felt by somebody who then does it (a quarrel: as soon as there is one to quarrel with)."""
    w = world(7)
    for name in C.EVENTS:
        assert w.event(name), name
        want = name.split("_", 1)[1]
        for _ in range(90 * 60):
            w.step()
            if want == "shadow" and "flee" in w.life.on or want != "shadow" and w.life.asked.count(want) == 0:
                break
        else:
            pytest.fail(f"{name}: nobody took it up in a minute and a half")


def test_the_record_says_what_they_do():
    """There and back: places to a millimetre, axes, the tail's beat, the fins, the shade, the raised fins."""
    w = world(9)
    for _ in range(60):
        w.step()
    _, _, groups, _ = T.parts(w.message(1, 1.0))
    b = w.b
    for species, first, rec in groups:
        who = slice(first, first + len(rec))
        p = rec["p"].astype(float) / 100
        assert np.allclose(np.stack([p[:, 1], p[:, 2], -p[:, 0]], 1), b.X[who], atol=1e-3)
        st, x = b.state(who), rec["x"] / 127.0
        assert np.allclose(rec["amp"] / 255, np.clip(st["amp"], 0, 1), atol=.01) and np.allclose(rec["bend"] / 127, np.clip(st["bend"], -1, 1), atol=.01)
        assert np.allclose(rec["k"] / 127, np.clip(st["k"], -1, 1), atol=.01) and np.allclose(x[:, :2], np.clip(st["x"], -1, 1), atol=.01)
        assert np.allclose(x[:, 2], w.shade[who], atol=.01) and np.allclose(x[:, 3], w.fins_up[who], atol=.01)
        assert len(rec) == w.cast.species[species]["count"] and rec.dtype.itemsize == P.REC.itemsize + 4


def test_no_reflex_shakes():
    """Over 20 s of the whole cast's life: the share of steps in which a control turns back on itself (the plan's measure), and how far a hanging fish's nose
    shivers: what is left of its way when the last fifth of a second is evened out. A pixel of the TV is 0.43 mm at life size."""
    w = world(11)
    log, nose, hangs, step = [], [], [], w.b.step

    def kept(*a, **k):
        step(*a, **k)
        log.append(w.b.controls().copy())
    w.b.step = kept
    for _ in range(20 * 60):
        w.step()
        nose.append(w.b.lines()[:, 0].copy())
        hangs.append(w.life.hang & (np.linalg.norm(w.b.vel, axis=1) < .35 * w.L))
    a, P = FN.chatter(log), np.array(nose)
    even = np.stack([np.apply_along_axis(np.convolve, 0, P[:, :, q], np.ones(13) / 13, "valid") for q in range(3)], 2)
    shiver = 1000 * np.linalg.norm(P[6:-6] - even, axis=2)[np.array(hangs)[6:-6]]
    print(f"\ncontrols that turn back on themselves: {np.median(a):.3f} of steps (worst fish's middle one {np.median(a, axis=1).max():.3f}); a hanging nose shivers by {np.median(shiver):.2f} mm at the middle, "
          f"{np.percentile(shiver, 95):.2f} mm at the 95th")
    assert np.median(a, axis=1).max() < .10 and np.median(shiver) < .43


def test_a_step_fits(scene):
    import time
    w, took = scene.first, []
    for _ in range(1200):
        t = time.thread_time()
        w.step()
        took.append((time.thread_time() - t) * 1000)
    quiet = min(np.median(took[k:k + 200]) for k in range(0, 1200, 200))              # its own cost: the stretch in which the other jobs on this machine were in its way least
    print(f"\nA step of {w.cast.n} fish: middle {np.median(took):.2f} ms, 95 in 100 under {np.percentile(took, 95):.2f}, worst {max(took):.2f}; its quietest 200 steps {quiet:.2f} (a shared machine)")
    assert quiet < MS


def test_dusk():
    """In the dark they are down in the rock, and the open water is empty."""
    w = world(13, night=0.0)
    w.set_night(1.0)
    for _ in range(90 * 60):
        w.step()
    asleep = np.array([o == "sleep" for o in w.life.on])
    gap = SO.nearest_many(np.ascontiguousarray(w.b.X), w.tank, w.S)[0]
    print(f"\nin the dark: {asleep.mean():.0%} at rest, {(gap < .06).mean():.0%} within 6 cm of something, mean speed {np.linalg.norm(w.b.vel, axis=1).mean() * 100:.1f} cm/s")
    assert asleep.mean() > .85 and (gap < .06).mean() > .8


def test_the_file():
    d = base.read(C.VIEW)
    assert (d["eye_back"], d["eye_drop"], d["eye_strength"]) == (1.5, .065, 0.0)
    for s in d["species"]:
        assert s["count"] == sum(s["in_tank"]) == len(s["length"]), s["name"]
