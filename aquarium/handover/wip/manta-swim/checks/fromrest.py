"""What a manta stopped in open water can do with its wings: each row a way of beating, held for 8 s from rest. Yaw, pitch, roll turned (degrees) and
how far it went, at 3, 5 and 8 s."""
import itertools, numpy as np
from aquarium.tools import bigtank_manta_swim as MS, bigtank_manta as M
rows = [(l, r, h, pull, roll) for (l, r), h in itertools.product(((1, 1), (.5, 1.5), (.1, 1.3), (0, 1)), (.27, .45)) for pull, roll in ((0, 0), (.5, 0), (-.5, 0), (0, .4), (0, -.4))]
n = len(rows); p, wg, sw, mo = MS.alone(metres=3.0 / (2 * M.HALF), cruise=.78, n=n); who = np.arange(n); dt = 1 / 60
sw.xi[:] = 0; R0 = sw.R.copy(); X0 = sw.X.copy(); Y = np.zeros((481, n)); out = {}
hz = np.array([r[2] for r in rows])
for i in range(481):
    k = min(i / 60, 1)
    wg.left[:], wg.right[:] = [1 + k * (r[0] - 1) for r in rows], [1 + k * (r[1] - 1) for r in rows]; wg.pitch_trim[:], wg.roll_trim[:] = [k * r[3] for r in rows], [k * r[4] for r in rows]; wg.held[:] = 0
    wg.beat(hz, dt); push = np.zeros((len(p.owner), 3)); wg.loads(sw, who, dt, push); sw.step(dt, push=push)
    R = sw.R; Y[i] = np.arctan2(-R[:, 0, 2], R[:, 2, 2])
    if i in (180, 300, 480): out[i] = np.degrees(np.unwrap(Y[:i + 1], axis=0)[-1]), np.degrees(np.arcsin(-R[:, 1, 2])), np.degrees(np.arctan2(-R[:, 1, 0], R[:, 1, 1])), np.einsum('ij,ij->i', sw.X - X0, -R0[:, :, 2])
print("left right  hz  pull twist | yaw pitch roll forward at 3 s | 5 s | 8 s")
for j, r in enumerate(rows): print("%.1f %.1f %.2f %+.1f %+.1f | " % r + " | ".join("%+4.0f %+4.0f %+4.0f %+.2f m" % tuple(v[j] for v in out[i]) for i in (180, 300, 480)))
