"""Two animals as they come together, every half second. Usage: meet.py seed a b from to scene.json   (a: a manta)"""
import sys, numpy as np
from pathlib import Path
from scipy.spatial import cKDTree
from aquarium.service.world import bigtank as B
from aquarium.service.tests.test_bigtank import VIEWS
seed, ia, ib, t0, t1 = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), float(sys.argv[4]), float(sys.argv[5])
w = B.World(None, seed, VIEWS, scene=Path(sys.argv[6]), propel="shark,trevally,turtle,manta"); a, b = w.animals[ia], w.animals[ib]; ask = list(w.events)
D = lambda x: np.degrees(np.arctan2(np.sin(x), np.cos(x)))
for n in range(int(t1 * 60)):
    w.step()
    if n > 3600 and n % 60 == 0:
        w.next = {k: 1e9 for k in w.next}; ask = [e for e in ask if not w.event(e)]
    if w.t < t0 or n % 30: continue
    gap = float(cKDTree(a.hull()[:, :3]).query(b.hull()[:, :3])[0].min())
    s = lambda m: "%-6s %+5.1f %+.1f %5.1f head %+4.0f pitch %+3.0f u %.2f steers %+.2f %+.2f sees %4.1f" % (m.do, *m.pos, D(m.yaw), np.degrees(m.pitch), m.speed, *m.steering, m.ahead.near(m) if m.ahead else 99)
    print("%.1f skins %.2f | %s bank %+3.0f walled %.1f pushed %.1f lag %.1f | %s" % (w.t, gap, s(a), np.degrees(a.bank), a.walled, a.pushed, a.lag, s(b)), flush=True)
