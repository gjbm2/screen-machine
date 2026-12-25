"""ledge_in.py seed manta_name t_to : the live world (as seeds20 makes it) run to t_to; for that manta, how deep its body goes into any ledge box
(cm, inside points only), for how long, which part, what it was doing, and whether a pane of the big tank's real windows looks at the contact."""
import sys, os
import numpy as np
from pathlib import Path
from aquarium.service.world import bigtank as B
from aquarium.service.tests.test_bigtank import VIEWS
from aquarium.service import panes as P
seed, who, t_to = int(sys.argv[1]), sys.argv[2], float(sys.argv[3])
w = B.World(None, seed, VIEWS, scene=Path("aquarium/scene/big-tank.json"), propel=os.environ.get("PROPEL", "shark,trevally,turtle"))
names = [s["name"] + str(i) for i, s in enumerate(w.kind)]                  # as seeds20 names them
m = w.animals[names.index(who)]
R = np.array(w.tank.get("rocks", ()), float).reshape(-1, 6)
pn = P.panes("big-tank")
def seen(p):
    out = []
    for n, v in pn.items():
        e, ll, lr, ul = (np.asarray(v[k], float) for k in ("eye", "ll", "lr", "ul"))
        u, vv = lr - ll, ul - ll; nrm = np.cross(u, vv); d = p - e
        den = d @ nrm
        if abs(den) < 1e-9: continue
        t = ((ll - e) @ nrm) / den
        if t <= 0 or t >= 1: continue
        q = e + t * d - ll; a, b = (q @ u) / (u @ u), (q @ vv) / (vv @ vv)
        if 0 <= a <= 1 and 0 <= b <= 1: out.append(n)
    return out
was_yaw, was_y = m.yaw, m.pos[1]; inside_s = 0.0; most = (0.0,); rows = []
for n in range(int(t_to * 60)):
    w.step(); t = w.t
    rate = (np.arctan2(np.sin(m.yaw - was_yaw), np.cos(m.yaw - was_yaw))) * 60; climb_v = (m.pos[1] - was_y) * 60; was_yaw, was_y = m.yaw, m.pos[1]
    if t < float(os.environ.get("FROM", t_to - 25)): continue
    h = m.hull()[:, :3]; best = (0.0,)
    for q, (x0, x1, y0, y1, z0, z1) in enumerate(R):
        lo, hi = np.array([x0, y0, z0]), np.array([x1, y1, z1])
        ins = np.all((h > lo) & (h < hi), axis=1)
        if ins.any():
            dep = np.minimum(h[ins] - lo, hi - h[ins]).min(axis=1); k = int(dep.argmax())
            if dep[k] > best[0]: best = (float(dep[k]), q, h[ins][k])
    if best[0] > 0:
        inside_s += 1 / 60
        d = best[2] - m.pos; side = d[0] * np.cos(m.yaw) + d[2] * np.sin(m.yaw); fwd = d[0] * np.sin(m.yaw) - d[2] * np.cos(m.yaw)
        if best[0] > most[0]: most = (best[0], best[1], t, best[2], side, fwd)
        if n % 15 == 0: rows.append("%6.2f in ledge %d %.1f cm | point %s, %+.2f m to its right of %.2f half span, %+.2f m ahead | %s at %s head %+4.0f u %.2f pitch %+3.0f bank %+3.0f | turning %+5.1f deg/s, rising %+.2f m/s | seen by %s" % (
            t, best[1], 100 * best[0], np.round(best[2], 2), side, max(abs(m.half[0]) if hasattr(m, 'half') else 0, 0), fwd, m.do, np.round(m.pos, 2), np.degrees(m.yaw), m.speed, np.degrees(m.pitch), np.degrees(m.bank), np.degrees(rate), climb_v, seen(best[2]) or "no pane"))
print("seed %d %s: inside a ledge %.2f s in all, deepest %.1f cm (ledge %s at %.1f s, point %s)" % (seed, who, inside_s, 100 * most[0], most[1] if len(most) > 1 else "-", most[2] if len(most) > 1 else 0, np.round(most[3], 2) if len(most) > 1 else "-"))
if len(most) > 1:
    b = R[most[1]]; print("ledge %d box x %.2f..%.2f y %.2f..%.2f z %.2f..%.2f | box corners seen by: %s" % (most[1], *b, sorted({p for cx in b[:2] for cy in b[2:4] for cz in b[4:] for p in seen(np.array([cx, cy, cz]))}) or "no pane"))
print("\n".join(rows))
