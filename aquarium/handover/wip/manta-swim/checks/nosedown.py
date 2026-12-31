"""After a climb asked for a while, level is asked: how the nose comes down. Usage: nosedown.py ; SETS as overshoot.py"""
import os, numpy as np
from aquarium.tools import bigtank_manta_swim as MS, bigtank_manta as M
sets = [eval("dict(%s)" % v) for v in os.environ.get("SETS", "").split(";")]; cases = [(.18, 3.0), (.45, 1.5), (.45, 3.0), (.45, 5.0)]; cs = [(v, *k) for v in sets for k in cases for _ in range(2)]; n = len(cs)
p, wg, sw, mo = MS.alone(metres=3.0 / (2 * M.HALF), cruise=.78, n=n); wg.phase[:] = np.tile([.1, .6], n // 2)
for j, (v, *_) in enumerate(cs):
    for k, x in v.items(): mo.S[k][j] = x
who, dt, N, go = np.arange(n), 1 / 60, 36 * 60, 20.0; D = np.zeros((N, n, 4)); st = np.zeros((n, 2))
for i in range(N):
    t = i * dt
    for j, (_, c, h) in enumerate(cs): st[j] = MS._follow(st[j, 0], st[j, 1], 0.0 if t < go or t >= go + h else c, .6 * 1.8, .25, dt)
    mo.climb[:] = st[:, 0]; mo.sense(sw, who, dt); mo.act(dt); push = np.zeros((len(p.owner), 3)); wg.loads(sw, who, dt, push); sw.step(dt, push=push)
    D[i] = np.stack([np.degrees(mo.pitch), mo.S["uq"], wg.pitch_trim, mo.S["trim"]], 1)
D = .5 * (D[:, ::2] + D[:, 1::2]); print("climb, for s | nose at -1 (asked up) 0 1 2 3 4 5 6 8 10 s after level is asked | speed | pull | learnt")
for q in range(len(cs) // 2):
    if q % 4 == 0: print(cs[2 * q][0])
    _, c, h = cs[2 * q]; at = [int((go + h + x) * 60) for x in (-1, 0, 1, 2, 3, 4, 5, 6, 8, 10)]
    print("  %.2f %.1f |" % (c, h), " | ".join(" ".join(fm % D[i, q, k] for i in at) for k, fm in ((0, "%+3.0f"), (1, "%.2f"), (2, "%+.2f"), (3, "%+.2f"))))
