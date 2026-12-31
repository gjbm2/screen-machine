"""Can the wall rule be seen? Lone mantas cruising calmly in the coming room, nobody in the way. Every time the rule acts: how near the wall its skin was when it began, for how long,
the hardest it then turned and leaned, and how suddenly its turning changed (over a third of a second), beside the same of all the cruising. And every time it turns away from a
wall whether by the rule or by its own way: how near its skin came. Usage: wallturn.py [seconds] [n] [seed]     MANTA=file: another version of bigtank_manta_swim.py"""
import os, sys, numpy as np
if os.environ.get("MANTA"):
    import importlib.util, aquarium.tools as _t
    _s = importlib.util.spec_from_file_location("aquarium.tools.bigtank_manta_swim", os.environ["MANTA"]); _m = importlib.util.module_from_spec(_s); sys.modules[_s.name] = _m; _s.loader.exec_module(_m); _t.bigtank_manta_swim = _m
from aquarium.service.world.bigtank import _on_ring
from aquarium.tools import bigtank_manta_swim as MS, bigtank_tank
T, n, seed = float(sys.argv[1]) if len(sys.argv) > 1 else 240, int(sys.argv[2]) if len(sys.argv) > 2 else 12, int(sys.argv[3]) if len(sys.argv) > 3 else 3
tank = {"floor": bigtank_tank.panes()[1], "surface": 3.35, "glass": [-6, 6]}; rng = np.random.default_rng([seed, 7]); ms = []
for j in range(n):
    sense, span = (1, -1)[j % 2], (3.0, 2.4)[j // 2 % 2]; pos, yaw = _on_ring(MS.LAPS, 1.0, 2 * np.pi * (j * .618 % 1), sense, float(rng.uniform(0, 1)))
    m = MS.SwimManta(pos, yaw, span, sense, pos[1], .78 if span == 3 else .70, "reef"); m.room = (-11.75, 11.75, -22.5); ms.append(m)
w = MS.Water(ms, tank, seed); x0, x1, back = ms[0].room; N = int(T * 60); D = np.zeros((N, n, 5))
for i in range(N):
    for m in ms: m.step(1 / 60)
    w.step(1 / 60)
    for j, m in enumerate(ms):
        if i % 6 == 0: H = m.hull()[:, :3]; gap = min(-H[:, 2].max(), H[:, 2].min() - back, H[:, 0].min() - x0, x1 - H[:, 0].max())
        else: gap = D[i - 1, j, 0]
        D[i, j] = gap, m.walled, m.w, np.degrees(abs(m.bank)), m.want[0]
D = D[600:]; k = 20; acc = np.abs(D[k:, :, 2] - D[:-k, :, 2]) / (k / 60); on = D[:, :, 1] > .02
rows = []
for j in range(n):
    e = np.flatnonzero(np.diff(np.r_[0, on[:, j].astype(int), 0])); 
    for a, b in e.reshape(-1, 2):
        c = min(b + 60, len(D)); rows.append((D[a, j, 0], (b - a) / 60, np.abs(D[a:c, j, 2]).max(), D[a:c, j, 3].max(), acc[max(a - k, 0):c, j].max() if a < len(acc) else 0, D[a:c, j, 0].min()))
r = np.array(rows).reshape(-1, 6); q = lambda v: "median %.2f, 90 %% %.2f, most %.2f" % (np.median(v), np.percentile(v, 90), v.max())
print("%d mantas %.0f s: the rule acts %.1f %% of the time, %d times (%.1f in ten minutes a manta)" % (n, T, 100 * on.mean(), len(r), len(r) / n / (T - 10) * 600))
if len(r):
    for c, name in enumerate(("skin from the wall as it begins, m", "for, s", "turns at most, rad/s", "leans at most, degrees", "turning changes by, rad/s2", "skin from the wall at its nearest, m")): print("  %-38s %s" % (name, q(r[:, c])))
print("all of the cruise: turning changes by, rad/s2: 99 %% %.2f, 99.9 %% %.2f, most %.2f | turns 99 %% %.2f | leans 99 %% %.0f | skin nearest a wall, m: 1 %% %.2f, least %.2f" % (*np.percentile(acc, [99, 99.9]), acc.max(), np.percentile(np.abs(D[..., 2]), 99), np.percentile(D[..., 3], 99), np.percentile(D[..., 0], 1), D[..., 0].min()))
