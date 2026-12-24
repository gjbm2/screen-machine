"""The big tank's giant grouper (aquarium/tools/bigtank_grouper_swim.py): it moves only by its own body. Its tail drives it at the book's speed;
its side fins hold it at a hover, turn it and lift it; a world with its row runs inside the tank. The row is the one waiting in
aquarium/handover/wip/grouper/row.json, put into a scratch copy of the scene: the live scene file is not touched, and nothing here reaches the house."""
import json
from pathlib import Path

import numpy as np
import pytest

from aquarium.service.world import bigtank as B
from aquarium.tools import bigtank_grouper as G
from aquarium.tools import bigtank_grouper_swim as GS

DT = 1 / 60
WHO = np.array([0])
ROW = Path(__file__).resolve().parents[2] / "handover" / "wip" / "grouper" / "row.json"
VIEWS = [{"eye": [x - .9, -.07, 2.5], "ll": [x - .825, -.464, 0], "lr": [x + .825, -.464, 0], "ul": [x - .825, .464, 0]} for x in (-1.99, 1.99)]


def alone(seconds, cmd, start=0.0):
    """One grouper in open water. cmd(t) -> (turn, speed, climb, (left row, right row), flap). Returns rows of (t, x, y, z, forward speed, yaw)
    and the share of steps on which its roll rate's change reversed."""
    p, b, w = GS.alone()
    m = b.motor
    if start:
        w.start(np.array([[0, 0, -start]]))
    pect, out, rates = 0.0, [], []
    for i in range(int(seconds / DT)):
        turn, speed, climb, rows, flap = cmd(i * DT)
        m.turn[0], m.speed[0], m.climb[0] = turn, speed, climb
        m.sense(w, WHO, DT), m.act(DT)
        pect = (pect + (GS.SCULL_HZ[0] + GS.SCULL_HZ[1] * max(abs(rows[0]), abs(rows[1]), abs(flap))) * DT) % 1
        b.scull(pect, rows, flap)
        w.step(DT)
        R, xi = w.R[0], w.xi[0]
        rates.append((R[:, 2] @ xi[3:], xi[4]))
        out.append((i * DT, *w.X[0], float(-xi[:3] @ R[:, 2]), float(np.arctan2(-R[0, 2], R[2, 2])), float(b.spine.amp[0])))
    d = np.diff(np.array(rates)[120:], axis=0)
    return np.array(out), float((np.sign(d[1:]) != np.sign(d[:-1])).mean(0).max())


def test_it_weighs_what_a_grouper_of_its_length_does():
    assert 55 < G.mass() < 100                     # FishBase's length-weight for the species gives 59-71 kg at 1.6 m; big ones run heavier


def test_its_tail_drives_it_at_the_books_speed():
    o, chatter = alone(45, lambda t: (0.0, G.SPEED, 0.0, (0, 0), 0.0))
    u = o[-600:, 4].mean()
    assert abs(u - G.SPEED) < .15 * G.SPEED, u
    assert .2 < u < .4 and chatter < .3, (u, chatter)
    assert abs(o[-1, 2] - o[-600, 2]) < .5         # and it holds its level, near enough


def test_the_tail_lies_still_at_a_hover():
    o, _ = alone(15, lambda t: (0.0, -1.0, 0.0, (0, 0), 0.0))
    assert o[300:, 6].max() < 1e-6 and abs(o[-1, 4]) < .03, (o[300:, 6].max(), o[-1, 4])


@pytest.mark.parametrize("rows, flap, what", [((1, 1), 0, "forward"), ((-1, -1), 0, "back"), ((1, -1), 0, "right"), ((-1, 1), 0, "left"), ((0, 0), 1, "up"), ((0, 0), -1, "down")])
def test_its_fins_alone_move_it(rows, flap, what):
    """From rest, the tail still: rowing both fins moves it along its length, rowing them against each other turns it where it is, flapping
    lifts or sinks it. Nothing else pushes it."""
    o, chatter = alone(12, lambda t: (0.0, -1.0, 0.0, rows, flap))
    fwd, rise, yaw = o[-1, 4], o[-1, 2] - o[0, 2], np.unwrap(o[:, 5])[-1] - o[0, 5]
    got = {"forward": fwd, "back": -fwd, "right": yaw, "left": -yaw, "up": rise, "down": -rise}[what]
    least = {"forward": .08, "back": .08, "right": .15, "left": .15, "up": .3, "down": .3}[what]
    assert got > least and chatter < .3, (what, got, chatter)
    if what in ("right", "left"):
        assert np.hypot(o[-1, 1], o[-1, 3]) < .7   # a turn nearly on the spot (rowing flat out for 12 s it slides half a metre to the side)


def test_the_compiled_fin_strips_are_the_fins_of_the_mesh():
    """The pieces the water pushes on are cut from the same fin the picture shows (bigtank_grouper.fin_frame), whatever the fins are doing."""
    p, b, w = GS.alone()
    for pect, rows, flap, fold in ((.13, (.7, -.4), 0.0, 0.0), (.61, (0.0, 0.0), -.8, 0.0), (.4, (.2, .9), 0.0, .5), (.9, (0.0, 0.0), .6, 1.0)):
        b.spine.amp[0] = fold
        b.scull(pect, rows, flap)
        k = 0
        for side, row in ((1, rows[1]), (-1, rows[0])):
            for u in GS.FIN_U:
                e, c, n = G.fin_frame(side, u, pect, row, flap, fold)
                i = int(b.fin[0]) + k
                want = (G.fin_base(side) + e * u * GS.FIN_LONG) * b.L
                assert np.abs(p.r[i] - want).max() < 1e-9 and abs(abs(p.n[i] @ n) - 1) < 1e-9, (side, u)
                k += 1


def scratch(tmp_path, only_the_grouper):
    scene = json.loads(B.SCENE.read_text())
    row = json.loads(ROW.read_text())
    rest = [] if only_the_grouper else [s for s in scene["species"] if s["make"] != "school" and s["name"] != "grouper"]
    scene["species"] = rest + [dict(row, id=len(rest))]
    f = tmp_path / "scene.json"
    f.write_text(json.dumps(scene))
    return f


def test_it_holds_its_place_on_its_fins_and_comes_back_after_a_shove(tmp_path):
    w = B.World(None, 2, VIEWS, scene=scratch(tmp_path, True))
    w.next = {k: 1e9 for k in w.next}              # nothing is asked of it: it hovers
    g = w.animals[0]
    water = next(x for x in w.waters if isinstance(x, GS.Water))
    off, amps = [], []
    for n in range(60 * 60):
        w.step()
        if n > 20 * 60:
            off.append(np.linalg.norm(g.pos - g.at))
            amps.append(g.amp)
    assert max(off) < .3 and max(amps) < .05 and not g.travel, (max(off), max(amps))
    water.swim.xi[0, :3] += g.A[:, 0] * .25        # a shove, sideways: a current's push
    far, back = 0.0, None
    for n in range(90 * 60):
        w.step()
        d = float(np.linalg.norm(g.pos - g.at))
        far = max(far, d)
        if back is None and n > 5 * 60 and d < .3:
            back = n / 60
    assert far < 2.0 and back is not None and d < .3, (far, back, d)


def test_a_world_with_its_row_runs_a_minute_inside_the_tank(tmp_path):
    w = B.World(None, 4, VIEWS, scene=scratch(tmp_path, False))
    g = next(a for a in w.animals if getattr(a, "kind", "") == "grouper")
    assert {"grouper_cruise", "grouper_glass", "grouper_rise", "grouper_yawn"} <= set(w.events)      # its events exist where its row does
    floor, surface = w.tank["floor"], w.tank["surface"]
    for n in range(60 * 60):
        w.step()
        if n % 15 == 0:
            P = g.hull()[:, :3]
            assert P[:, 2].max() < 0 and P[:, 1].min() > floor - .02 and P[:, 1].max() < surface + .02 and abs(P[:, 0]).max() < 9.7 and P[:, 2].min() > -12.7, (n, g.pos)
    rec = g.record()
    assert set(rec) >= {"phase", "amp", "bend", "pect", "pamp", "k"} and len(rec["k"]) == 3 and all(abs(v) <= 1 for v in rec["k"])
