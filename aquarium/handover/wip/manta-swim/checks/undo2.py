"""Turning back out of a turn: held to the left for ten seconds, then asked hard to the right. A row a setting (and the turn asked), four places in
the beat. How far it goes on the way it was heading then, how long till its nose comes round, how it slides and how its nose rises or falls."""
import itertools, sys, numpy as np
from aquarium.tools import bigtank_manta_swim as MS
base = [({}, .28)]
for ask, tw, pu, tb in itertools.product((.28, .45, .6), (.45, .8), (.59, .9), (.98, 1.25)): base.append(({"twist_most": tw, "pull_most": pu, "turn_bank": tb, "twist_hold": .27 if tw < .5 else .4}, ask))
for x in ({"roll_rate": 2.5, "k_roll": 3.5}, {"turn_rate": .8, "roll_rate": 2.5}, {"k_p": .1}): base.append(({"twist_most": .8, "pull_most": .9, "turn_bank": 1.25, "twist_hold": .4, **x}, .45))
m = 4; n = m * len(base); p, wg, sw, mo = MS.alone(n=n); who = np.arange(n); dt = 1 / 60; T0 = 16; N = int((T0 + 16) / dt); wg.phase[:] = np.tile(np.arange(4) / 4, len(base))
for j in range(n):
    for k, v in base[j // m][0].items(): mo.S[k][j] = v
ask = np.repeat([a for _, a in base], m); mo.speed[:] = .78; Y, U, S_, P, X, B = (np.zeros((N, n)) for _ in range(6)); XZ = np.zeros((N, n, 2)); y = np.zeros(n)
for i in range(N):
    t = i * dt; mo.turn[:] = 0 if t < 5 else -.22 if t < T0 else ask; mo.climb[:] = 0
    mo.sense(sw, who, dt); mo.act(dt); push = np.zeros((len(p.owner), 3)); wg.loads(sw, who, dt, push); sw.step(dt, push=push)
    y -= sw.xi[:, 4] * dt; Y[i], U[i], P[i], B[i] = y, mo.S["uq"], np.degrees(mo.S["pitch"]), np.degrees(mo.S["roll"]); S_[i] = np.einsum("fi,fi->f", sw.xi[:, :3], sw.R[:, :, 0]); XZ[i] = sw.X[:, [0, 2]]
i0 = int(T0 / dt); print("asked | on by m | nose back where it was after s, 90 deg on after s | turn at 5-8 s, most | slide p95 most | nose lowest highest | speed least")
for k, (s, a) in enumerate(base):
    r = []
    for j in range(k * m, k * m + m):
        h = Y[i0, j]; f = np.array([np.sin(h), -np.cos(h)]); d = ((XZ[i0:, j] - XZ[i0, j]) @ f).max(); q = Y[i0:, j] - h
        lo = q.argmin(); b = lo + np.argmax(q[lo:] > 0) if (q[lo:] > 0).any() else 9999; c = np.argmax(q > 1.57) if (q > 1.57).any() else 9999; w = np.gradient(q, dt)
        r.append((d, b * dt, c * dt, w[300:480].mean(), np.convolve(w, np.ones(60) / 60, "valid").max(), np.percentile(np.abs(S_[i0:, j]), 95), np.abs(S_[i0:, j]).max(), P[i0:, j].min(), P[i0:, j].max(), U[i0:, j].min()))
    r = np.array(r); w = r.max(0); w[7] = r[:, 7].min(); w[9] = r[:, 9].min(); w[3] = r[:, 3].mean()
    print("%.2f | %.1f | %4.1f %4.1f | %.2f %.2f | %.2f %.2f | %3.0f %3.0f | %.2f  %s" % (a, *w, " ".join("%s %s" % kv for kv in s.items())))
