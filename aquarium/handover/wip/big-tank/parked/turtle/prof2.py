import cProfile, pstats
import numpy as np
from aquarium.tools import bigtank_turtle_swim as TS
p, b, w, m = TS.alone(); dt = 1 / 60; who = np.array([0])
def go():
    for i in range(1500):
        m.sense(w, who, dt); m.act(dt); w.step(dt, push=m.push(-1.45, 1.25))
cProfile.run("go()", "/tmp/claude-1000/s/509632751876/scratchpad/turtle/prof.dat")
pstats.Stats("/tmp/claude-1000/s/509632751876/scratchpad/turtle/prof.dat").sort_stats("cumulative").print_stats(22)
