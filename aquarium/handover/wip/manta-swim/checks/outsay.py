"""What a manta compared when a wall left it only a hard turn. Usage: outsay.py seed manta from to scene.json   (every half second)"""
import sys, numpy as np
from pathlib import Path
from aquarium.service.world import bigtank as B
from aquarium.service.tests.test_bigtank import VIEWS
from aquarium.tools import bigtank_manta_swim as MS, bigtank_ahead as A_
seed, k, a, b = int(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4]); said = {}
was = MS._best_out
def spy(*q):
    r = was(*q); said["q"], said["r"] = q, r; return r
MS._best_out = spy; last = MS.O.last; two = []; seen = 0
def lspy(*q):
    r = last(*q); two.append((q[5], r)); return r
MS.O.last = lspy
w = B.World(None, seed, VIEWS, scene=Path(sys.argv[5]), propel="shark,trevally,turtle,manta"); m = w.animals[k]; step = m.step
def mine(dt, others=()):
    said.clear(); two.clear(); r = step(dt, others); m._two = list(two); m._said = dict(said); return r
m.step = mine
ask = list(w.events)
for n in range(int(b * 60)):
    w.step()
    if n > 3600 and n % 60 == 0:
        w.next = {k_: 1e9 for k_ in w.next}; ask = [e for e in ask if not w.event(e)]
    if w.t < a or not m._said or n % 30 > 11 or w.t - seen < .4: continue
    seen = w.t
    q, r = m._said["q"], m._said["r"]; tr = q[15]; line = []
    for s in (-1.0, 1.0):
        t = np.empty((A_.TRACK, 4)); A_._track(q[0], q[1], q[2], q[3], q[4], s * q[8], 0.0, q[5], 8.0, t); near = []
        for j in range(len(tr)):
            gaps = [np.linalg.norm(t[i, :3] - tr[j, i, :3]) - A_._reach(q[6], t[i, 3], *((t[i, :3] - tr[j, i, :3]) / np.linalg.norm(t[i, :3] - tr[j, i, :3]))) - A_._reach(tuple(q[16][j]), tr[j, i, 3], *((t[i, :3] - tr[j, i, :3]) / np.linalg.norm(t[i, :3] - tr[j, i, :3]))) for i in range(A_.TRACK)]; i = int(np.argmin(gaps)); near.append("%.1fm@%.0fs" % (gaps[i], (i + 1) * .5))
        line.append("%s short %.1f nearest %s" % ("L" if s < 0 else "R", q[10] if s < 0 else q[11], ",".join(near) or "-"))
    print("%5.1f at %+.1f %.1f %.1f head %+4.0f w %+.2f bank %+3.0f u %.2f | way clear L %.1f R %.1f sure L %.1f R %.1f | %s | took %+.0f climb %+.2f (was %+.0f)" % (w.t, *m.pos, np.degrees(np.arctan2(np.sin(m.yaw), np.cos(m.yaw))), m.w, np.degrees(m.bank), m.speed, *m._two[0][1], *m._two[1][1], " | ".join(line), *r, q[13]), flush=True)
