"""What a step of the coming scene costs with the old mantas and with the new, the least of five identical runs of each, taken in turns (old, new, old ...),
in processor time, so that a busy machine shows least. Usage: costold.py [seconds] [seed]"""
import sys, time, gc
from pathlib import Path
import numpy as np
from aquarium.service.world import bigtank
T, seed = float(sys.argv[1]) if len(sys.argv) > 1 else 20, int(sys.argv[2]) if len(sys.argv) > 2 else 5
scene = Path(sys.argv[3] if len(sys.argv) > 3 else "aquarium/handover/wip/big-tank/publish/big-tank.json"); res = {"shark,trevally": [], "shark,trevally,manta": []}
for run in range(5):
    for propel in res:
        w = bigtank.World(None, seed, propel=propel, scene=scene); own = [0.0]
        def clock(obj, name):
            f = getattr(obj, name)
            def g(*a, **k):
                c = time.thread_time(); r = f(*a, **k); own[0] += time.thread_time() - c; return r
            setattr(obj, name, g)
        for a, s in zip(w.animals, w.kind):
            if s["make"] == "manta": clock(a, "step")
        for x in w.waters:
            if hasattr(x, "wings"): clock(x, "step")
        for _ in range(120): w.step()
        gc.collect(); gc.freeze(); n = int(T * 60); ms = np.zeros((n, 2))
        for i in range(n):
            own[0] = 0.0; c = time.thread_time(); w.step(); ms[i] = time.thread_time() - c, own[0]
        gc.unfreeze(); res[propel].append(1e3 * np.array([np.median(ms[:, 0]), np.percentile(ms[:, 0], 99), np.median(ms[:, 1]), np.percentile(ms[:, 1], 99)]))
        print("run %d %-20s world p50 %.2f p99 %.2f | both mantas p50 %.2f p99 %.2f ms" % (run, propel, *res[propel][-1]), flush=True)
for propel, r in res.items(): print("LEAST OF FIVE %-20s world p50 %.2f p99 %.2f | both mantas p50 %.2f p99 %.2f ms a step" % (propel, *np.min(r, 0)))
