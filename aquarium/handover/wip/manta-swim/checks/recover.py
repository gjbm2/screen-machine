"""A manta that has lost its way through the water: slow and nose up (or down). What stroke, rate and pitch twist gets it swimming level again.
Each is held for 8 s from the same start. Usage: recover.py [pitch deg] [speed]"""
import sys, itertools, numpy as np
from aquarium.tools import bigtank_manta_swim as MS
p0, u0 = np.radians(float(sys.argv[1]) if len(sys.argv) > 1 else 30), float(sys.argv[2]) if len(sys.argv) > 2 else .1
sets = [s for s in itertools.product((-.45, -.25, 0., .25), (.28, .38, .48), (.6, 1.0)) for _ in (0, 1)]; n = len(sets)
p, wg, sw, mo = MS.alone(n=n); who = np.arange(n); dt = 1 / 60; q = np.array(sets)
c, s = np.cos(p0), np.sin(p0); sw.R[:] = np.array([[1, 0, 0], [0, c, -s], [0, s, c]])      # nose (-z) up by p0
sw.start(-sw.R[:, :, 2] * u0); wg.phase[:] = np.tile([0., .5], n // 2); log = []
for i in range(int(8 / dt)):
    wg.pitch_trim[:] += np.clip(q[:, 0] - wg.pitch_trim, -1.5 * dt, 1.5 * dt); wg.left[:] = wg.right[:] = q[:, 2]; wg.held[:] = 0; wg.roll_trim[:] = 0
    wg.beat(q[:, 1], dt)
    push = np.zeros((len(p.owner), 3)); wg.loads(sw, who, dt, push); sw.step(dt, push=push)
    f = -sw.R[:, :, 2]; log.append(np.stack([np.degrees(np.arcsin(np.clip(f[:, 1], -1, 1))), np.einsum("fi,fi->f", sw.xi[:, :3], f), sw.X[:, 1]], 1))
L = np.array(log)
print("from pitch %+.0f deg at %.2f m/s; pitch at two places in the beat, and speed, each evened over a second\npull  rate  size |  after 2 s      4 s      6 s      8 s | rose m" % (np.degrees(p0), u0))
for k in range(0, n, 2):
    t = ["%+4.0f %+4.0f %5.2f" % (L[a - 30 : a + 30, k, 0].mean(), L[a - 30 : a + 30, k + 1, 0].mean(), L[a - 30 : a + 30, k : k + 2, 1].mean()) for a in (120, 240, 360, 449)]
    print("%+.2f  %.2f  %.1f  | %s | %+.2f" % (*sets[k], " | ".join(t), L[-1, k : k + 2, 2].mean()))
