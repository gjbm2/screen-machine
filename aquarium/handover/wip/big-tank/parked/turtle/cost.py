import time
import numpy as np
from aquarium.tools import bigtank_turtle_swim as TS
p, b, w, m = TS.alone(); dt = 1 / 60; who = np.array([0]); t = [0.0, 0.0, 0.0, 0.0]; n = 3000
for i in range(n):
    m.speed[:] = .36; m.turn[:] = .1 if i > 1500 else 0
    c = time.process_time(); m.sense(w, who, dt); t[0] += time.process_time() - c
    c = time.process_time(); m.act(dt); t[1] += time.process_time() - c
    c = time.process_time(); f = m.push(-1.45, 1.25); t[2] += time.process_time() - c
    c = time.process_time(); w.step(dt, push=f); t[3] += time.process_time() - c
print("one turtle, %d pieces, ms of processor a step: senses %.2f, reflex and pose into pieces %.2f, lungs and walls %.2f, the core's step %.2f; total %.2f" % (TS.PER, *(x / n * 1e3 for x in t), sum(t) / n * 1e3))
