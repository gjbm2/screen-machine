"""How far a manta goes on the way it was heading before its hardest turn has it heading away: the metres a wall needs. By the state it is in when it asks,
and beside what the look ahead believes (bigtank_open.last with the measured numbers, HARD, and the careful ones, SURE).
Usage: ahead_of_turn.py ; SETS="k_pitch=1,round_hard=1.5;..." one manta kind (3.0 m, cruise .78)"""
import os, numpy as np
from aquarium.tools import bigtank_manta_swim as MS, bigtank_manta as M, bigtank_open as O
sets = [eval("dict(%s)" % v) for v in os.environ.get("SETS", "").split(";")]
#        name, turn before (to the side it will turn to: +), climb before, for s
cases = [("level", 0.0, 0.0, 6, 0.0), ("in the other turn .16", -.16, 0.0, 6, 0.0), ("out of a climb", 0.0, .18, 4, 0.0), ("out of a steep one", 0.0, .45, 4, -.05), ("up out of the other turn", -.2, .3, 3, 0.0),
         ("level, to go down", 0.0, 0.0, 6, -.3), ("up out of the other, to go down", -.2, .3, 3, -.3), ("level, to go up", 0.0, 0.0, 6, .18)]
P, sides = 3, (1, -1); L = [(q, c, s, p) for q in range(len(sets)) for c in range(len(cases)) for s in sides for p in range(P)]; n = len(L)
p, wg, sw, mo = MS.alone(metres=3.0 / (2 * M.HALF), cruise=.78, n=n); wg.phase[:] = [(.1 + pp / P) % 1 for *_, pp in L]
for j, (q, *_) in enumerate(L):
    for k, x in sets[q].items(): mo.S[k][j] = x
who, dt, N = np.arange(n), 1 / 60, 38 * 60; go = 24.0; st = np.zeros((n, 4)); H = np.zeros((N, n)); X = np.zeros((N, n, 3)); D = np.zeros((N, n, 3))
for i in range(N):
    t = i * dt
    for j, (q, c, s, _) in enumerate(L):
        _, tb, cb, long, cd = cases[c]; to_t, to_c = (s * .28, cd) if t >= go else (s * tb, cb) if t >= go - long else (0.0, 0.0)
        eager = 1.8 if t >= go else 1.0
        st[j, 0], st[j, 1] = MS._follow(st[j, 0], st[j, 1], to_t, .5 * eager, .25, dt); st[j, 2], st[j, 3] = MS._follow(st[j, 2], st[j, 3], to_c, .6 * eager, .25, dt)
    mo.turn[:], mo.climb[:] = st[:, 0], st[:, 2]; mo.sense(sw, who, dt); mo.act(dt); push = np.zeros((len(p.owner), 3)); wg.loads(sw, who, dt, push); sw.step(dt, push=push)
    H[i], X[i], D[i] = np.arctan2(-sw.R[:, 0, 2], sw.R[:, 2, 2]), sw.X, np.stack([np.degrees(mo.roll), np.degrees(mo.pitch), mo.S["uq"]], 1)
H = np.unwrap(H, axis=0); i0 = int(go * 60)
print("3 m manta. How far ahead: metres its middle still goes the old way, mean and worst of 6; to 90 deg: seconds; believed: measured | careful numbers")
for q, v in enumerate(sets):
    print(v or "as it is")
    for c, (name, *_) in enumerate(cases):
        far, to90, bel, sure, turned, bank, slow, nose = [], [], [], [], [], [], [], []
        for j, (qq, cc, s, _) in enumerate(L):
            if (qq, cc) != (q, c): continue
            h0 = H[i0, j]; fwd = np.array([np.sin(h0), -np.cos(h0)]); d = (X[i0:, j][:, [0, 2]] - X[i0, j][[0, 2]]) @ fwd; h = s * (H[i0:, j] - h0); past = np.nonzero(h > np.pi / 2)[0]
            far.append(d[:past[0] + 1].max() if len(past) else d.max()); to90.append(past[0] / 60 if len(past) else 14.0)
            turned.append([np.degrees(h[60 * k]) for k in (2, 4, 6, 8, 10)]); bank.append([s * D[i0 + 60 * k, j, 0] for k in (2, 4, 6, 8, 10)]); nose.append([D[i0 + 60 * k, j, 1] for k in (4, 8)]); slow.append([D[i0 + 60 * k, j, 2] for k in (0, 4, 8)])
            w = (H[i0, j] - H[i0 - 72, j]) / 1.2; u = max(D[i0, j, 2], .4)
            for out, a in ((bel, (MS.HARD, MS.HARD_LAG, .08)), (sure, (MS.SURE, MS.ANSWER_LAG, .03))):
                r = O.last(0.0, -92.0, 0.0, u, w, a[0], a[1], 0.0, 0.0, -99.0, 99.0, -100.0, 0.0, 0.0, a[2]); out.append(8.0 - r[int(s > 0)])
        f = lambda A: " ".join("%4.0f" % x for x in np.mean(A, 0))
        print("  %-32s %.1f (%.1f) m, 90 deg after %4.1f (%4.1f) s | believed %.1f | %.1f m | turned at 2 4 6 8 10 s %s | bank %s | speed %s" % (name, np.mean(far), max(far), np.mean(to90), max(to90), np.mean(bel), np.mean(sure), f(turned), f(bank), " ".join("%.2f" % x for x in np.mean(slow, 0))), "| nose at 4 8 s", f(nose))
