"""The big tank's giant grouper (aquarium/tools/bigtank_grouper_swim.py): it moves only by its own body. Its tail drives it at the book's speed;
its side fins hold it where it hangs, turn it on the spot and lift it; it hangs most of its life; nobody shoves it, and the others see it. The row is the one waiting in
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
    least = {"forward": .08, "back": .08, "right": .5, "left": .5, "up": .3, "down": .3}[what]
    assert got > least and chatter < .3, (what, got, chatter)
    if what in ("right", "left"):
        assert np.hypot(o[-1, 1], o[-1, 3]) < 1.0  # a turn nearly on the spot (rowing flat out for 12 s, with no eye to where it is)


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


def test_at_rest_its_side_fins_are_open_fans_laid_back():
    """Beside film: carried back along the flank, a little below level, the open face to the side; never hanging. The two mirror each other, whatever they do."""
    e, _, n = G.fin_frame(1, .5, .2, 0.0, 0.0, 0.0)
    assert 8 < -np.degrees(np.arctan2(e[1], e[2])) < 22 and n[0] > .7, (e, n)
    for pect, row, flap, fold in ((.2, 0, 0, 0), (.3, .6, 0, 0), (.7, -1, 0, 0), (.1, 0, .8, 0), (.4, 0, -.7, 1), (.9, .3, 0, .5)):
        right, left = G.fin_frame(1, .7, pect, row, flap, fold), G.fin_frame(-1, .7, pect, row, flap, fold)
        for a, b in zip(right, left):
            assert np.allclose(a * [-1, 1, 1], b), (pect, row, flap, fold)


@pytest.mark.parametrize("up", [1, -1])
def test_travelling_its_tilted_fins_lift_it_and_sink_it(up):
    o, _ = alone(20, lambda t: (0.0, G.SPEED, 0.0, (0, 0), float(up)))
    assert up * (o[-1, 2] - o[0, 2]) > .5, o[-1, 2]


def scratch(tmp_path, only_the_grouper, room=None, **act):
    scene = json.loads(B.SCENE.read_text())
    row = json.loads(ROW.read_text())
    row["act"].update(act)
    rest = [] if only_the_grouper else [s for s in scene["species"] if s["make"] != "school" and s["name"] != "grouper"]
    scene["species"] = rest + [dict(row, id=len(rest))]
    if room:
        scene["tank"]["room"] = room
    f = tmp_path / "scene.json"
    f.write_text(json.dumps(scene))
    return f


def watched(w, g, seconds, every=None):
    """Runs a world and says of its grouper: the shares of time it hangs, turns and goes; its fastest sideways; its turning (deg/s over a second)
    while it turns on the spot; whether its skin ever left the water."""
    water = next(x for x in w.waters if any(a is g for a in getattr(x, "animals", ())))
    mine = next(i for i, a in enumerate(water.animals) if a is g)
    stage, side, yaw, out = [], [], [], 0
    for n in range(int(seconds * 60)):
        w.step()
        stage.append(g.stage), side.append(abs(water.swim.xi[mine, :3] @ g.A[:, 0])), yaw.append(g.yaw)
        if n % 15 == 0:
            P, (x0, x1, back) = g.hull()[:, :3], g.room
            out += bool(P[:, 2].max() > 0 or P[:, 1].min() < w.tank["floor"] - .02 or P[:, 1].max() > w.tank["surface"] + .02
                        or P[:, 0].min() < x0 or P[:, 0].max() > x1 or P[:, 2].min() < back)
        if every:
            every(n)
    stage, yaw = np.array(stage), np.degrees(np.unwrap(yaw))
    rate = np.abs(yaw[60:] - yaw[:-60])[stage[60:] == "turn"]
    return {k: float((stage == k).mean()) for k in ("hang", "turn", "go")}, max(side), rate, out


def test_it_hangs_turns_on_the_spot_and_stays_in_the_tank(tmp_path):
    """Four minutes alone: at rest most of the time, turning where it is with its fins, never slid sideways, never out of the water."""
    w = B.World(None, 1, VIEWS, scene=scratch(tmp_path, True))
    share, side, rate, out = watched(w, w.animals[0], 240)
    assert share["hang"] > .75 and .01 < share["go"] < .2, share
    assert side < .2 and out == 0, (side, out)
    assert np.median(rate) > 2.5 and 5 < np.percentile(rate, 90) < 15, np.percentile(rate, [50, 90])      # a slow heavy fish: it begins and ends gently (owner, 24 Dec)


def test_it_keeps_its_place_where_it_hangs(tmp_path):
    w = B.World(None, 2, VIEWS, scene=scratch(tmp_path, True, hang_s=[900, 901], look_s=[900, 901]))
    g = w.animals[0]
    g.leave = g.look = 1e9
    off, amps = [], []
    for n in range(60 * 60):
        w.step()
        if n > 20 * 60:
            off.append(np.linalg.norm(g.pos - g.at))
            amps.append(g.amp)
    assert g.stage == "hang" and max(off) < .35 and max(amps) < .05, (max(off), max(amps))
    assert max(abs(v) for v in g.rows) > .02       # and its side fins are never quite still


def test_it_takes_the_walls_as_they_are_now(tmp_path):
    """The tank made larger and smaller while it lives there: it swims back in from outside, and is not thrown."""
    w = B.World(None, 3, VIEWS, scene=scratch(tmp_path, True, room={"x": [-10.5, 10.5], "z": -22.5}, hang_s=[5, 10]))
    g = w.animals[0]
    assert g.room == w.room and g.room[2] <= -22.5             # the world's walls, wherever its size has put them
    w.set_size = None
    small = (-3.0, 3.0, -6.0)
    g.pos = next(x for x in w.waters if g in x.animals).swim.X[0] = np.array([4.5, w.tank["floor"] + 1, -5.0])
    g.at = g.goal = g.pos.copy()
    g.room = small
    fastest = 0.0
    for n in range(120 * 60):
        w.step()
        fastest = max(fastest, float(np.linalg.norm(w.waters[0].swim.xi[0, :3])))
        if small[0] < g.pos[0] < small[1] - .3 and g.pos[2] > small[2]:
            break
    assert small[0] < g.pos[0] < small[1] and fastest < .45, (g.pos, fastest)


def test_contact_moves_it_slowly(tmp_path):
    """Something large against its flank for a second: it gives, and never faster than a tenth of a metre a second or so."""
    w = B.World(None, 2, VIEWS, scene=scratch(tmp_path, True, hang_s=[900, 901]))
    g, fastest = w.animals[0], 0.0
    g.leave = 1e9
    for n in range(8 * 60):
        if n < 120:
            g.bump(g.A[:, 0], 0.0)
        w.step()
        fastest = max(fastest, abs(float(w.waters[0].swim.xi[0, :3] @ g.A[:, 0])))
    assert .03 < fastest < .2, fastest


def test_the_others_see_it_and_nobody_shoves_it(tmp_path):
    w = B.World(None, 4, VIEWS, scene=scratch(tmp_path, False))
    g = next(a for a in w.animals if getattr(a, "kind", "") == "grouper")
    assert g in w.ahead.animals and {"grouper_cruise", "grouper_glass", "grouper_rise", "grouper_yawn"} <= set(w.events)
    share, side, _, out = watched(w, g, 90)
    assert side < .2 and out == 0 and share["go"] < .4, (share, side, out)
    rec = g.record()
    assert set(rec) >= {"phase", "amp", "bend", "pect", "pamp", "k"} and len(rec["k"]) == 3 and all(abs(v) <= 1 for v in rec["k"]) and 0 <= rec["pamp"] <= 1
    assert w.event("grouper_yawn")
    wide = 0.0
    for _ in range(60 * 60):
        w.step()
        wide = max(wide, g.record()["pamp"])
        if wide > .9 and not g.busy():
            break
    assert wide > .9 and not g.busy()


def test_it_keeps_off_the_rocks(tmp_path):
    """Rocks as high as the ledges stand round it. It hangs, turns and goes among them for two minutes, and its skin is never in one."""
    f = scratch(tmp_path, True, hang_s=[3, 6], look_s=[5, 9])
    scene = json.loads(f.read_text())
    scene["tank"]["rocks"] = rocks = [[-4.5, -2.0, -1.67, -.3, -7.0, -4.0], [2.2, 4.5, -1.67, -.1, -6.5, -4.5], [-1.0, 1.5, -1.67, -.6, -10.0, -8.0]]
    f.write_text(json.dumps(scene))
    w = B.World(None, 6, VIEWS, scene=f)
    g, r = w.animals[0], np.array(rocks)
    g.pos = next(x for x in w.waters if g in x.animals).swim.X[0] = np.array([0.0, -.6, -3.5])
    g.at = g.goal = g.pos.copy()
    went = 0
    for n in range(120 * 60):
        w.step()
        went += g.stage == "go"
        if n % 15 == 0:
            P = g.hull()[:, None, :3]
            inside = ((P > r[:, [0, 2, 4]]) & (P < r[:, [1, 3, 5]])).all(2)
            assert not inside.any(), (w.t, g.pos, r[inside.any(0)])
    assert went > 600
