"""The runner's own loop on the big tank for a minute of real time: world.step() and the message each tick at its rate, counting late ticks
as aquarium/service/world/runner.py's child does. Usage: runner60.py [propel] [seconds]"""
import sys, time, gc
import numpy as np
from aquarium.service.world import bigtank, runner as RN
propel, secs = (sys.argv[1] if len(sys.argv) > 1 else "shark,manta"), float(sys.argv[2]) if len(sys.argv) > 2 else 60
w = bigtank.World(None, 3, propel=None if propel == "path" else propel)
gc.collect(); gc.freeze()
dt = 1.0 / RN.HZ; t0 = RN.raw_clock(); base = 0.0; n = late = 0; ms = []
while n < secs * RN.HZ:
    due = base + n * dt; wait = due - (RN.raw_clock() - t0)
    if wait > 0: time.sleep(wait)
    elif wait < -RN.BEHIND_S: base -= wait; late += 1; continue
    elif wait < -RN.MAX_CATCH_UP * dt: late += 1
    t = time.perf_counter(); w.step(); w.message(seq=n, time=due, epoch=1); ms.append((time.perf_counter() - t) * 1e3); n += 1
ms = np.array(ms)
print("%s: %d ticks at %d a second, late %d; a tick (step and message): median %.2f ms, 99%% %.2f, worst %.2f at tick %d; over %.1f ms (a tick's whole time): %d" % (
    propel, n, RN.HZ, late, np.median(ms), np.percentile(ms, 99), ms.max(), ms.argmax(), 1e3 * dt, (ms > 1e3 * dt).sum()))
