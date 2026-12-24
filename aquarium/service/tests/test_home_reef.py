"""The home reef's world: nothing goes through glass, sand, set or another animal over ten simulated minutes; every event can be asked;
a step fits its budget; the records come back off the wire as they went on; the reflexes do not chatter.

    aquarium/tools/builder_cpu.sh python -m pytest -q -p no:cacheprovider aquarium/service/tests/test_home_reef.py

It is about four minutes of one busy core. The numbers it found are printed with `-s` and stand in aquarium/handover/wip/home-reef/world.md.
"""
from __future__ import annotations

import json
import time

import numpy as np
import pytest

from aquarium.service import protocol as P
from aquarium.service.world import home_reef as H

MINUTES = 10.0
# How deep a body's outline (its balls, already 3.5 mm inside its drawn skin) may be found inside a thing, in metres. A touch slows
# the body, not the shape it makes: a beating tail can still go a few millimetres in before the body has eased away.
DEEP_GLASS = .006
DEEP_SAND = .008
DEEP_SET = .010
DEEP_ANIMAL = .010
STEP_MS = 4.0
JOLT, SNAPS = 25.0, .001                       # metres a second squared from one step to the next; and the share of steps that may go over it
CHATTER = .20                                 # docs/AQUARIUM_DAY.md: over 10-20 % of steps reversing is chatter


def depths(w):
    """How far each animal is inside the glass, the sand, the set and each other, now: four numbers (metres; 0 or less is clear) and who."""
    A = w.animals()
    glass = sand = sets = other = -1.0
    who = ["", "", "", ""]
    hard = np.arange(w.sh_solid if w.n_shrimp else len(w.sol_c))          # the set and the anemones' columns; the shrimps are animals
    for a in A:
        k, c, r = a["tank"], a["balls"], a["radii"]
        lo, hi = w.box_lo[k], w.box_hi[k]
        g = max(float((lo[0] - (c[:, 0] - r)).max()), float(((c[:, 0] + r) - hi[0]).max()), float((lo[2] - (c[:, 2] - r)).max()),
                float(((c[:, 2] + r) - hi[2]).max()), float(((c[:, 1] + r) - (hi[1] + .008)).max()))
        if g > glass:
            glass, who[0] = g, f"{a['kind']}{a['slot']}"
        bed = w.origin[k, 1] + w.bed[k, 0] + w.bed[k, 1] * np.clip(-(c[:, 2] - w.origin[k, 2]) / w.bed[k, 2], 0, 1)
        s = float((bed - (c[:, 1] - r)).max())
        if a["kind"] != "shrimp" and s > sand:
            sand, who[1] = s, f"{a['kind']}{a['slot']}"
        if a["kind"] != "shrimp":                                         # a shrimp stands on the rock: its feet are in contact by design
            ix = hard[w.sol_tank[hard] == k]
            d = c[:, None, :] - w.sol_c[ix][None]
            q = np.linalg.norm(d / (w.sol_r[ix][None] + r[:, None, None]), axis=2)
            far = np.linalg.norm(d, axis=2)
            deep = np.where(q < 1, far * (1 / np.maximum(q, 1e-6) - 1), -1.0)   # along the line from the solid's middle
            m = np.unravel_index(int(np.argmax(deep)), deep.shape)
            if deep[m] > sets:
                sets, who[2] = float(deep[m]), f"{a['kind']}{a['slot']} in solid {int(ix[m[1]])} (kind {int(w.sol_kind[ix[m[1]]])})"
    for n, a in enumerate(A):
        for b in A[n + 1:]:
            if a["tank"] != b["tank"]:
                continue
            d = np.linalg.norm(a["balls"][:, None] - b["balls"][None], axis=2) - a["radii"][:, None] - b["radii"][None]
            if -float(d.min()) > other:
                other, who[3] = -float(d.min()), f"{a['kind']}{a['slot']} and {b['kind']}{b['slot']}"
    return np.array([glass, sand, sets, other]), who


@pytest.fixture(scope="module")
def run():
    """Ten minutes of the world, looked at six times a second; its step times; its controls over twenty steady seconds."""
    w = H.World(None, 1)
    worst, who, when = np.full(4, -1.0), [""] * 4, [0.0] * 4
    over = np.zeros(4)
    cost, wall, looks = [], [], 0
    names = ("hz", "amp", "bend", "lean", "flare", "row", "tilt")
    keep = {n: [] for n in names}
    keep["turn"] = []
    last, going, jolt, spin, worst_jolt = w.X.copy(), np.zeros_like(w.X), [], [], (0.0, "")
    finite = True
    for n in range(int(MINUTES * 3600)):
        t0, c0 = time.perf_counter(), time.thread_time()
        w.step()
        cost.append(time.thread_time() - c0), wall.append(time.perf_counter() - t0)      # the step's own processor time: these cores are shared
        v = (w.X - last) * 60
        a, last, going = np.linalg.norm(v - going, axis=1) * 60, w.X.copy(), v
        if n > 60:
            b = int(np.argmax(a))
            jolt.append(a), spin.append(np.degrees(np.einsum("bij,bi->bj", w.R, w.xi[:, 3:6])))
            if a[b] > worst_jolt[0]:                                      # who, what it was doing, its speed ahead, across and up, its turning
                worst_jolt = (float(a[b]), f"{w.kind_of[b]}{b} {w.minds[b].do} at {w.t:.2f} s, v {np.round(v[b] @ w.R[b], 2)}, turning {np.round(spin[-1][b])}")
        if 1200 <= n < 2400:
            for name in names:
                keep[name].append(np.array(getattr(w, name), float).reshape(w.F, -1).copy())
            keep["turn"].append(w.xi[:w.F, 3:6].copy())
        if n % 10 == 0:
            d, by = depths(w)
            looks += 1
            over += d > np.array([DEEP_GLASS, DEEP_SAND, DEEP_SET, DEEP_ANIMAL])
            for j in range(4):
                if d[j] > worst[j]:
                    worst[j], who[j], when[j] = d[j], by[j], w.t
            finite = finite and bool(np.isfinite(w.X).all() and np.isfinite(w.xi).all() and np.isfinite(w.nx).all() and np.isfinite(w.sh_pos).all())
    chatter = {}
    for name, v in keep.items():
        v = np.array(v)
        d = np.diff(v, axis=0)
        moving = (np.abs(d[1:]) > 1e-9) & (np.abs(d[:-1]) > 1e-9)
        back = (d[1:] * d[:-1] < 0) & moving
        chatter[name] = float(back.sum() / max(moving.sum(), 1))
    jolt, spin = np.array(jolt), np.abs(np.array(spin))
    of = {k: [b for b in range(len(w.X)) if w.kind_of[b] == k] for k in dict.fromkeys(w.kind_of)}
    snap = {k: float((jolt[:, ix] > JOLT).mean()) for k, ix in of.items()}
    print("\njolts, m/s2: median, 99 %, 99.9 %, worst; turning about its own right / up / tail axis, degrees a second, 99.9 %")
    for k, ix in of.items():
        print(" ", k, np.round(np.percentile(jolt[:, ix], [50, 99, 99.9, 100]), 1), np.round(np.percentile(spin[:, ix], 99.9, axis=(0, 1))))
    print("  the worst:", worst_jolt)
    cost, wall = np.array(cost[600:]) * 1000, np.array(wall[600:]) * 1000
    out = {"w": w, "worst": worst, "who": who, "when": when, "share_over": over / looks, "cost": cost, "chatter": chatter, "finite": finite, "snap": snap}
    print("\nhome reef, ten minutes:", json.dumps({
        "deepest in glass / sand / set / another animal, mm": [round(float(x) * 1000, 1) for x in worst], "who": who, "when s": [round(x, 1) for x in when],
        "share of looks over the bound": [round(float(x), 4) for x in over / looks],
        "step ms mean / median / p99 / worst": [round(float(x), 2) for x in (cost.mean(), np.median(cost), np.percentile(cost, 99), cost.max())],
        "of the clock, on a shared core: mean / median": [round(float(x), 2) for x in (wall.mean(), np.median(wall))],
        "reversing share of steps": {k: round(v, 3) for k, v in chatter.items()}, "counts": w.counts}, indent=1))
    return out


def test_cast_and_roster():
    cast = H.Cast(1)
    rows = cast.roster()
    assert len(rows) == cast.n and list(rows["slot"]) == list(range(cast.n))
    listed = cast.control_list()
    assert [s["id"] for s in listed] == sorted(s["id"] for s in listed)
    for s in listed:
        assert s["mesh"] and s["capacity"] >= cast.by_name[s["name"]]["count"] and 0 <= s["extra"] <= P.MAX_EXTRA
    assert {n for key in H.RECORDS for n in key.split(", ")} == {s["name"] for s in cast.species}            # what every field of every kind's record means is written down


def test_stays_whole(run):
    assert run["finite"]


def test_nothing_through_the_glass(run):
    assert run["worst"][0] < DEEP_GLASS, (run["worst"][0], run["who"][0], run["when"][0])


def test_nothing_through_the_sand(run):
    assert run["worst"][1] < DEEP_SAND, (run["worst"][1], run["who"][1], run["when"][1])


def test_nothing_through_the_set(run):
    assert run["worst"][2] < DEEP_SET, (run["worst"][2], run["who"][2], run["when"][2])


def test_nothing_through_another_animal(run):
    assert run["worst"][3] < DEEP_ANIMAL, (run["worst"][3], run["who"][3], run["when"][3])


def test_a_step_fits(run):
    assert run["cost"].mean() < STEP_MS, run["cost"].mean()


def test_reflexes_do_not_chatter(run):
    for name, share in run["chatter"].items():
        if name != "turn":                                                # the body's own turning rates carry the waddle's harmonics: reported, not bound
            assert share < CHATTER, (name, share)


def test_they_live(run):
    """Each kind did its everyday things in ten minutes, and the clownfish kept to their anemone."""
    c = run["w"].counts
    for what in ("pump_gust", "clown_out", "tang_peck", "shrimp_walk", "seahorse_move", "mandarin_hop"):
        assert c.get(what, 0) > 0, (what, c)
    w = run["w"]
    for a in w.animals():
        if a["kind"] == "clown":
            assert np.linalg.norm(a["pos"] - w.nem_c[int(np.argmax(w.nem_size))]) < .45


def test_every_event_can_be_asked():
    w = H.World(None, 2)
    for _ in range(300):
        w.step()
    for name in H.EVENTS:
        for n in range(60 * 90):                                          # an animal busy with something else is asked again, for a minute and a half
            if w.event(name):
                break
            w.step()
        else:
            raise AssertionError(f"{name} was never taken")
        assert w.counts.get("asked_" + name) == 1
        for _ in range(120):
            w.step()
    with pytest.raises(ValueError):
        w.event("no_such_thing")
    assert np.isfinite(w.X).all()


def test_the_record_round_trip():
    w = H.World(None, 3)
    for _ in range(90):
        w.step()
    rec = w.records()
    m = w.message(7, 1.5, epoch=4)
    h = P.unpack_header(m[:P.HEADER_BYTES])
    assert (h.seq, h.time, h.epoch) == (7, 1.5, 4)
    _, groups = P.unpack_state(h, m[P.HEADER_BYTES:])
    cast = w.cast
    assert [g[0] for g in groups] == [s["id"] for s in cast.species]
    at = {a["slot"]: a for a in w.animals()}
    for (sid, first, got), s in zip(groups, cast.species):
        assert first == cast.first[sid] and len(got) == s["count"] and got.dtype == P.rec_with(s["extra"])
        assert got.tobytes() == rec[sid].tobytes()
        assert np.allclose(np.linalg.norm(got["q"] / 32767.0, axis=1), 1, atol=2e-3)
        for j in range(len(got)):
            a = at.get(first + j)
            if a is not None:                                             # an animal: its record is where the animal is
                assert np.allclose(got["p"][j], P.unreal_pos(a["pos"]), atol=.2)
    assert all(g[2]["flags"][0] & P.TELEPORT for g in groups)             # the first message of a world places everything
    m2 = w.message(8, 1.6, epoch=4)
    _, again = P.unpack_state(P.unpack_header(m2[:P.HEADER_BYTES]), m2[P.HEADER_BYTES:])
    assert not any((g[2]["flags"] & P.TELEPORT).any() for g in again)


def test_night_and_report():
    w = H.World(None, 4, night=1.0)
    for _ in range(600):
        w.step()
    r = w.report()
    assert r["night"] == 1.0 and r["active"] == w.cast.n and "mpc" in r and w.status() == r
    assert float(w.nem_open.max()) < .9                                   # the anemones draw in at night
    w.set_night(0.0)
    assert w.night == 0.0


def test_nothing_snaps(run):
    assert max(run["snap"].values()) < SNAPS, run["snap"]
