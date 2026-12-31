"""What one turtle on its own flippers costs a step, all in: its wants (SwimTurtle.step, with the behaviour's think) and its water (reflex, pieces, walls, the core, what is written back)."""
import time, numpy as np
from aquarium.tools import bigtank_turtle_swim as TS
tank = {"floor": -1.665, "surface": 3.35}
t = TS.SwimTurtle([0.0, .1, -5.0], np.radians(90), 1.0, 1, .1, tank["floor"], tank["surface"], seed=3)
wa = TS.Water([t], tank); m, sw = wa.reflex, wa.swim
for i in range(600): t.step(1 / 60); wa.step(1 / 60)
a = b = 0.0; n = 18000; pc = time.perf_counter; each = []
for i in range(n):
    if i == 3000: t.tell("breathe")
    if i == 9000: t.tell("rest", (2.0, -5.0, 20.0))
    c0 = pc(); t.step(1 / 60); c1 = pc(); wa.step(1 / 60); c2 = pc()
    a += c1 - c0; b += c2 - c1; each.append(c2 - c0)
each = np.array(each) * 1e3
print("one turtle, %d steps (cruise, a breath, a rest): its wants %.3f ms, its water %.3f ms, together %.3f ms a step (median %.3f, 99th centile %.3f)" % (n, a / n * 1e3, b / n * 1e3, (a + b) / n * 1e3, np.median(each), np.percentile(each, 99)))
k = np.zeros(4); who = wa.who
for i in range(6000):
    c0 = pc(); m.sense(sw, who, 1 / 60); c1 = pc(); m.act(1 / 60); c2 = pc(); f = m.push(wa.floor, wa.surface, wa.glass); c3 = pc(); sw.step(1 / 60, push=f); c4 = pc()
    k += (c1 - c0, c2 - c1, c3 - c2, c4 - c3)
print("of the water: senses %.4f, reflex and pieces %.4f, lungs and walls %.4f, the core's step %.4f ms; the rest is handing wants in and the answer back" % tuple(k / 6000 * 1e3))
