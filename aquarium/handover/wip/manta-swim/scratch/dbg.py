import numpy as np, sys
np.seterr(all="raise")
from aquarium.tools import bigtank_manta_swim as MS, bigtank_manta as M
p, wg, sw, mo = MS.alone()
L = wg.L[0]; who = np.array([0]); dt = 1 / 60
print("mass %.0f kg, area %.2f m2, aspect %.2f, slope %s" % (wg.mass[0], wg.area_all[0], wg.aspect, np.round(wg.slope[:9], 2)))
print("added mass total %.0f kg" % p.mn.sum(), "strip chords", np.round((M.TRAIL(MS.edges()[1:]) - M.LEAD(MS.edges()[1:])), 3))
sw.start([[0, 0, -.9]]); wg.held[:] = 1; wg.shape(); wg.shape()
for i in range(400):
    wg.shape()
    push = np.zeros((len(p.owner), 3)); wg.loads(sw, who, dt, push)
    try:
        sw.step(dt, push=push)
    except FloatingPointError as e:
        print("step", i, e); break
    if i < 12 or i % 20 == 0:
        R = sw.R[0]
        print(i, "xi", np.round(sw.xi[0], 3), "thrust %.1f lift %.1f maxAoA %.1f" % (wg.thrust[0], wg.lift[0], np.degrees(np.abs(wg.alpha).max())), "push sum", np.round(push.sum(0), 1))
