"""The hardest turn asked just as it comes out of a climb (nose up, slower), as over a ledge: how soon it lies over and turns. Usage: noseturn.py ; SETS as overshoot.py"""
import itertools, os, numpy as np
from aquarium.tools import bigtank_manta_swim as MS, bigtank_manta as M
sets = [eval("dict(%s)" % v) for v in os.environ.get("SETS", "").split(";")]
cases = [(c, h, s) for c, h in ((0.0, 3.0), (.45, 1.5), (.45, 3.0), (.45, 5.0)) for s in (1, -1)]; cs = [(v, *k) for v in sets for k in cases]; n = len(cs)
p, wg, sw, mo = MS.alone(metres=3.0 / (2 * M.HALF), cruise=.78, n=n); wg.phase[:] = np.tile(np.random.default_rng(3).uniform(0, 1, len(cases)), len(sets))
for j, (v, *_) in enumerate(cs):
    for k, x in v.items(): mo.S[k][j] = x
who, dt, N = np.arange(n), 1 / 60, 32 * 60; go = 20.0; H = np.zeros((N, n)); D = np.zeros((N, n, 3)); st = np.zeros((n, 4))
for i in range(N):
    t = i * dt
    for j, (_, c, h, s) in enumerate(cs):
        to_t, to_c = (s * .28 if t >= go + h else 0.0), (0.0 if t < go else c if t < go + h else -.05)
        st[j, 0], st[j, 1] = MS._follow(st[j, 0], st[j, 1], to_t, .5 * 1.8, .25, dt); st[j, 2], st[j, 3] = MS._follow(st[j, 2], st[j, 3], to_c, .6 * 1.8, .25, dt)
    mo.turn[:], mo.climb[:] = st[:, 0], st[:, 2]; mo.sense(sw, who, dt); mo.act(dt); push = np.zeros((len(p.owner), 3)); wg.loads(sw, who, dt, push); sw.step(dt, push=push)
    H[i] = np.arctan2(-sw.R[:, 0, 2], sw.R[:, 2, 2]); D[i] = np.stack([np.degrees(mo.roll), np.degrees(mo.pitch), mo.S["uq"]], 1)
H = np.unwrap(H, axis=0)
print("climb asked, for s | nose and speed as the turn is asked | turned by after 1 2 3 4 5 6 s, deg | bank then | nose then")
for q, v in enumerate(sets):
    print(v)
    for k in range(0, len(cases), 2):
        a, b = q * len(cases) + k, q * len(cases) + k + 1; i0 = int((go + cases[k][1]) * 60); at = [i0 + 60 * x for x in range(1, 7)]
        f = lambda X, sg=(1, 1): [.5 * (sg[0] * X[i, a] + sg[1] * X[i, b]) for i in at]
        print("  %.2f %.1f | %+3.0f %.2f | %s | %s | %s" % (cases[k][0], cases[k][1], D[i0, [a, b], 1].mean(), D[i0, [a, b], 2].mean(), " ".join("%3.0f" % np.degrees(x) for x in f(H - H[i0], (1, -1))), " ".join("%3.0f" % x for x in f(D[..., 0], (1, -1))), " ".join("%+3.0f" % x for x in f(D[..., 1]))))
