"""who_trace.py seed name from to every : any animal (seeds20's names) in the live scene's world, all four kinds on their own bodies: where its
skin is nearest the glass, what it does, and the nearest animals"""
import sys, os
import numpy as np
from pathlib import Path
from aquarium.service.world import bigtank
from aquarium.service.tests.test_bigtank import VIEWS
seed, who, t0, t1, every = int(sys.argv[1]), sys.argv[2], float(sys.argv[3]), float(sys.argv[4]), float(sys.argv[5])
w = bigtank.World(None, seed, VIEWS, scene=Path("aquarium/scene/big-tank.json"), propel=os.environ.get("PROPEL", "shark,trevally,turtle,manta"))
names = [s["name"] + str(i) for i, s in enumerate(w.kind)]; a = w.animals[names.index(who)]
for i in range(int(t1 * 60)):
    w.step()
    if w.t >= t0 and i % max(int(every * 60), 1) == 0:
        near = sorted((float(np.linalg.norm(o.pos - a.pos)), n, o) for n, o in zip(names, w.animals) if o is not a)[:2]
        print("%6.2f %-8s at %s head %+4.0f u %.2f pitch %+3.0f | skin to glass %+.3f | rank %s | %s" % (w.t, a.do, np.round(a.pos, 2), np.degrees(np.arctan2(np.sin(a.yaw), np.cos(a.yaw))), a.speed, np.degrees(a.pitch),
              float(a.hull()[:, 2].max()), a.rank, " ; ".join("%s %.1f m at %s (%s)" % (n, d, np.round(o.pos, 1), o.do) for d, n, o in near)))
