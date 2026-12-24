"""The hardest turns, each size: metres it goes on towards a wall it was heading straight for (reach), seconds to 90 degrees, rate, lean, level lost.
From a cruise, and from slow with its nose up (a climb over something just before). Rows: gains tried."""
import itertools, numpy as np
from aquarium.tools import bigtank_manta_swim as MS, bigtank_manta as M
import json, sys
rows = json.loads(sys.argv[1]) if len(sys.argv) > 1 else [{}]
print("gains | span asked start | 90 deg after s, reach m, rate rad/s, lean, slide p95, level change, slowest")
for g in rows:
    cs = list(itertools.product((3.0, 2.4), (.18, .28), (0, 1))); n = len(cs)
    p, wg, sw, mo = MS.alone(metres=np.array([c[0] / (2 * M.HALF) for c in cs]), cruise=np.array([.78 if c[0] == 3 else .70 for c in cs]), n=n)
    mo.S["pace"] = [.9 if c[0] == 3 else 1.1 for c in cs]
    for k, v in g.items(): mo.S[k] = v
    who = np.arange(n); dt = 1 / 60; N = 60 * 45; T0 = 20 * 60; H = np.zeros((N, n)); X = np.zeros((N, n, 3)); B, SL, U = H.copy(), H.copy(), H.copy()
    for i in range(N):
        mo.climb[:] = [.35 if c[2] and 14 * 60 < i < T0 else 0 for c in cs]; mo.turn[:] = [c[1] if i > T0 else 0 for c in cs]
        mo.sense(sw, who, dt); mo.act(dt); push = np.zeros((len(p.owner), 3)); wg.loads(sw, who, dt, push); sw.step(dt, push=push)
        R = sw.R; H[i] = np.arctan2(-R[:, 0, 2], R[:, 2, 2]); X[i] = sw.X; B[i] = mo.roll; U[i] = mo.S["uq"]; SL[i] = np.einsum('ij,ij->i', sw.xi[:, :3], R[:, :, 0])
    H = np.unwrap(H, axis=0)
    for j, c in enumerate(cs):
        h = np.abs(H[T0:, j] - H[T0, j]); q = np.flatnonzero(h > np.pi / 2); e = q[0] if len(q) else N - T0 - 1
        f = np.array([np.sin(H[T0, j]), 0, -np.cos(H[T0, j])]); go = (X[T0:, j] - X[T0, j]) @ f
        r = slice(T0 + 300, T0 + max(e, 420))
        print("%-32s | %.1f %.2f %s | %5.1f s %5.2f m %.3f  %3.0f  %.2f  %+.2f  %.2f" % (g, c[0], c[1], "slow, nose up" if c[2] else "cruise       ", e / 60, go[:e + 1].max(), (h[max(e, 420)] - h[300]) / ((max(e, 420) - 300) / 60),
              np.degrees(np.abs(B[r, j]).max()), np.percentile(np.abs(SL[r, j]), 95), X[T0 + e, j, 1] - X[T0, j, 1], U[T0:T0 + e, j].min()), flush=True)
