"""Do the turtle's reflexes chatter? Over a steady 20 s: the share of steps on which the step-to-step change of each control, and of its turning
rates, reverses sign. And the processor cost of a step with the compiled core."""
import time
import numpy as np
from aquarium.tools import bigtank_turtle_swim as TS, bigtank_turtle as T
dt = 1 / 60; who = np.array([0])
for name, held in (("beating without a pause", True), ("cruising: beats and glides", False), ("turning at 10 degrees a second", False)):
    p, b, w, m = TS.alone()
    if held: m.slow = m.quick = 1.0
    rows = []; t = [0.0, 0.0, 0.0, 0.0]
    for i in range(int(45 / dt)):
        m.speed[:] = 5.0 if held else .36; m.turn[:] = np.radians(10) if name.startswith("turning") and i * dt > 15 else 0.0
        c = time.process_time(); m.sense(w, who, dt); t[0] += time.process_time() - c
        c = time.process_time(); m.act(dt); t[1] += time.process_time() - c
        c = time.process_time(); f = m.push(-1.6, 3.3); t[2] += time.process_time() - c
        c = time.process_time(); w.step(dt, push=f); t[3] += time.process_time() - c
        pose = T.posed(b.record(0))
        rows.append((b.look[0, 0], b.look[0, 1], b.rudder[0], b.effort[0, 0], b.effort[0, 1], pose["lift"], pose["trim"][0], pose["trim"][1], *w.xi[0, 3:6]))
    a = np.array(rows)[int(25 / dt):]
    d = np.diff(a, axis=0)
    flips = [(np.sign(d[1:, k]) * np.sign(d[:-1, k]) < 0).mean() for k in range(a.shape[1])]
    size = [np.abs(d[:, k]).mean() for k in range(a.shape[1])]
    names = ("head aside", "head up", "hind swing", "effort L", "effort R", "hind lift", "trim L", "trim R", "turning x", "turning y", "turning z")
    print(name + ": share of steps reversing: " + ", ".join("%s %.0f%%" % (n_, 100 * f) for n_, f in zip(names, flips)))
    print("   mean step-to-step change: " + ", ".join("%s %.1e" % (n_, z) for n_, z in zip(names, size)))
    n = len(rows)
    print("   processor a step, ms: senses %.3f, reflex and pose into pieces %.3f, lungs and walls %.3f, the core's step %.3f; total %.3f" % (*(x / n * 1e3 for x in t), sum(t) / n * 1e3))
