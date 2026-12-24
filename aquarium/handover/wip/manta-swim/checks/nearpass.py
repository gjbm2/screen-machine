"""How two animals came near each other: who saw whom, and what each did about it.
Usage: nearpass.py seed a b from to [propel]     (a, b: numbers in the cast; seconds; SCENE env as in tankcheck)"""
import os, sys
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
from aquarium.service.world import bigtank
seed, a, b, t0, t1 = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), float(sys.argv[4]), float(sys.argv[5])
propel = sys.argv[6] if len(sys.argv) > 6 else "shark,manta"
w = bigtank.World(None, seed, propel=None if propel == "path" else propel, **({'scene': Path(os.environ['SCENE'])} if os.environ.get('SCENE') else {}))
A = w.animals
for i in range(int(t1 * 60)):
    w.step()
    if os.environ.get('WAY') and i % 60 == 0:                    # WAY=1: where the mantas are, each second (to choose a clip)
        print("%3d s" % (i / 60), " ".join("| %d %-5s x %+5.1f z %+5.1f head %+4.0f bank %+3.0f mind over %s" % (k, m.do, m.pos[0], m.pos[2], np.degrees(np.arctan2(np.sin(m.yaw), np.cos(m.yaw))),
              np.degrees(m.bank), getattr(getattr(m, "mind", None), "over", "-")) for k, m in enumerate(A) if w.kind[k]["make"] == "manta"), flush=True)
    if i < t0 * 60 or i > float(os.environ.get('UNTIL', t1)) * 60 or i % 30: continue
    H = [A[k].hull()[:, :3] for k in (a, b)]
    d, q = cKDTree(H[1]).query(H[0]); j = int(d.argmin())
    print("%.1f s skins %.2f m, at a %s b %s" % (i / 60, d[j], np.round(H[0][j], 1), np.round(H[1][q[j]], 1)))
    for k in (a, b):
        m = A[k]; e = m.ahead.kept[id(m)] if getattr(m, 'ahead', None) is not None else [0] * 7
        print("   %d %-6s at %s head %+4.0f u %.2f pitch %+3.0f bank %+3.0f w %+.2f | aside turn %+.2f climb %+.2f expects %.2f (if it did nothing %.2f) | half %s hardest %.2f rank %s" % (
            k, getattr(m, 'do', '-'), np.round(m.pos, 1), np.degrees(np.arctan2(np.sin(m.yaw), np.cos(m.yaw))), m.speed, np.degrees(m.pitch), np.degrees(m.bank), getattr(m, 'w', 0), e[1], e[2], e[5], e[6],
            np.round(getattr(m, 'half', (0, 0, 0)), 2), getattr(m, 'hardest', 0), getattr(m, 'rank', '-')), flush=True)
