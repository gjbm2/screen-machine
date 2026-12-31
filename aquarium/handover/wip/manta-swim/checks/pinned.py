"""A manta at the glass, second by second: how it lies, what its wings' lift and the wall each push, what it asks. The world runs as parked/glass.py runs it
(the tank's test: on its own for a minute, then every event asked for once).
Usage: pinned.py seed manta from to [save=file at `from`] [load=file]      SCENE, PROPEL as env"""
import os, pickle, sys
from pathlib import Path
import numpy as np
from aquarium.service.world import bigtank as B
from aquarium.service.tests.test_bigtank import VIEWS
from aquarium.tools import bigtank_manta_swim as MS
seed, k, t0, t1 = int(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4])
opt = dict(a.split("=", 1) for a in sys.argv[5:])
got, walls = {}, MS._walls
def spy(X, R, xi, pr, mu, tip, per, felt, *a):
    out = a[-2]; before = out.copy(); walls(X, R, xi, pr, mu, tip, per, felt, *a)
    n = len(X); got["wing"] = before[: n * per].reshape(n, per, 3); got["wall"] = (out - before)[: n * per].reshape(n, per, 3); got["pr"] = pr[: n * per].reshape(n, per, 3).copy()
MS._walls = spy
if "load" in opt:
    w, ask, n0 = pickle.load(open(opt["load"], "rb"))
else:
    w = B.World(None, seed, VIEWS, scene=Path(os.environ.get("SCENE", "aquarium/handover/wip/manta-swim/runs/glass/scene.json")), propel=os.environ.get("PROPEL", "shark,trevally,manta"))
    ask, n0 = list(w.events), 0
ma = [i for i, s in enumerate(w.kind) if s["make"] == "manta"]; m = w.animals[ma[k]]
S = next(x for x in w.waters if hasattr(x, "wings")).motor.S
zero = lambda: {"wing": np.zeros(3), "wall": np.zeros(3), "L": 0.0, "R": 0.0, "most": 0.0}
acc, c = zero(), 0
print("  t   do     x     y     z  | nearest skin m | speed nose-in pitch bank deg | back to glass 1, belly -1 | wings' lift N towards the glass, left wing's, right wing's | wall N (most) | asks turn climb roll | turning  Hz size held walled stuck off rise")
for n in range(n0, int(t1 * 60)):
    if "save" in opt and n == int(t0 * 60):
        try: pickle.dump((w, ask, n), open(opt["save"], "wb"))
        except Exception as e: print("not saved:", repr(e)[:200])
    w.step()
    if n > 3600 and n % 60 == 0:
        w.next = {q: 1e9 for q in w.next}; was = list(ask); ask = [e for e in ask if not w.event(e)]
        for e in was:
            if e not in ask: print("       asked", e, flush=True)
    if n < t0 * 60: continue
    f, g = got["wing"][k], got["wall"][k]; side = got["pr"][k][:, 0]
    acc["wing"] += f.sum(0); acc["wall"] += g.sum(0); acc["L"] += f[side < 0, 2].sum(); acc["R"] += f[side >= 0, 2].sum(); acc["most"] = max(acc["most"], np.abs(g.sum(0)).max()); c += 1
    if n % 60 == 0:
        A = m.A
        print("%5.0f %-5s %+5.1f %5.2f %5.2f | %+.2f | %.2f %+4.0f %+4.0f %+4.0f | %+.2f | %+5.0f %+5.0f %+5.0f | %+5.0f (%4.0f) | %+.2f %+.2f %+.2f | %+.2f %.2f %.2f %.2f %.2f %.1f %.0f %+.2f" % (
            n / 60, m.do, *m.pos, m.hull()[:, 2].max(), m.speed, np.degrees(np.arcsin(np.clip(-A[2, 2], -1, 1))), np.degrees(m.pitch), np.degrees(m.bank), A[2, 1], acc["wing"][2] / c, acc["L"] / c, acc["R"] / c,
            acc["wall"][2] / c, acc["most"], m.want[0], m.want[2], m.want[3], m.w, S["hz"][k], S["size"][k], m.held, m.walled, m.stuck, m.off, m.rise), flush=True)
        acc, c = zero(), 0
