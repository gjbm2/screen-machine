"""Pitch, height, speed and the pull twist every half second at one held beat rate, for a few strengths of the pitch reflex."""
import sys, numpy as np
from aquarium.tools import bigtank_manta_swim as MS
ks = np.array([float(v) for v in (sys.argv[1] if len(sys.argv) > 1 else "1.6,0.5,0").split(",")]); n = len(ks)
p, wg, sw, mo = MS.alone(n=n); who = np.arange(n); dt = 1 / 60
mo.k_pitch = (ks, np.where(ks > 0, .5, 0.0)); mo.fixed[:] = .28
for i in range(int(46 / dt)):
    mo.sense(sw, who, dt); mo.act(dt)
    push = np.zeros((len(p.owner), 3)); wg.loads(sw, who, dt, push); sw.step(dt, push=push)
    if i * dt >= 30 and i % 30 == 0:
        fwd = -sw.R[:, :, 2]
        print("%5.1f ph %.2f | " % (i * dt, wg.phase[0] % 1) + " | ".join("pitch %+6.1f y %+.2f u %.2f pull %+.2f" % (np.degrees(np.arcsin(fwd[j, 1])), sw.X[j, 1], sw.xi[j, :3] @ fwd[j], wg.pitch_trim[j]) for j in range(n)))
