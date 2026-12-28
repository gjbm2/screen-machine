"""The goldfish tanks' world (aquarium/service/world/goldfish.py): the checks every scene must pass, taken from test_scenes.py, and what is this scene's own.

    aquarium/tools/builder_cpu.sh python -m pytest -q -s -p no:cacheprovider aquarium/service/tests/test_goldfish.py

AQ_MINUTES: how long the long run is, in the tanks' own minutes (ten).
"""
from __future__ import annotations

import os
import time

import numpy as np
import pytest

from aquarium.service import protocol as P
from aquarium.service.tests import test_scenes as T
from aquarium.service.tests.test_scenes import (test_events_and_night, test_every_mesh_is_a_full_path, test_its_cost, test_nothing_hangs_on_who_looks,      # noqa: F401
                                                test_one_seed_is_one_world, test_the_message, test_who_is_there, test_a_setting_it_does_not_know)
from aquarium.service.world import base
from aquarium.service.world import fins as FN
from aquarium.service.world import goldfish as G
from aquarium.service.world import goldfish_set as GS
from aquarium.service.world import solids as SO

MINUTES = float(os.environ.get("AQ_MINUTES", 10))
MS = 4.0                                        # what this stage was asked for


@pytest.fixture(scope="module")
def scene():
    s = T.Scene("aquarium.service.world.goldfish", ms=T.STEP_MS)
    s.name = "goldfish"
    s.first = s.make()
    return s


def world(seed=5, **kw):
    return G.World(None, seed, T.VIEWS, **kw)


GLASS = (np.array([.02, 9.0, .02]), np.array([.02, .02, .02]))      # how far inside the glass and the surface the box of tank_shell.room_for_animals lies (the floor: the gravel, a solid, `body`)


@pytest.fixture(scope="module")
def lived():
    """Ten minutes of both tanks, looked at ten times a second."""
    w = world(3)
    b, S, room, own = w.b, w.S, w.tank, w.b.p.owner
    soft = np.flatnonzero(b.half > 0)                                      # the body's stations: not its fins
    mid = b.first_piece + 4                                                # the middle of the body
    out = {"w": w, "through": 0.0, "body": 0.0, "out": 0.0, "near": 9.0, "roll": 0.0, "up": 1.0, "fast": 0.0, "stuck": np.zeros(w.cast.n), "deep": {}}
    was = b.X.copy()
    for k in range(int(MINUTES * 3600)):
        w.step()
        if k % 600 == 0:
            out["stuck"] += np.linalg.norm(b.X - was, axis=1) < .02 * w.L
            was = b.X.copy()
        if k % 6:
            continue
        at = b.X[own] + np.einsum("eij,ej->ei", b.R[own], b.p.r)
        out["through"] = max(out["through"], float(-SO.nearest_many(np.ascontiguousarray(at[mid]), room, S)[0].min()))
        gap, _, kind, _ = SO.nearest_many(np.ascontiguousarray(at[soft]), room[own[soft]], S)
        into = b.half[soft] - gap
        out["body"] = max(out["body"], float(into.max()))
        for m in np.unique(kind[into > .004]):
            out["deep"][int(m)] = max(out["deep"].get(int(m), 0), float(into[kind == m].max()))
        box = np.array([w.tanks[r].box for r in room])[own[soft]]
        past = np.maximum(box[:, ::2] - at[soft] - GLASS[0], at[soft] - box[:, 1::2] - GLASS[1]) + b.half[soft][:, None]     # the skin past the glass or the surface
        out["out"] = max(out["out"], float(past.max()))
        d = np.linalg.norm(at[mid][:, None] - at[mid][None], axis=2) + 9 * (np.eye(len(mid)) + (room[:, None] != room))
        out["near"] = min(out["near"], float((d / (w.L[:, None] + w.L)).min()))
        for i in np.flatnonzero(b.R[:, 1, 1] < 0)[:1]:
            print(f"over: {w.t:.1f} s, fish {i}, {w.life.on[i]}, asked {w.life.pitch[i]:.2f}, nose {b.fwd[i, 1]:.2f}, at {(b.X[i] - w.origin[room[i]]).round(2)}, touching {b.half[mid[i]] - SO.nearest_many(np.ascontiguousarray(at[mid]), room, S)[0][i]:.3f}")
        out["roll"], out["up"] = max(out["roll"], float(np.abs(b.R[:, 1, 0]).max())), min(out["up"], float(b.R[:, 1, 1].min()))
        out["fast"] = max(out["fast"], float((np.linalg.norm(b.xi[:, :3], axis=1) / w.L).max()))
    print(f"\n{MINUTES:g} minutes: the body's skin at most {1000 * out['body']:.1f} mm into a thing ({ {k: round(1000 * v, 1) for k, v in out['deep'].items()} } by kind), its middle {1000 * out['through']:.1f} mm, "
          f"the skin past the glass or surface {1000 * out['out']:.1f} mm, two middles {out['near']:.3f} of their joint lengths at the nearest, leaning over by {np.degrees(np.arcsin(out['roll'])):.0f} degrees at most, its back's way up at least {out['up']:.2f}, fastest {out['fast']:.1f} lengths a second; "
          f"ten-second stretches without a move, each: {out['stuck'].astype(int).tolist()}; touches a fish a minute {w.touched()}; {dict(w.counts)}")
    print("time in each:", {k: {q: round(v, 2) for q, v in d.items()} for k, d in w.life.spent().items()})
    return out


def test_nothing_goes_through_anything(lived):
    w = lived["w"]
    assert np.isfinite(w.b.X).all()
    assert lived["through"] < .001, "the middle of a body is never inside a stone, the castle, the gravel or the glass"
    assert lived["body"] < .010, "a touch gives by millimetres"
    assert lived["out"] < .004, "nobody is out of the tank"
    assert lived["near"] > .10, "two bodies are never in one place"
    assert lived["roll"] < .85 and lived["up"] > -.1, "nobody rolls over (one that digs steeply may stand on its nose)"


def test_they_live(lived):
    w = lived["w"]
    n = w.cast.n
    assert w.counts["peck"] / n / MINUTES > 2 and w.counts["noses"] / MINUTES > .5 and w.counts["breathes"] >= 1


def test_every_event_is_taken_up():
    """Asked once, each is felt by somebody who then does it."""
    w = world(7)
    for name in G.EVENTS:
        assert w.event(name), name
        want = name.split("_", 1)[1]
        for _ in range(90 * 60):
            w.step()
            if want == "shadow" and "flee" in w.life.on or want == "feed" and "feed" in w.life.on or want not in ("shadow", "feed") and w.life.asked.count(want) == 0:
                break
        else:
            pytest.fail(f"{name}: nobody took it up in a minute and a half")
    for _ in range(12 * 60):                                               # (after the shadow nobody is hurt, and life goes on)
        w.step()
    assert np.isfinite(w.b.X).all()


def test_the_record_says_what_they_do():
    """There and back: places to a millimetre, and fins.py's own two numbers (v2 sends nothing of its own)."""
    w = world(9)
    for _ in range(90):
        w.step()
    _, _, groups, _ = T.parts(w.message(1, 1.0))
    b = w.b
    for species, first, rec in groups:
        who = slice(first, first + len(rec))
        p = rec["p"].astype(float) / 100
        assert np.allclose(np.stack([p[:, 1], p[:, 2], -p[:, 0]], 1), b.X[who], atol=1e-3)
        x = rec["x"] / 127.0
        assert np.allclose(x, b.state(who)["x"], atol=.01)
        assert len(rec) == w.cast.species[species]["count"] and rec.dtype.itemsize == P.rec_with(2).itemsize


def test_no_reflex_shakes():
    """Over 20 s of the whole cast's life: the share of steps in which a control turns back on itself, and how far a hanging fish's nose shivers (a pixel of the TV is 0.43 mm)."""
    w = world(11)
    log, nose, hangs, step = [], [], [], w.b.step

    def kept(*a, **k):
        step(*a, **k)
        log.append(w.b.controls())
    w.b.step = kept
    for _ in range(20 * 60):
        w.step()
        nose.append(w.b.lines()[:, 0].copy())
        hangs.append(w.life.hang & (np.linalg.norm(w.b.vel, axis=1) < .35 * w.L))
    a, q = FN.chatter(log), np.array(nose)
    even = np.stack([np.apply_along_axis(np.convolve, 0, q[:, :, c], np.ones(7) / 7, "valid") for c in range(3)], 2)
    shiver = 1000 * np.linalg.norm(q[3:-3] - even, axis=2)[np.array(hangs)[3:-3]]
    print(f"\ncontrols that turn back on themselves: middle {np.median(a):.3f} of steps, worst control {a.max():.3f}; a hanging nose shivers by {np.median(shiver):.2f} mm at the middle, {np.percentile(shiver, 95):.2f} at the 95th")
    assert np.median(a, axis=1).max() < .10 and np.median(shiver) < .43


def test_the_body_does_not_shake():
    """The owner's "jittery" (27 Dec): the drawn body's turning, sent 60 times a second, split at 1.5 Hz. v1's ryukins shook 60 to 130 degrees a second about
    the upright (median 78) and 24 about their length; the planted tank's discus, on the same platform, 2.5 and 3.6. v2's single-tailed commons and comets
    (27 Dec): 21 and 10, the yaw at the tail beat's 2-3 Hz, the head's own recoil as a real fish swims. Measured on 30 s after 10 of settling."""
    from scipy.signal import butter, filtfilt
    w = world(4)
    for _ in range(600):
        w.step()
    R = []
    for _ in range(30 * 60):
        w.step()
        R.append(w.b.R.copy())
    R = np.array(R)
    D = np.einsum("fnji,fnjk->fnik", R[:-1], R[1:])
    W = np.stack([D[..., 2, 1] - D[..., 1, 2], D[..., 0, 2] - D[..., 2, 0], D[..., 1, 0] - D[..., 0, 1]], -1) / 2 * 60
    b, a = butter(3, 1.5 / 30)
    shake = np.degrees(np.sqrt(((W - filtfilt(b, a, W, axis=0)) ** 2).mean(0)))          # (n, 3): about right, up, tail
    print(f"\nthe body's shake over 1.5 Hz, degrees a second, median of the fish: pitch {np.median(shake[:, 0]):.1f}, yaw {np.median(shake[:, 1]):.1f}, roll {np.median(shake[:, 2]):.1f}; worst fish's yaw {shake[:, 1].max():.1f}")
    assert np.median(shake[:, 1]) < 30 and np.median(shake[:, 2]) < 15


def test_a_step_fits(scene):
    w, took = scene.first, []
    for _ in range(1200):
        t = time.thread_time()
        w.step()
        took.append((time.thread_time() - t) * 1000)
    quiet = min(np.median(took[k:k + 200]) for k in range(0, 1200, 200))              # its own cost: the stretch in which the other jobs on this machine were in its way least
    print(f"\nA step of {w.cast.n} fish: middle {np.median(took):.2f} ms, 95 in 100 under {np.percentile(took, 95):.2f}, worst {max(took):.2f}; its quietest 200 steps {quiet:.2f} (a shared machine)")
    assert quiet < MS


def test_dusk():
    """In the dark they hang low over the gravel, still."""
    w = world(13)
    w.set_night(1.0)
    for _ in range(90 * 60):
        w.step()
    asleep = np.array([o == "sleep" for o in w.life.on])
    print(f"\nin the dark: {asleep.mean():.0%} at rest, mean speed {np.linalg.norm(w.b.vel, axis=1).mean() * 100:.1f} cm/s")
    assert asleep.mean() > .85


def test_the_file():
    d = base.read(G.VIEW)
    assert (d["eye_back"], d["eye_drop"], d["eye_strength"]) == (1.5, .065, 0.0)
    for s in d["species"]:
        assert s["count"] == sum(s["in_tank"]) == len(s["length"]) == len(s["variant"]), s["name"]
    for t in d["tanks"]:                                                   # the gravel lies against the glass, and nothing that stands on it leaves the tank
        for p in GS.parts(t):
            assert abs(p["at"][0]) < .825 and -t["shell"]["depth"] < p["at"][2] < 0, p["name"]
