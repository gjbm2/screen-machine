"""pair_trace.py seed from to every : the two mantas side by side, what each asks, what each counts on of the other (its steering), skin to skin"""
import sys
import numpy as np
from pathlib import Path
from scipy.spatial import cKDTree
from aquarium.service.world import bigtank
from aquarium.service.tests.test_bigtank import VIEWS
seed, t0, t1, every = int(sys.argv[1]), float(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4])
w = bigtank.World(None, seed, VIEWS, scene=Path("aquarium/scene/big-tank.json"), propel="shark,trevally,turtle,manta")
ma = [a for a, s in zip(w.animals, w.kind) if s["make"] == "manta"]
D = np.degrees
for i in range(int(t1 * 60)):
    w.step()
    if w.t >= t0 and i % max(int(every * 60), 1) == 0:
        h0, h1 = ma[0].hull()[:, :3], ma[1].hull()[:, :3]
        skin = float(cKDTree(h1).query(h0)[0].min()) if np.linalg.norm(ma[0].pos - ma[1].pos) < 6 else 9.9
        row = ["%6.2f skin %.2f" % (w.t, skin)]
        for m in ma:
            st = getattr(m, "steering", (0, 0))
            row.append("%-5s %s hd %+4.0f w %+5.1f u %.2f p %+3.0f b %+4.0f | ask t %+5.1f c %+3.0f | steer %+5.1f %+3.0f | rank %4.1f wo %+d wl %.1f cl %.1f | look: near %.2f plain %.2f dt %+5.1f dc %+3.0f lag %.1f" % (
                m.do[:5], np.round(m.pos, 1), D(np.arctan2(np.sin(m.yaw), np.cos(m.yaw))), D(m.w), m.speed, D(m.pitch), D(m.bank),
                D(m.want[0]), D(m.want[2]), D(st[0]), D(st[1]), m.rank, m.way_out, m.walled, getattr(m, "close", 0), *(lambda k: (k[5], k[6], D(k[1]), D(k[2])))(m.ahead.kept[id(m)]), m.lag))
        print(" || ".join(row))
