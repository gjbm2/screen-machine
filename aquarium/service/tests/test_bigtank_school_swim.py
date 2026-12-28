"""The big tank's trevally on the swimming core (aquarium/tools/bigtank_jack_swim.py; aquarium/service/world/bigtank_school.Bodies): a fish
moves only by what its body does to the water."""
import json
import os
from pathlib import Path

import numpy as np
import pytest
from scipy.spatial import cKDTree

from aquarium.service import protocol as P
from aquarium.service.world import bigtank as B
from aquarium.tools import bigtank_jack as J
from aquarium.tools import bigtank_jack_swim as JS

SCENE = Path(os.environ.get("BIGTANK_SCENE") or B.SCENE)                 # a new scene is tested before it goes live (test_bigtank.py)
SCHOOL_ROW = Path(__file__).with_name("bigtank_school_row.json")


def test_a_trevally_swims_at_its_measured_speed_by_its_tail_alone():
    """Hunter and Zweifel's beat for 0.5 m/s in, the speed out, level and straight. A third faster than their 0.5 m/s: its drag is half the
    measured figure (owner, 27 Dec: 'extremely efficient swimmers ... increase max speed AND reduce average effort')."""
    g = JS.gait(.5, hold=False, seconds=20)
    assert g["speed"] == pytest.approx(.65, rel=.1)
    assert abs(g["pitch"][0]) < 3 and abs(g["rise"]) < .15


def test_a_startled_trevally_beats_faster_and_a_bent_one_turns():
    k = J.KINDS["bigeye"]

    def wants(t, m):
        m.speed[:] = 1.8 * k.speed if 6 <= t < 7.5 else k.speed
        m.turn[:] = 2.0 if 10 <= t < 11 else 0.0
    log, frames, L = JS.script(wants, 12)
    at = lambda t: int(t * 60)                                    # noqa: E731
    assert log[at(6):at(7.5), 7].max() > 1.5 * log[at(5.9), 7]   # the beat's rate
    assert log[at(7.2):at(7.5), 6].mean() > 1.25 * log[at(5):at(6), 6].mean()
    turned = np.degrees(np.unwrap(log[:, 4])[at(11.3)] - np.unwrap(log[:, 4])[at(10)])
    assert turned > 45                                            # asked for 115 degrees in the second
    assert np.abs(log[:, 5]).max() < np.radians(25) and np.isfinite(log).all()


def test_the_school_on_its_own_bodies_holds_together(tmp_path):
    """Two minutes with every trevally moving only by its body: all in the water, all swimming, still a school, and the walls hardly felt."""
    scene = json.loads(SCENE.read_text())
    if not any(s["make"] == "school" for s in scene["species"]):
        scene["species"].append(json.loads(SCHOOL_ROW.read_text()))
    scene["tank"]["propel"] = ""                                 # (the switch is given below, whatever the scene file has on)
    path = tmp_path / "big-tank.json"
    path.write_text(json.dumps(scene))
    w = B.World(None, 5, None, scene=path, propel="school")
    at, sc = w.schools[0]
    assert sc.body is not None
    spread = []
    for n in range(2 * 60 * 60):
        w.step()
        if n % 60 == 0:
            assert np.isfinite(sc.pos).all()
            assert sc.pos[:, 2].max() < 0 and w.tank["floor"] < sc.pos[:, 1].min() and sc.pos[:, 1].max() < w.tank["surface"]
            spread.append(np.linalg.norm(sc.pos - sc.pos.mean(0), axis=1).mean())
    r = sc.report()
    print("\nSCHOOL ON THE CORE", r, "spread median %.2f max %.2f" % (np.median(spread), max(spread)), "speed %.2f..%.2f" % (sc.speed.min(), sc.speed.max()))
    assert max(spread) < 7 and .15 < np.median(sc.speed) < 1.0
    assert all(v < .3 for v in r["stopped per fish-minute"].values())
    assert len(w.message(1, 0.0)) > 0
    assert B.World(None, 5, None, scene=path).schools[0][1].body is None      # without the switch the school moves as before


def _scene(tmp_path, propel="", rows=()):
    """Today's tank with the school's own test row in place of the scene's schools, and any further rows."""
    scene = json.loads(SCENE.read_text())
    scene["species"] = [s for s in scene["species"] if s["make"] != "school"] + (list(rows) or [json.loads(SCHOOL_ROW.read_text())])
    scene["tank"]["propel"] = propel
    path = tmp_path / "big-tank.json"
    path.write_text(json.dumps(scene))
    return path


def _state(s):
    """Everything a step changes in a school."""
    d = {k: getattr(s, k) for k in ("pos", "yaw", "pitch", "roll", "turn", "speed", "phase", "bend", "amp")}
    if s.body is not None:
        b = s.body
        d |= {"att": s.att, "R": b.swim.R, "xi": b.swim.xi, "asked": b.turn, "climb": b.motor.climb, "hz": b.motor.hz, "more": b.motor.more, "aoa": b.motor.aoa,
              "lean": b.spine.lean, "arch": b.spine.arch, "fin": b.spine.fin, "kt": b.p.kt, "pieces": b.p.r}
    return d


@pytest.mark.parametrize("propel", ["school", ""])
def test_the_schools_compiled_loops_are_the_numpy_ones(tmp_path, propel):
    """The school's loops are compiled; school_plain.py is the same arithmetic in numpy. Over 600 steps of the tank, each step is taken by both from
    the same state: on their own bodies ("school") and moved along their paths. (Left to run apart from rounding alone, two schools do part: fish that
    steer by each other are a chaotic system. So every step begins alike.)"""
    import copy

    from aquarium.service.tests import school_plain
    w = B.World(None, 3, None, scene=_scene(tmp_path, propel))
    s = w.schools[0][1]
    assert (s.body is not None) == (propel == "school")
    worst, compiled = {}, s.step

    def both(dt, animals=(), tick=0, skin=None):
        s.skin = None                                                    # (a world's own function: not to be copied)
        twin = school_plain.plain(copy.deepcopy(s, {id(both): both}))
        compiled(dt, animals, tick, skin)
        twin.step(dt, animals, tick, skin)
        x, y = _state(s), _state(twin)
        for k in x:
            worst[k] = max(worst.get(k, 0.0), float(np.abs(x[k] - y[k]).max()))
        ra, rb = np.zeros(s.n, P.REC), np.zeros(s.n, P.REC)
        s.write(ra, np.zeros(s.n, bool))
        twin.write(rb, np.zeros(s.n, bool))
        for f in ("p", "q", "phase", "amp", "bend", "flags"):            # the wire's whole numbers: one apart at most, where a value sits on an edge
            d = np.abs(ra[f].astype(float) - rb[f].astype(float))
            d = np.minimum(d, 65536 - d) if f == "phase" else d
            assert d.max() <= 1.0, (tick, f, d.max())
    s.step = both
    for _ in range(600):
        w.step()
    print("\nSCHOOL, COMPILED BESIDE NUMPY", repr(propel), {k: "%.0e" % v for k, v in worst.items()})
    assert max(worst.values()) < 1e-8, worst


@pytest.mark.parametrize("propel", ["school", ""])
def test_a_wider_drawn_tail_is_used_in_full_by_a_body_and_in_part_by_a_moved_fish(tmp_path, propel):
    """`drawn_swing`: how many times the travel first drawn a row's mesh draws. The tail a TV shows sweeps the same on a path whatever the mesh; on
    its own body the pieces' travel is the mesh's."""
    row = json.loads(SCHOOL_ROW.read_text())
    travel = []
    for drawn in (1.0, JS.DRAWN_SWING):
        w = B.World(None, 3, None, scene=_scene(tmp_path, propel, [{**row, "drawn_swing": drawn}]))
        s = w.schools[0][1]
        w.step()
        rec = np.zeros(s.n, P.REC)
        s.write(rec, np.zeros(s.n, bool))
        if propel:
            assert rec["amp"].max() == 255
            travel.append(s.body.spine.env[2])
        else:
            travel.append(drawn * np.median(rec["amp"]) / 255)
    assert travel[1] / travel[0] == pytest.approx(JS.DRAWN_SWING if propel else 1.0, rel=.01)
    if propel:
        assert travel[1] == pytest.approx(J.AMP[2])


def test_no_fish_slides_sideways(tmp_path):
    """A minute and a half of the tank: a fish moved along its path goes only where its nose points. (That they keep apart all the same:
    test_bigtank.test_school_stays_a_school_and_its_fish_apart.)"""
    w = B.World(None, 5, None, scene=_scene(tmp_path))
    s = w.schools[0][1]
    w.step()                                                     # the first step deals a new place to a fish put too near a big animal, before any frame is sent (School._place)
    slip = 0.0
    for n in range(90 * 60):
        was = s.pos.copy()
        w.step()
        slip = max(slip, float(np.abs(((s.pos - was) * np.stack([np.cos(s.yaw), np.zeros(s.n), np.sin(s.yaw)], 1)).sum(1)).max()) * 60)
    assert slip < 1e-6, f"a fish slid sideways at {slip:.3f} m/s"


def test_two_schools_keep_clear_of_each_other_and_look_on_different_steps(tmp_path):
    """A school of small fish in the same water as the trevally, each row with a berth for the other: no fish goes through another school's."""
    big = json.loads(SCHOOL_ROW.read_text())
    small = {**big, "id": 5, "name": "minnow", "count": 60, "length": [.22, .3], "speed": [.6, .8], "burst": 2.2, "turn": 3.2, "quick": 4.5, "ring": [0.0, -4.2, 3.6, 2.3],
             "level": [.2, 2.2], "berth": {**big["berth"], "touch": .25, "stop": .12, "trevally": 1.0}, "fear": {**big["fear"], "trevally": .3}}
    small.pop("pilot")
    big = {**big, "berth": {**big["berth"], "minnow": .5}, "fear": {**big["fear"], "minnow": 0.0}}
    w = B.World(None, 3, None, scene=_scene(tmp_path, "", [big, small]))
    a, b = (s for _, s in w.schools)
    assert a.look != b.look and len(a.others) == len(b.others) == 1
    least, near = 9.0, []
    for n in range(90 * 60):
        w.step()
        if n > 300 and n % 6 == 0:
            d = cKDTree(a.along(7).reshape(-1, 3)).query(b.along(4).reshape(-1, 3))[0].reshape(b.n, -1).min(1)
            least = min(least, float(d.min()))
            near.append(int((d < .3).sum()))
    print("\nTWO SCHOOLS: nearest %.3f m, within 0.3 m %.2f at a time" % (least, np.mean(near)))
    assert least > .05 and np.mean(near) < 1.0


def _walls_move(path, seed):
    """100 s of the tank: a larger room for 40 s, then the walls of a much smaller one at once. Returns how far the fish are outside the small room at
    each step, the longest step any took, and from then on the nearest two bodies at each look (their lines, snout to tail)."""
    w = B.World(None, seed, None, scene=path)
    s = w.schools[0][1]
    w.step()                                                     # the first step deals a new place to a fish put too near a big animal, before any frame is sent (School._place)
    jump, out, near = 0.0, [], []
    for n in range(100 * 60):
        s.room = (-16.0, 16.0, -19.0) if n < 40 * 60 else (-7.0, 7.0, -9.0)
        was = s.pos.copy()
        w.step()
        jump = max(jump, float(np.linalg.norm(s.pos - was, axis=1).max()))
        out.append(float(np.maximum(np.maximum(np.abs(s.pos[:, 0]) - 7.0, -9.0 - s.pos[:, 2]), 0).max()))
        if n >= 40 * 60 and n % 6 == 0:
            i, j = np.nonzero(np.triu(np.linalg.norm(s.pos[:, None] - s.pos[None], axis=-1) < .8, 1))
            e = s.along(7)
            near.append(float(np.linalg.norm(e[i][:, :, None] - e[j][:, None], axis=-1).min()) if len(i) else 9.0)
    return np.array(out), jump, np.array(near)


@pytest.mark.parametrize("propel", ["", "school"])
def test_a_school_follows_the_room_as_its_walls_move(tmp_path, propel):
    """The tank's size changes while it runs: the school spreads into a larger room, and when the walls come in past some fish those swim back, with no
    jump. This is the worst crowding there is: 48 fish and six big animals in 14 m by 9 m, up to 4 m outside it when it starts.

    Two fish may brush: nothing pushes them apart (owner, 24 Dec: no animal slides sideways), and they keep clear only by where they choose to swim.
    So the test is on how often and how near over three tanks, not on one: a school parts from itself at the smallest change to any big animal, and
    one seed passing or failing says nothing. Measured over seeds 3 to 8 on 24 Dec, two bodies' lines under 3 cm (a fish is 6 cm thick): on their
    paths never but on seed 6, 0.3 % of the looks (nearest 2.6 cm); on their own bodies 0 to 0.8 % (nearest 1.0 cm). Seed 8 is here because two fish
    once froze at the glass on it, outside the room, each finding straight on the safest way past the other."""
    outs, jumps, nears = zip(*(_walls_move(_scene(tmp_path, propel), seed) for seed in (3, 4, 8)))
    near = np.concatenate(nears)
    print("\nTHE ROOM CHANGES", repr(propel), "furthest outside the small room as the walls come in %.1f m, in the last 20 s %.2f m; most in a step %.3f m; nearest bodies %s m, "
          "under 3 cm in %.2f%% of looks" % (max(o[40 * 60] for o in outs), max(o[-20 * 60:].max() for o in outs), max(jumps), [round(float(n.min()), 3) for n in nears], 100 * (near < .03).mean()))
    assert max(o[-20 * 60:].max() for o in outs) == 0 and max(jumps) < .05
    assert (near < .03).mean() < .02 and near.min() > .002


# the rocks of the scene file on 24 Dec: boxes in metres, x0, x1, y0, y1, z0, z1
ROCKS = [[-.75, 1.61, -1.67, -.85, -11.78, -8.7], [-2.15, .44, -1.67, -.83, -12.91, -11.08], [1.18, 1.95, -1.67, -1.21, -9.52, -8.65], [-1.13, -.76, -1.67, -1.44, -9.5, -9.08],
         [.65, .84, -1.67, -1.54, -8.64, -8.37], [-6.83, -4.2, -1.67, -.8, -8.56, -6.65], [-7.52, -6.03, -1.67, -.92, -9.26, -7.93], [-4.66, -4.14, -1.67, -1.39, -6.92, -6.48],
         [-4.04, -3.84, -1.67, -1.55, -7.38, -7.21], [5.53, 7.6, -1.67, -1.02, -9.59, -7.38], [4.75, 5.45, -1.67, -1.32, -7.94, -7.37], [4.47, 4.78, -1.67, -1.51, -8.42, -8.2],
         [-7.51, -4.18, -1.67, -.7, -16.7, -13.79], [-9.97, -7.31, -1.67, -.92, -17.79, -15.95], [-5.0, -2.98, -1.67, -.98, -15.17, -13.72], [4.94, 7.8, -1.67, -.69, -19.04, -15.31],
         [7.72, 9.41, -1.67, -.78, -17.35, -14.31], [4.28, 5.33, -1.67, -1.07, -16.47, -15.2]]


@pytest.mark.parametrize("propel", ["", "school"])
def test_a_school_goes_round_and_over_the_rocks(tmp_path, propel):
    """Three tanks, three minutes each, with the school made to live down among the rocks (in the tank it mostly swims well above them): no fish's
    body in a rock, and nobody hanging by one. Nothing pushes a fish off a rock: it has to see it (bigtank_school._round)."""
    path = _scene(tmp_path, propel)
    scene = json.loads(path.read_text())
    scene["tank"]["rocks"] = ROCKS
    for r in scene["species"]:
        if r["make"] == "school":
            r["level"], r["weights"]["level"] = [-1.15, -.6], 1.5
    path.write_text(json.dumps(scene))
    box = np.array(ROCKS)
    for seed in (1, 2, 3):
        w = B.World(None, seed, None, scene=path)
        s = w.schools[0][1]
        nearest, by, was, held, longest = 9.0, 0, [], np.zeros(s.n), 0.0
        for n in range(3 * 60 * 60):
            w.step()
            if n % 6:
                continue
            e = s.along(9)                                                # places along each body, snout to tail
            gap = np.linalg.norm(np.maximum(np.maximum(box[:, None, None, ::2] - e[None], e[None] - box[:, None, None, 1::2]), 0), axis=-1).min((0, 2)) - .5 * s.wide_m
            nearest, by = min(nearest, float(gap.min())), by + int((gap < 1).sum())
            was.append(s.pos.copy())
            if len(was) > 50:                                             # by a rock, and not half a metre from where it was five seconds ago
                held = (held + .1) * ((gap < .8) & (np.linalg.norm(s.pos - was.pop(0), axis=1) < .5))
                longest = max(longest, float(held.max()))
        print(f"\nROCKS {propel!r} seed {seed}: nearest skin to a rock {nearest:.2f} m; {100 * by / (n // 6 + 1) / s.n:.0f}% of the time within a metre of one; longest by a rock {longest:.1f} s; {s.touched}")
        assert by / (n // 6 + 1) / s.n > .05 and nearest > 0 and s.touched["rock"] == 0
        assert longest < 5
