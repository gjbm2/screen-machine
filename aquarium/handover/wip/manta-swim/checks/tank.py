"""Old motion or new, same seed: what each manta does in the tank and what it is being asked. Usage: tank.py minutes [body]"""
import sys, time
import numpy as np
from aquarium.service.world import bigtank
from aquarium.tools import bigtank_behave as B
mins, propel = float(sys.argv[1]), (sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] != "path" else None)
w = bigtank.World(None, 3, propel=propel)
ma = [a for a, s in zip(w.animals, w.kind) if s["make"] == "manta"]
n = int(mins * 3600); log = np.zeros((n, len(ma), 12)); cost = []; did = [[] for _ in ma]
water = next((x for x in w.waters if hasattr(x, "wings")), None)
for i in range(n):
    c = time.process_time(); w.step(); cost.append(time.process_time() - c)
    for j, m in enumerate(ma):
        head, climb, roll, glide, loop = m.think() if False else (0, 0, 0, 0, 0)
        low = m.hull()[:, 1].min() if i % 30 == 0 else np.nan
        log[i, j] = (m.speed, np.degrees(m.pitch), m.pos[1], m.level, np.degrees(m.bank), np.degrees(m.w), m.pos[2], m.pos[0], m.held, m.hull()[:, 2].max() if i % 30 == 0 else np.nan, low,
                     water.pressed if water else 0.0)
        if not did[j] or did[j][-1][1] != m.do:
            did[j].append((round(i / 60, 1), m.do))
cost = np.array(cost) * 1e3
print(propel or "path", "- a step of the whole world: median %.2f ms, 95%% %.2f, worst %.2f" % (np.median(cost), np.percentile(cost, 95), cost.max()))
for j, m in enumerate(ma):
    L = log[600:, j]
    print("manta %d (%.1f m across): speed %.2f (%.2f to %.2f) | pitch %+.1f (%.0f to %.0f) | bank %.0f to %.0f, over 40 deg %.1f%% of the time | height %.2f to %.2f, mean off its level %.2f | turn rate sd %.1f, most %.1f deg/s | glides %.0f%% | nearest the glass any part came %.2f m (centre %.2f) | lowest part %.2f | hardest a wall pressed %.0f N"
          % (j, m.span, L[:, 0].mean(), L[:, 0].min(), L[:, 0].max(), L[:, 1].mean(), L[:, 1].min(), L[:, 1].max(), L[:, 4].min(), L[:, 4].max(), 100 * (np.abs(L[:, 4]) > 40).mean(),
             L[:, 2].min(), L[:, 2].max(), np.abs(L[:, 2] - L[:, 3]).mean(), L[:, 5].std(), np.abs(L[:, 5]).max(), 100 * (L[:, 8] > .5).mean(), -np.nanmax(L[:, 9]), -L[:, 6].max(), np.nanmin(L[:, 10]), L[:, 11].max()))
    print("   did:", " ".join("%s@%.0f" % (d, t) for t, d in did[j][:24]))
    if water and j == 0:
        hard = log[:, 0, 11]; print("   walls (all mantas): pressed over 500 N in %.1f%% of steps; the hardest at %.0f s; floor %.2f surface %.2f" % (100 * (hard > 500).mean(), hard.argmax() / 60, water.floor, water.top))
print("history:", str(w.history)[:600])
