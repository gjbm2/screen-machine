"""The gait at each speed asked: what it gets, how it beats (rate, size of stroke, share of the time resting at the top), how even its speed
is and how much it nods. Usage: gait.py [speeds m/s, comma separated]"""
import sys, numpy as np
from aquarium.tools import bigtank_manta_swim as MS, bigtank_manta as M
asks = [float(v) for v in (sys.argv[1] if len(sys.argv) > 1 else ".3,.4,.5,.6,.78,1.0,1.4").split(",")]
n = len(asks); p, wg, sw, mo = MS.alone(n=n); who = np.arange(n); dt = 1 / 60; L = wg.L[0]
T = 110; N = int(T / dt); log = np.zeros((N, n, 6))
for i in range(N):
    if i * dt >= 15: mo.speed[:] = asks
    mo.sense(sw, who, dt); mo.act(dt)
    push = np.zeros((len(p.owner), 3)); wg.loads(sw, who, dt, push); sw.step(dt, push=push)
    fwd = -sw.R[:, :, 2]
    log[i, :, 0] = np.einsum("fi,fi->f", sw.xi[:, :3], fwd); log[i, :, 1] = np.degrees(np.arcsin(np.clip(fwd[:, 1], -1, 1))); log[i, :, 2] = mo.hz * mo.run
    log[i, :, 3] = mo.amp; log[i, :, 4] = mo.hold; log[i, :, 5] = sw.X[:, 1]
print("line = Fish's rate for the speed it got")
print("asked   got  (least..most)  rate Hz  line Hz  stroke  resting %  lengths/beat  nod +-deg  pitch  height m/s")
q = log[N - int(40 / dt):]
for j, a in enumerate(asks):
    U = q[:, j, 0].mean(); beats = q[:, j, 2].sum() * dt
    hi = np.sort(q[:, j, 1]); nod = (hi[int(.97 * len(hi))] - hi[int(.03 * len(hi))]) / 2
    print("%5.2f %5.2f  (%.2f..%.2f) %8.3f %8.3f %7.2f %9.0f %12.2f %10.1f %6.1f %10.3f" % (a, U, q[:, j, 0].min(), q[:, j, 0].max(), beats / 40, M.beat_hz(U / L), q[:, j, 3].mean(), 100 * q[:, j, 4].mean(),
          U * 40 / max(beats, 1e-6) / L, nod, q[:, j, 1].mean(), (q[-1, j, 5] - q[0, j, 5]) / 40))
