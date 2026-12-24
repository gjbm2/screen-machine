"""The big tank's trevally on the swimming core (aquarium/tools/bigtank_jack_swim.py; aquarium/service/world/bigtank_school.Bodies): a fish
moves only by what its body does to the water."""
import json
from pathlib import Path

import numpy as np
import pytest

from aquarium.service.world import bigtank as B
from aquarium.tools import bigtank_jack as J
from aquarium.tools import bigtank_jack_swim as JS

SCHOOL_ROW = Path(__file__).with_name("bigtank_school_row.json")


def test_a_trevally_swims_at_its_measured_speed_by_its_tail_alone():
    """Hunter and Zweifel's beat for 0.5 m/s in, the speed out, level and straight."""
    g = JS.gait(.5, hold=False, seconds=20)
    assert g["speed"] == pytest.approx(.5, rel=.1)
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
    scene = json.loads(B.SCENE.read_text())
    if not any(s["make"] == "school" for s in scene["species"]):
        scene["species"].append(json.loads(SCHOOL_ROW.read_text()))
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
