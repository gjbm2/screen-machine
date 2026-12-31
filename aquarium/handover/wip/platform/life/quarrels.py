"""Every seeing-off: how far and how fast each of the two goes, and how far apart they are after. python quarrels.py cast SECONDS [seed]"""
import sys
sys.path.insert(0, "aquarium/handover/wip/platform/life")
import numpy as np, real
w = real.World(sys.argv[1], int(sys.argv[3]) if len(sys.argv) > 3 else 1)
l = w.life
open_, done = [], []
for k in range(int(float(sys.argv[2]) * 60)):
    w.step()
    for t, what, i in l.news():
        if what == "sees off":
            open_.append(dict(i=i, j=l.mem[i]["j"], t=t, X=[], was=(w.b.X[i].copy(), w.b.X[l.mem[i]["j"]].copy())))
    for q in open_[:]:
        q["X"].append((w.b.X[q["i"]].copy(), w.b.X[q["j"]].copy()))
        if len(q["X"]) >= 180:
            open_.remove(q), done.append(q)
for q in done:
    X = np.array(q["X"]); L = l.L[[q["i"], q["j"]]]
    v = np.linalg.norm(np.diff(X, axis=0), axis=2) * 60 / L
    d = np.linalg.norm(X - np.array(q["was"])[None], axis=2) / L
    gap = np.linalg.norm(X[:, 0] - X[:, 1], axis=1) / L[1]
    print("%5.1f %s %d at %s %d: chaser %.1f L, fastest %.1f L/s after %.2f s; the other %.1f L in 1 s, %.1f in 3 s, fastest %.1f L/s after %.2f s; apart %.1f, %.1f after 1 s, %.1f after 3 s" % (
        q["t"], l.name[q["i"]], q["i"], l.name[q["j"]], q["j"], d[:60, 0].max(), v[:, 0].max(), v[:, 0].argmax() / 60, d[59, 1], d[-1, 1], v[:, 1].max(), v[:, 1].argmax() / 60, gap[0], gap[59], gap[-1]))
