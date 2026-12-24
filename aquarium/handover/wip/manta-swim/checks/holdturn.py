"""A long turn held while it is asked to go up or down: where its nose settles, from a start nose high. A row a setting, a column a (turn, climb)."""
import numpy as np
from aquarium.tools import bigtank_manta_swim as MS
sets = [{}, {"over": 1.2}, {"over": 2.5}, {"no_push": .5}, {"over": 1.2, "no_push": .5}, {"over": 2.5, "bank_most": 1.6}, {"over": 1.2, "round": 1.5}, {"round": 1.5}]
cases = [(.22, -.45), (.28, -.45), (.28, 0.), (.28, .3), (.15, -.3), (.22, 0.)]; c = len(cases); n = c * len(sets)
p, wg, sw, mo = MS.alone(n=n); who = np.arange(n); dt = 1 / 60; N = int(34 / dt); P, W, S_, B = (np.zeros((N, n)) for _ in range(4))
for j in range(n):
    for k, v in sets[j // c].items(): mo.S[k][j] = v
mo.speed[:] = .78
for i in range(N):
    t = i * dt; mo.turn[:] = [cases[j % c][0] if t > 6 else 0 for j in range(n)]; mo.climb[:] = [cases[j % c][1] if t > 10 else .35 for j in range(n)]
    mo.sense(sw, who, dt); mo.act(dt); push = np.zeros((len(p.owner), 3)); wg.loads(sw, who, dt, push); sw.step(dt, push=push)
    P[i], W[i], B[i] = np.degrees(mo.S["pitch"]), -sw.xi[:, 4], np.degrees(mo.S["roll"]); S_[i] = np.einsum("fi,fi->f", sw.xi[:, :3], sw.R[:, :, 0])
print("asked (turn, climb deg):", "  ".join("%.2f %+3.0f" % (a, np.degrees(b)) for a, b in cases), "| shown: nose 5 s after, and settled / turn / bank")
for k, s in enumerate(sets):
    print("%-34s" % s, " | ".join("%+3.0f %+3.0f/%.2f/%2.0f" % (P[int(15 / dt) - 60:int(15 / dt) + 60, k * c + j].mean(), P[int(24 / dt):, k * c + j].mean(), W[int(24 / dt):, k * c + j].mean(), B[int(24 / dt):, k * c + j].mean()) for j in range(c)), " slip p95 %.2f" % np.percentile(np.abs(S_[600:, k * c:k * c + c]), 95))
