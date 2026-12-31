"""What each rule said on the way to the glass: the mind's turn, the look ahead's, the walls' forecast (least water left, turning left / right) against what came.
Usage: whyglass.py seed manta from to"""
import sys
from pathlib import Path
import numpy as np
from aquarium.service.world import bigtank as B
from aquarium.service.tests.test_bigtank import VIEWS
from aquarium.tools import bigtank_open as O
seed, k, t0, t1 = int(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4])
w = B.World(None, seed, VIEWS, scene=Path("aquarium/handover/wip/manta-swim/runs/glass/scene.json"), propel="shark,trevally,manta")
ma = [i for i, s in enumerate(w.kind) if s["make"] == "manta"]; m = w.animals[ma[k]]
said, last = {}, O.last
def spy(x, z, *a):
    r = last(x, z, *a); said[(round(float(x), 6), round(float(z), 6))] = r; return r
O.last = spy
for n in range(int(t1 * 60)):
    was = m.pos.copy(); w.step()
    if n < t0 * 60 or n % 30: continue
    f = said.get((round(float(was[0]), 6), round(float(was[2]), 6)), (np.nan, np.nan)); q = m.ahead.kept[id(m)] if m.ahead is not None else [0] * 7
    near = sorted((round(float(np.linalg.norm(a.pos - m.pos)), 1), s["name"]) for a, s in zip(w.animals, w.kind) if a is not m)[:2]
    print("%.1f at %+.1f %.2f %.2f head %+4.0f u %.2f pitch %+3.0f bank %+3.0f w %+.2f late %.1f | forecast left %+.2f right %+.2f walled %.2f way_out %+.0f | mind %+.2f cross %+.2f shun %+.2f | look-ahead aside %+.2f climb %+.2f expects %.1f | asks %+.2f climb %+.2f | urge %.1f | near %s" % (
        n / 60, *m.pos, np.degrees(np.arctan2(np.sin(m.yaw), np.cos(m.yaw))), m.speed, np.degrees(m.pitch), np.degrees(m.bank), m.w, m._late(), *f, m.walled, m.way_out, m._way, m.mind.over, m.shun, q[1], q[2], q[5], m.want[0], m.want[2],
        np.linalg.norm(m.clear), near), flush=True)
    said.clear()
