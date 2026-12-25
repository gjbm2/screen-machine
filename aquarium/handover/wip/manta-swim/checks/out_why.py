"""out_why.py seed manta t0 t1 : each fresh choice of the wall rule's side between t0 and t1, with the others, the rocks, the sand/air taken out in turn"""
import sys
import numpy as np
from pathlib import Path
from aquarium.service.world import bigtank
from aquarium.service.tests.test_bigtank import VIEWS
import aquarium.tools.bigtank_manta_swim as M
seed, j, t0, t1 = int(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4])
w = bigtank.World(None, seed, VIEWS, scene=Path("aquarium/scene/big-tank.json"), propel="shark,trevally,turtle,manta")
ma = [a for a, s in zip(w.animals, w.kind) if s["make"] == "manta"]; m, o = ma[j], ma[1 - j]
orig = M._best_out
def wrap(*a):
    r = orig(*a)
    if t0 <= w.t <= t1 and a[13] == 0 and m.way_out == 0:              # a fresh choice (was 0), by this manta
        a = list(a); E = np.empty((0, M.A_.TRACK, 4))
        alt = {"no others": orig(*a[:15], E, np.empty((0, 3)), *a[17:20], np.empty(0)),
               "no rocks": orig(*a[:19], np.empty((0, 6)), a[20]),
               "no sand/air": orig(*a[:17], -99.0, 99.0, *a[19:]),
               "w=0": orig(*a[:3], 0.0, *a[4:]),
               "none of them": orig(*a[:3], 0.0, *a[4:15], E, np.empty((0, 3)), -99.0, 99.0, np.empty((0, 6)), np.empty(0))}
        print("t %.2f at %s yaw %+.0f w %+.2f pitch %+.0f speed %.2f short %.2f %.2f side %+d -> %s | others %d rocks %d sand %.2f air %.2f | other manta %.1f m" % (
            w.t, np.round(m.pos, 1), np.degrees(a[1]), a[3], np.degrees(a[2]), a[4], a[10], a[11], a[12], r, len(a[15]), len(a[19]), a[17], a[18], np.linalg.norm(o.pos - m.pos)))
        for k, v in alt.items():
            print("    %-13s -> side %+d climb %+.2f" % (k, v[0], v[1]))
    return r
M._best_out = wrap
while w.t < t1:
    w.step()
