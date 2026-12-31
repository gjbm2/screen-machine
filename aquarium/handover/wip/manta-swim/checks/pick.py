"""The calmest and fullest 30 s to film through a TV: seconds from which the mantas are in front of it and near. Usage: pick.py seed seconds [pane]  -> prints from"""
import os, sys, numpy as np
from pathlib import Path
from aquarium.service.world import bigtank
from aquarium.tools import bigtank_film as F, bigtank_tank as T
panes, _ = T.panes(); pane = panes[sys.argv[3] if len(sys.argv) > 3 else "south-screen"]; n = int(float(sys.argv[2]) * 60)
w = bigtank.World(None, int(sys.argv[1]), F.views(panes), propel="shark,manta", scene=Path(os.environ["SCENE"])); ma = next(x for x in w.waters if hasattr(x, "wings")).mantas
S = np.zeros(n); e, m0, half = pane["eye"], pane["mid"], pane["width"] / 2
for i in range(n):
    w.step()
    for m in ma:
        d = e[2] - m.pos[2]; sx = e[0] + (m.pos[0] - e[0]) * e[2] / d - m0[0]
        if abs(sx) < half: S[i] += min(6 / d, 1.5)
c = np.r_[0, np.cumsum(S)]; k = 1800; q = (c[k:] - c[:-k])[300:]; b = int(np.argmax(q)) + 300
print("%.1f" % (b / 60)); print("shown %.2f of the time, by weight; from %.0f s" % (q.max() / k, b / 60), file=sys.stderr)
