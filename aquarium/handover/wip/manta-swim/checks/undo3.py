"""How fast is a turn one way undone, and the other way begun? Lone mantas: a turn asked for `held` seconds, then the hardest the other way. Time until it turns no more the
first way (over one beat), until it makes .13 and .2 the other way; and how far its heading went on the first way meanwhile. Beside it what bigtank_open._answer says. Usage: undo3.py"""
import itertools, numpy as np
from aquarium.tools import bigtank_manta_swim as MS, bigtank_manta as M, bigtank_open as O
cs = [(a, h, s) for a, h in itertools.product((.0, .14, .22, .28), (1.0, 2.0, 4.0, 12.0)) for s in (1, -1)]; n = len(cs)
p, wg, sw, mo = MS.alone(metres=3.0 / (2 * M.HALF), cruise=.78, n=n); wg.phase[:] = np.random.default_rng(3).uniform(0, 1, n)
who, dt, N = np.arange(n), 1 / 60, 50 * 60; H = np.zeros((N, n)); now, pace = np.zeros(n), np.zeros(n); go = 20.0
for i in range(N):
    t = i * dt
    for j, (a, h, s) in enumerate(cs):
        to = 0.0 if t < go else -s * a if t < go + h else s * .28
        now[j], pace[j] = MS._follow(now[j], pace[j], to, .5 * 1.8, .25, dt)
    mo.turn[:] = now; mo.sense(sw, who, dt); mo.act(dt); push = np.zeros((len(p.owner), 3)); wg.loads(sw, who, dt, push); sw.step(dt, push=push)
    H[i] = np.arctan2(-sw.R[:, 0, 2], sw.R[:, 2, 2])
H = np.unwrap(H, axis=0); b = 60
R = np.zeros_like(H); R[b:-b] = (H[2 * b:] - H[:-2 * b]) / (2 * b * dt)
print("first turn, held s | turning then | zero after s, .13 after, .20 after | went on the first way, deg | the forecast's own: zero, .13, .20, deg")
for j in range(0, n, 2):
    a, h, _ = cs[j]; k = int((go + h) * 60); out = []
    for q in (j, j + 1):
        s = cs[q][2]; r = s * R[k:, q]; f = lambda v: (np.flatnonzero(r > v)[0] / 60 if (r > v).any() else 99); out.append((s * R[k, q], f(0), f(.13), f(.20), np.degrees(-(s * (H[k:, q] - H[k, q])).min())))
    r, t, th, z = out[0][0] * .5 + out[1][0] * .5, 0.0, 0.0, [99, 99, 99]; r0 = r; low = 0
    while t < 20:
        r = O._answer(r, MS.HARD, .1, MS.ANSWER_LAG); t += .1; th += r * .1; low = min(low, th)
        for c, v in enumerate((0, .13, .2)):
            if r > v and z[c] == 99: z[c] = t
    print("  %.2f %4.0f | %+.3f | %.1f %.1f %.1f | %3.0f || %.1f %.1f %.1f | %3.0f" % (a, h, *np.mean(out, 0), *z, -np.degrees(low)))
