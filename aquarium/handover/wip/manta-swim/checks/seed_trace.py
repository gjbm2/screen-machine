"""seed_trace.py seed manta from to every : one manta in the live scene's world (all four kinds on their own bodies), motor and body"""
import sys, os
import numpy as np
from pathlib import Path
from aquarium.service.world import bigtank
from aquarium.service.tests.test_bigtank import VIEWS
seed, j, t0, t1, every = int(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4]), float(sys.argv[5])
w = bigtank.World(None, seed, VIEWS, scene=Path("aquarium/scene/big-tank.json"), propel="shark,trevally,turtle,manta")
ma = [a for a, s in zip(w.animals, w.kind) if s["make"] == "manta"]
water = next(x for x in w.waters if hasattr(x, "wings")); mo = water.motor; m = ma[j]; o = ma[1 - j]
calls = []
_o = m._out
def _out(*a):
    r = _o(*a); calls.append((w.t, a[1], r, m.way_out, m.walled, tuple(round(float(c), 2) for c in a[0]))); return r
m._out = _out
for i in range(int(t1 * 60)):
    w.step()
    if i / 60 >= t0 and i % max(int(every * 60), 1) == 0:
        print(("pull %+.2f roll_trim %+.2f bend %+.2f due %+.2f slip %+.2f lean %+.2f banked %+.2f yaw_rate %+.2f | " % (water.wings.pitch_trim[j], water.wings.roll_trim[j], mo.bend[j], mo.due[j], mo.slip[j], mo.lean[j], mo.banked[j], -mo.r1[j]) if os.environ.get("PULL") else "") + "%5.2f %-5s at %+5.1f %+4.1f %+5.1f head %+4.0f u %.2f pitch %+3.0f bank %+4.0f roll %+4.0f | asks turn %+5.1f climb %+4.0f room %.2f | hz %.2f amp %.2f push %+.2f trim %+.2f | walled %.1f | other %.1f m" % (
            i / 60, m.do, *m.pos, np.degrees(m.yaw), m.speed, np.degrees(m.pitch), np.degrees(m.bank), np.degrees(mo.roll[j]), np.degrees(m.want[0]), np.degrees(m.want[2]), m.want[5],
            mo.hz[j], mo.amp[j], mo.push[j], mo.trim[j], getattr(m, "walled", 0), np.linalg.norm(m.pos - o.pos)))
        while calls:
            t_, side_, r_, wo_, wd_, cl_ = calls.pop(0); print("        _out at %.2f: side in %+.0f -> out %s | way_out before %+.0f walled before %.2f clear %s" % (t_, side_, tuple(round(float(v), 2) for v in r_), wo_, wd_, cl_))
