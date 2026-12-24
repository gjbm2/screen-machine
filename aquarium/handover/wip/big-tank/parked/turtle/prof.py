import cProfile, pstats, time
import numpy as np
from aquarium.tools import bigtank_turtle_swim as TS
p, b, w, m = TS.alone(); who = np.array([0]); dt = 1 / 60; m.speed[:] = 5
def run(n):
    for i in range(n):
        m.sense(w, who, dt); m.act(dt); w.step(dt)
run(50)
c = time.process_time(); run(300); print("ms/step cpu %.3f" % ((time.process_time() - c) / 300 * 1e3))
pr = cProfile.Profile(); pr.enable(); run(300); pr.disable()
pstats.Stats(pr).sort_stats("cumulative").print_stats(16)
