"""From slow and nose up, leaning the wrong way (as after a climb over somebody under the surface), asked to turn hard and go down: how it gets
going and round. A row a setting of the motor, twelve starts each."""
import numpy as np
from aquarium.tools import bigtank_manta_swim as MS
from aquarium.tools import bigtank_behave as B
sets = [{"pull_high": q, "swift_at": a} for q in (.0, .25, .4, .55, .7) for a in (.55, .7)] + [{"pull_high": q, "both_slow": .5} for q in (.4, .55)]
m = 20; n = m * len(sets); p, wg, sw, mo = MS.alone(n=n); who = np.arange(n); dt = 1 / 60; N = int(20 / dt); rng = np.random.default_rng(2)
u, pi, ba, ww, cl, ph = rng.uniform(.15, .5, m), rng.uniform(-.1, .65, m), rng.uniform(-.4, .1, m), rng.uniform(-.2, .05, m), rng.choice([-.45, 0, .2], m), rng.uniform(0, 1, m)
for j in range(n):
    q = j % m; A = B.turn(0.0, pi[q], ba[q]); sw.R[j] = A; sw.xi[j] = 0; sw.xi[j, :3] = -A[:, 2] * u[q]; sw.xi[j, 4] = -ww[q]; wg.phase[j] = ph[q]; mo.S['u'][j] = mo.S['uq'][j] = u[q]
    for k, v in sets[j // m].items(): mo.S[k][j] = v
mo.speed[:] = .74; mo.turn[:] = .28; mo.climb[:] = np.tile(cl, len(sets)); U, Y, H, P = (np.zeros((N, n)) for _ in range(4)); y = np.zeros(n); LOG = {j: [] for j in range(n)}
for i in range(N):
    mo.sense(sw, who, dt); mo.act(dt); push = np.zeros((len(p.owner), 3)); wg.loads(sw, who, dt, push); sw.step(dt, push=push)
    y += -sw.xi[:, 4] * dt; U[i], Y[i], H[i], P[i] = mo.S["uq"], y, sw.X[:, 1], np.degrees(mo.S["pitch"])
    if i % 40 == 0:
        for j in range(n): q = mo.S[j]; LOG[j].append('%4.1f u %.2f head %+4.0f pitch %+3.0f roll %+4.0f rate p %+.2f y %+.2f slip %+.2f | bend %+.2f lay %+3.0f lean %+.2f twist %+.2f pull %+.2f trim %+.2f hand %+.2f size %.2f hz %.2f' % (i * dt, q['uq'], np.degrees(y[j]), np.degrees(q['pitch']), np.degrees(q['roll']), q['e0'], -q['r1'], q['slip'], q['bend'], np.degrees(q['banked']), q['lean'], wg.roll_trim[j], wg.pitch_trim[j], q['trim'], q['hand'], q['size'], q['hz']))
for k, s in enumerate(sets):
    J = slice(k * m, k * m + m); t90 = [np.argmax(Y[:, j] > 1.57) * dt if (Y[:, j] > 1.57).any() else 99 for j in range(k * m, k * m + m)]
    print("%-36s turned after 5 s %+3.0f (worst %+3.0f), 10 s %+4.0f (%+4.0f) | 90 deg after %4.1f s, worst %4.1f | speed at 5 s %.2f (%.2f), 10 s %.2f (%.2f) | nose %.0f..%.0f | nose more than 15 over what is asked at 6, 10, 15 s: %d %d %d of 20; slow at 10 s: %d" % (s, *np.degrees([Y[300, J].mean(), Y[300, J].min(), Y[600, J].mean(), Y[600, J].min()]), np.median(t90), max(t90),
          U[300, J].mean(), U[300, J].min(), U[600, J].mean(), U[600, J].min(), P[120:, J].min(), P[120:, J].max(), *[(P[i, J] > 15 + np.degrees(np.maximum(mo.climb[J], 0))).sum() for i in (360, 600, 900)], (U[600, J] < .45).sum()))
import os
if os.environ.get('TRACE'):
    k = int(os.environ['TRACE']); J = range(k * m, k * m + m); w_ = sorted(J, key=lambda j: Y[600, j])[:2]
    for j in w_: print("start %d of set %s: u %.2f pitch %.0f bank %.0f w %.2f climb asked %.0f\n" % (j % m, sets[k], u[j % m], np.degrees(pi[j % m]), np.degrees(ba[j % m]), ww[j % m], np.degrees(cl[j % m])) + "\n".join(LOG[j]))
