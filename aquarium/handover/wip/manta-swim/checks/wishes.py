"""What becomes of a manta's wish for the glass in the whole tank, every 3 s. Usage: wishes.py seed seconds scene.json"""
import sys, numpy as np
from pathlib import Path
from aquarium.service.world import bigtank as B
from aquarium.service.tests.test_bigtank import VIEWS
w = B.World(None, int(sys.argv[1]), VIEWS, scene=Path(sys.argv[3]), propel="shark,trevally,turtle,manta"); ask = list(w.events)
for n in range(int(float(sys.argv[2]) * 60)):
    w.step()
    if n > 3600 and n % 60 == 0:
        w.next = {k: 1e9 for k in w.next}; ask = [e for e in ask if not w.event(e)]
    if n % 180: continue
    print("%3.0f" % w.t, " || ".join("%s %-9s near %d over %4.1f aim %+5.1f %5.1f | %+5.1f %+.1f %5.1f head %+4.0f bank %+3.0f way %+.2f steers %+.2f shun %+.1f wall %.1f" % (
        m.do, (m.plan[0][1] + " %.0f" % (m.plan[0][0] - w.t if m.plan[0][0] else 0)) if m.plan else "-", m.nearing, m.mind.over, *m.mind.aim, *m.pos, np.degrees(np.arctan2(np.sin(m.yaw), np.cos(m.yaw))), np.degrees(m.bank), m._way, m.steering[0], m.shun, m.walled) for m in w.animals if hasattr(m, "nearing")), flush=True)
