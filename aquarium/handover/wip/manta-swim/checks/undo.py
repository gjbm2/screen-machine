"""Slip sideways as turns are asked and undone at random, as in the tank: many settings of the motor side by side in one run, six mantas each.
Usage: undo.py            prints, for each: share of the time over 0.10 m/s, its 95th percentile and most, the turn it gave of the turn asked, height error"""
import numpy as np
from aquarium.tools import bigtank_manta_swim as MS
sets = [{}, {"over": .6}, {"over": 1.2}, {"over": 2.0}, {"no_push": .6}, {"no_push": .3}, {"over": 1.2, "no_push": .6}, {"over": 1.2, "no_push": .3}, {"over": 1.2, "twist_hold": .36}, {"over": 2.0, "bank_most": 1.6, "twist_hold": .36}, {"over": 1.2, "round": 1.8}, {"round": 1.8, "no_push": .5}]
m = 6; n = m * len(sets); p, wg, sw, mo = MS.alone(n=n); who = np.arange(n); dt = 1 / 60; N = int(70 / dt)
for j in range(n):
    for k, v in sets[j // m].items(): mo.S[k][j] = v
slip, w, ask, pitch, clim = (np.zeros((N, n)) for _ in range(5)); rng = np.random.default_rng(3); plan = [[(t, rng.choice([-1, 1]) * rng.uniform(.08, .28), rng.uniform(-.3, .3)) for t in np.arange(4, 71, 5) + rng.uniform(-1.5, 1.5)] for _ in range(m)]
mo.speed[:] = .78
for i in range(N):
    if i % 30 == 0:
        for j in range(n):
            q = [x for x in plan[j % m] if x[0] <= i * dt]; mo.turn[j], mo.climb[j] = q[-1][1:] if q else (0, 0)
    mo.sense(sw, who, dt); mo.act(dt); push = np.zeros((len(p.owner), 3)); wg.loads(sw, who, dt, push); sw.step(dt, push=push)
    slip[i] = np.einsum("fi,fi->f", sw.xi[:, :3], sw.R[:, :, 0]); w[i] = -sw.xi[:, 4]; ask[i] = mo.turn; pitch[i] = mo.S["pitch"]; clim[i] = mo.climb
for k, s in enumerate(sets):
    J = slice(k * m, k * m + m); q = np.abs(slip[600:, J]); a = ask[600:-120, J]; g = w[720:, J]
    print("%-58s over .10: %3.0f%%  p95 %.2f  most %.2f | turn given %.2f of asked, off by %.3f | nose off %.1f deg (%.0f .. %+.0f)" % (s, 100 * (q > .1).mean(), np.percentile(q, 95), q.max(), (a * g).sum() / (a * a).sum(), np.sqrt(((a - g) ** 2).mean()), np.degrees(np.sqrt(((pitch - clim)[600:, J] ** 2).mean())), *np.degrees(np.percentile((pitch - clim)[600:, J], [5, 95]))))
