"""What the look ahead weighed for one animal, each time it looked: every turn and climb it could take, and what each cost. Usage: weighs.py seed animal from to scene.json"""
import sys, numpy as np
from pathlib import Path
from aquarium.service.world import bigtank as B
from aquarium.tools import bigtank_ahead as A_
seed, k, t0, t1 = int(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4])
w = B.World(None, seed, scene=Path(sys.argv[5]), propel="shark,trevally,turtle,manta"); me = w.animals[k]; ahead = me.ahead; was = ahead._look
def look(a, turn, climb, kept):
    if a is not me or w.t < t0:
        return was(a, turn, climb, kept)
    q = {}
    real = A_._weigh
    def spy(*args):
        q["args"] = args; return real(*args)
    A_._weigh = spy
    try:
        was(a, turn, climb, kept)
    finally:
        A_._weigh = real
    a_ = list(q["args"]); out = []
    for t in (a_[9],) + tuple(s * a_[7] for s in A_.SHARES):
        row = []
        for c in (a_[10],) + tuple(c * a_[8] for c in A_.CLIMBS):
            b = list(a_); b[9], b[10] = t, c; b[11], b[12] = t, c                 # its wish only: what that costs, as near as it comes
            r = real(*b); row.append("%+.2f:%4.1f" % (c, r[3]))
        out.append("t %+.2f | %s" % (t, " ".join(row)))
    print("%.1f at %+.1f %+.1f %+.1f pitch %+3.0f wish %+.2f %+.2f -> took %+.2f %+.2f near %.2f (straight on %.2f) others %d | lag %.1f steepest %.2f" % (w.t, *a.pos, np.degrees(a.pitch), turn, climb, turn + kept[1], climb + kept[2], kept[5], kept[6], len(a_[13]), a_[5], a_[8]))
    print("   each (climb: nearest it comes, that way alone)\n   " + "\n   ".join(out), flush=True)
ahead._look = look
for n in range(int(t1 * 60)):
    w.step()
