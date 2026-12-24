"""What the two mantas cost a step in the whole tank, apart from everybody else: their minds (each SwimManta.step), their bodies (Water.step) and
the parts of that; median, 99th percentile and the worst, ms, and what else was going on at the worst. Usage: cost.py [seconds] [seed] [propel]"""
import sys, time, gc, numpy as np
from aquarium.service.world import bigtank
T, seed, propel = float(sys.argv[1]) if len(sys.argv) > 1 else 40, int(sys.argv[2]) if len(sys.argv) > 2 else 5, sys.argv[3] if len(sys.argv) > 3 else "shark,manta"
w = bigtank.World(None, seed, propel=propel); took = {}
def clock(obj, name, label):
    f = getattr(obj, name); took[label] = []; t = took[label]
    def g(*a, **k):
        c = time.perf_counter(); r = f(*a, **k); t.append(time.perf_counter() - c); return r
    setattr(obj, name, g)
wt = next(x for x in w.waters if hasattr(x, "wings"))
for i, m in enumerate(wt.mantas): clock(m, "step", "mind %d" % i); clock(m, "_see", "  look %d" % i); clock(m, "hull", "hull %d" % i)
clock(wt, "step", "both bodies"); clock(wt.swim, "step", "  the core's step"); clock(wt.wings, "loads", "  wing loads"); clock(wt.wings, "beat", "  the stroke"); clock(w, "_apart", "world: pairs apart"); clock(w, "step", "the whole world")
for _ in range(120): w.step()
for t in took.values(): t.clear()
gc.collect(); gc.freeze()
for _ in range(int(T * 60)): w.step()
print("%-22s %7s %7s %7s %7s" % ("ms a call", "p50", "p99", "worst", "calls"))
for k, t in took.items():
    if t: a = 1e3 * np.array(t); print("%-22s %7.3f %7.3f %7.3f %7d" % (k, np.median(a), np.percentile(a, 99), a.max(), len(a)))
m = 1e3 * (np.array(took["mind 0"]) + np.array(took["mind 1"]) + np.array(took["both bodies"])); print("both mantas, a step: p50 %.3f  p99 %.3f  worst %.3f ms" % (np.median(m), np.percentile(m, 99), m.max()))
