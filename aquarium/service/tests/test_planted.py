"""The planted tanks' world (aquarium/service/world/planted.py): the checks every scene must pass, taken from test_scenes.py, and what is this scene's own.

    aquarium/tools/builder_cpu.sh python -m pytest -q -s -p no:cacheprovider aquarium/service/tests/test_planted.py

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
from aquarium.service.world import planted as W
from aquarium.service.world import solids as SO

MINUTES = float(os.environ.get("AQ_MINUTES", 10))
MS = 4.0                                        # the brief's: a step of the whole cast, on one busy core


@pytest.fixture(scope="module")
def scene():
    s = T.Scene("aquarium.service.world.planted", ms=T.STEP_MS)
    s.name = "planted"
    s.first = s.make()
    return s


def world(seed=5, **kw):
    return W.World(None, seed, T.VIEWS, **kw)


def inside(P, S):
    """How far points are inside each of these ellipsoids, 1 at its skin: (points, ellipsoids)."""
    d = np.einsum("mji,pmj->pmi", S.q, P[:, None] - S.c[None])
    return np.sqrt(((d / S.r[None]) ** 2).sum(2))


@pytest.fixture(scope="module")
def lived():
    """Ten minutes of both tanks, looked at ten times a second."""
    w = world(3)
    b, tt, S = w.b, w.tetras, w.S
    own, mid = b.p.owner, b.first_piece + 3                                 # a station a third along: the thick of the body
    body = np.flatnonzero(b.half > 0)
    room = w.tank
    box = np.array([t.box for t in w.tanks])
    out = {"w": w, "discus in the set": 0.0, "discus over a wall": 0.0, "discus middles, lengths": 9.0, "discus lean": 0.0, "tetra in the set": 0.0, "tetra snout or tail in the set": 0.0, "tetra over a wall": 0.0,
           "tetra in a discus": 9.0, "tetra through tetra": 9.0, "discus lengths a second": 0.0, "tetra m/s": 0.0}
    for k in range(int(MINUTES * 3600)):
        w.step()
        if k % 6:
            continue
        at = b.X[own] + np.einsum("eij,ej->ei", b.R[own], b.p.r)
        for name, X, r in (("discus", at[mid], room[w.d]), ("tetra", tt.X, tt.room)):
            gap = SO.nearest_many(np.ascontiguousarray(X), r, S)[0]
            out[name + " in the set"] = max(out[name + " in the set"], float(-gap.min()))
        ends = tt.lines()[:, [0, -1]].reshape(-1, 3)                       # the snout and the tail's tip: the middle alone let a tail lie 18 mm in a root's crook (run 4)
        gap = SO.nearest_many(np.ascontiguousarray(ends), np.repeat(tt.room, 2), S, True)[0]
        out["tetra snout or tail in the set"] = max(out["tetra snout or tail in the set"], float(-gap.min()))
        for name, X, r in (("discus", at[body], room[w.d][own[body]]), ("tetra", tt.lines()[:, ::4].reshape(-1, 3), np.repeat(tt.room, 5))):
            out[name + " over a wall"] = max(out[name + " over a wall"], float(np.maximum(box[r][:, ::2] - X, X - box[r][:, 1::2]).max()))
        d = np.linalg.norm(at[mid][:, None] - at[mid][None], axis=2) + 9 * np.eye(b.n)
        out["discus middles, lengths"] = min(out["discus middles, lengths"], float((d / b.L[:, None]).min()))
        out["discus lean"] = max(out["discus lean"], float(np.abs(b.R[:, 1, 0]).max()))
        near = np.flatnonzero(tt.room == 0)
        out["tetra in a discus"] = min(out["tetra in a discus"], float(inside(tt.X[near], w.big).min()))
        d = np.linalg.norm(tt.X[:, None] - tt.X[None], axis=2) + 9 * (np.eye(tt.n) + (tt.room[:, None] != tt.room))
        out["tetra through tetra"] = min(out["tetra through tetra"], float(d.min() / tt.L.mean()))
        out["discus lengths a second"] = max(out["discus lengths a second"], float((np.linalg.norm(b.xi[:, :3], axis=1) / b.L).max()))
        out["tetra m/s"] = max(out["tetra m/s"], float(np.linalg.norm(tt.xi[:, :3], axis=1).max()))
    print(f"\n{MINUTES:g} minutes, the worst of each:", {k: round(v, 4) for k, v in out.items() if k != "w"},
          f"\ndeepest touch, mm: a discus {1000 * w.felt.deepest.max():.1f}; a tetra on the set, a discus, another {(1000 * tt.deepest).round(1).tolist()}; touches an animal a minute {w.touched()}\n{dict(w.counts)}")
    return out


def test_nothing_goes_through_anything(lived):
    w = lived["w"]
    assert lived["discus in the set"] < .002 and lived["tetra in the set"] < .002, "the middle of a body is never inside wood, stone, a plant, the bed or the glass"
    assert lived["tetra snout or tail in the set"] < .006, "nor a tetra's snout or tail more than a few millimetres in wood, stone or a plant"
    assert w.felt.deepest.max() < .012, "a discus's touch gives by millimetres"
    assert lived["discus over a wall"] < .008 and lived["tetra over a wall"] < .008, "nobody's nose or tail is out of the tank"
    assert lived["discus middles, lengths"] > .08, "two discus are never in one place"
    assert lived["tetra in a discus"] > .8, "a tetra's middle never goes through a discus"
    assert lived["tetra through tetra"] > .05
    assert lived["discus lean"] < .5, "no discus lies over on its side by more than thirty degrees (its nose it tips as it likes)"
    assert np.isfinite(w.b.X).all() and np.isfinite(w.tetras.X).all()


def test_they_live(lived):
    """They look round, change place, cross and are followed, pick at things; the tetras go on hopping."""
    w = lived["w"]
    if MINUTES >= 5:
        assert w.life.counts[("discus", "look")] / w.b.n / MINUTES > 1
        assert w.counts["crosses"] >= 1 and w.counts["peck"] / MINUTES > .5
    assert 6 < w.stats()["kicks a tetra a minute"] < 60


def test_every_event_is_taken_up(scene):
    """Asked once, each is felt by somebody who then does it (a show: as soon as a junior is near)."""
    w = world(7)
    for name in W.EVENTS:
        assert w.event(name), name
        want = name.split("_", 1)[1]
        for n in range(120 * 60):
            w.step()
            if want == "shadow" and "flee" in w.life.on and w.tetras.M.alarm.max() > .5 or want != "shadow" and w.life.asked.count(want) == 0:
                print(f"\n{name}: taken up after {n / 60:.1f} s", end="")
                break
        else:
            pytest.fail(f"{name}: nobody took it up in two minutes")


def test_the_record_says_what_they_do():
    """There and back: places to a millimetre, the tail's beat, the fins, the bars, the raised fins, the soft fins."""
    w = world(9)
    for _ in range(60):
        w.step()
    _, _, groups, _ = T.parts(w.message(1, 1.0))
    b, tt = w.b, w.tetras
    for species, first, rec in groups:
        p = rec["p"].astype(float) / 100
        if w.cast.species[species]["name"] == "leaf":                  # a falling leaf: its place only
            assert np.allclose(np.stack([p[:, 1], p[:, 2], -p[:, 0]], 1), w.leaves.X, atol=1e-3)
            continue
        X, st = (b.X, b.state()) if species == 0 else (tt.X[first - w.t_.start:][:len(rec)], tt.state(slice(first - w.t_.start, first - w.t_.start + len(rec))))
        assert np.allclose(np.stack([p[:, 1], p[:, 2], -p[:, 0]], 1), X, atol=1e-3)
        assert np.allclose(rec["amp"] / 255, np.clip(st["amp"], 0, 1), atol=.01) and np.allclose(rec["bend"] / 127, np.clip(st["bend"], -1, 1), atol=.01)
        turn = np.abs(rec["phase"] / 65536 - np.asarray(st["phase"]) % 1)
        assert np.minimum(turn, 1 - turn).max() < 1e-3
        assert len(rec) == w.cast.species[species]["count"] and rec.dtype.itemsize == P.REC.itemsize + (5 if species == 0 else 0)
        if species == 0:
            x = rec["x"] / 127.0
            assert np.allclose(rec["k"] / 127, np.clip(st["k"], -1, 1), atol=.01) and np.allclose(x[:, :2], np.clip(st["x"], -1, 1), atol=.01)
            assert np.allclose(x[:, 2], w.bars, atol=.01) and np.allclose(x[:, 3], w.fins_up, atol=.01) and np.allclose(x[:, 4], b.now.couple, atol=.01)


def test_no_reflex_shakes():
    """The plan's measure, over 20 s of the whole cast's life: the share of steps in which a control, or the body's turning, turns back on itself."""
    w = world(11)
    logs = {"a discus's fins": [], "its turning": [], "a tetra's kick": [], "its turning ": []}
    for who, a, c in ((w.b, "a discus's fins", "its turning"), (w.tetras.swim, "a tetra's kick", "its turning ")):
        def kept(*args, step=who.step, who=who, a=a, c=c, **k):
            step(*args, **k)
            logs[a].append((w.b if who is w.b else w.tetras).controls().copy())
            logs[c].append(who.xi[:, 3:6].copy())
        who.step = kept
    for _ in range(20 * 60):
        w.step()
    print()
    for name, log in logs.items():
        c = FN.chatter(log)
        print(f"{name.strip()} turns back on itself in this share of steps: {np.median(c):.3f}, the worst animal's middle one {np.median(c, axis=1).max():.3f}")
        assert np.median(c, axis=1).max() < (.10 if "fins" in name or "kick" in name else .20), name


def test_a_step_fits(scene):
    w, took = scene.first, []
    for _ in range(1200):
        t = time.thread_time()
        w.step()
        took.append((time.thread_time() - t) * 1000)
    print(f"\nA step of {w.cast.n} fish: middle {np.median(took):.2f} ms, 95 in 100 under {np.percentile(took, 95):.2f}, worst {max(took):.2f} (a shared machine)")
    assert np.median(took) < MS


def test_dusk():
    """In the dark the discus rest low by the wood and the tetras sit lower and kick seldom."""
    w = world(13)
    day = w.tetras.X[:, 1].mean()
    w.set_night(1.0)
    for _ in range(240 * 60):
        w.step()
    asleep, gap = np.array([o == "sleep" for o in w.life.on]), SO.nearest_many(np.ascontiguousarray(w.b.X), w.tank[w.d], w.S)[0]
    print(f"\nin the dark: {asleep.mean():.0%} of the discus at rest, {(gap < .16).mean():.0%} within 16 cm of something; the tetras {100 * (day - w.tetras.X[:, 1].mean()):.0f} cm lower")
    assert asleep.mean() > .7 and w.tetras.X[:, 1].mean() < day - .03


def test_the_file():
    d = base.read(W.VIEW)
    assert (d["eye_back"], d["eye_drop"], d["eye_strength"]) == (1.5, .065, 0.0)
    for s in d["species"]:
        assert s["count"] == sum(s["in_tank"]) and ("length" not in s or s["count"] == len(s["length"])), s["name"]
