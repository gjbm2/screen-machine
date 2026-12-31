"""form.py MINUTES SEEDS common -- variant / variant: the school's form. Calm = under 5% of the schooling fish startled during the last 4 s.
Pilots are left out of the form (they swim with the big animals), but counted for touches."""
from collections import deque
import sys, os, importlib.util, numpy as np
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here); import mk
path = here + "/" + os.environ.get("MOD", "new/bigtank_school.py")
spec = importlib.util.spec_from_file_location("aquarium.service.world.bigtank_school", path); mod = importlib.util.module_from_spec(spec); sys.modules[spec.name] = mod; spec.loader.exec_module(mod)
import aquarium.service.world as pkg; pkg.bigtank_school = mod
import aquarium.tools as tk
sp = importlib.util.spec_from_file_location('aquarium.tools.bigtank_jack_swim', here + '/new/bigtank_jack_swim.py'); js = importlib.util.module_from_spec(sp); sys.modules[sp.name] = js; sp.loader.exec_module(js); tk.bigtank_jack_swim = js
from aquarium.service.world import bigtank as B
a = sys.argv[1:]; minutes, seeds = float(a[0]), [int(x) for x in a[1].split(',')]; k = a.index("--"); common = a[2:k]
def groups(D, link):
    n = len(D); lab = -np.ones(n, int); g = 0
    for i in range(n):
        if lab[i] < 0:
            q = [i]; lab[i] = g
            while q:
                x = q.pop()
                for y in np.nonzero((D[x] < link) & (lab < 0))[0]: lab[y] = g; q.append(y)
            g += 1
    return lab
med = lambda v: float(np.median(v)) if len(v) else float('nan')
for var, seed in [(v, q) for v in " ".join(a[k + 1:]).split("/") for q in seeds]:
    w = B.World(None, seed, None, scene=mk.scene(common + var.split())); s = w.schools[0][1]; L = s.len.mean(); q = ~s.pilot; quiet = 0
    R = {c: {m: [] for m in ("pol", "nn", "one", "long", "wide", "high", "n20", "amp", "hz", "speed")} for c in ("calm", "all")}
    near, b3, bw, tot, split, spells, calmed = 9., 0, 0, 0, None, [], 0; ev, held, past = [], {}, deque(maxlen=7)
    for n in range(int(minutes * 3600)):
        w.step()
        if n < 20 * 60: continue
        if n % 10 == 0:
            D = np.linalg.norm(s.pos[:, None] - s.pos[None], axis=-1); np.fill_diagonal(D, 9e9); i, j = np.nonzero(np.triu(D < 1.4 * s.len.max())); e = s.along(9); tot += 1
            past.append((s.pos.copy(), s.fwd().copy(), s.alarm.copy(), s.speed.copy()))
            if len(i):
                dd = np.linalg.norm(e[i][:, :, None] - e[j][:, None], axis=-1).min((1, 2)); d = dd.min(); near = min(near, d); b3 += d < .03; bw += d < s.wide_m.mean()
                for x in np.nonzero(dd < .045)[0]:
                    pr = (int(i[x]), int(j[x]))
                    if n - held.get(pr, -999) > 60:
                        P, F, A, V = past[0]; P1, F1, A1, V1 = past[-1]; u, v = pr; r = P1[v] - P1[u]; r = r / np.linalg.norm(r); K = s._K
                        wall = max(1 - (P1[u, 0] - K[13]) / K[12], 1 - (K[14] - P1[u, 0]) / K[12], 1 - (P1[u, 2] - K[15]) / K[12], 1 - (K[16] - P1[u, 2]) / K[12], 1 - (P1[u, 1] - K[17]) / (.6 * K[12]), 1 - (K[18] - P1[u, 1]) / (.6 * K[12]))
                        ang = lambda F: np.degrees(np.arccos(np.clip(F[u] @ F[v], -1, 1)))
                        ev.append((bool(s.pilot[[u, v]].any()), max(A[[u, v]].max(), A1[[u, v]].max()) > .15, wall > .2, ang(F), ang(F1), abs(F1[u] @ r), abs(r[1]), abs(V1[u] - V1[v]), V1[[u, v]].min(), np.linalg.norm(P[u] - P[v])))
                    held[pr] = n
        if n % 30: continue
        quiet = quiet + .5 if (s.alarm[q] > .3).mean() < .05 else 0
        p, f = s.pos[q], s.fwd()[q]; Dq = np.linalg.norm(p[:, None] - p[None], axis=-1); np.fill_diagonal(Dq, 9e9)
        lab = groups(Dq, 2.5 * L); big = lab == np.bincount(lab).argmax(); one = big.mean()
        if one < .8 and split is None: split = n
        if one > .9 and split is not None: spells.append((n - split) / 60); split = None
        g, h = p[big], f[big]; m = h.mean(0); pol = np.linalg.norm(m); u = m * (1, 0, 1); u /= max(np.linalg.norm(u), 1e-9); v = np.array([u[2], 0, -u[0]]); span = lambda ax: float(np.ptp(np.percentile(g @ ax, [5, 95])))
        calmed += quiet >= 4
        for c in ("calm", "all") if quiet >= 4 else ("all",):
            for name, val in zip(R[c], (pol, med(Dq.min(1) / s.len[q]), one, span(u), span(v), span(np.array([0, 1., 0])), ((f * f[Dq.argmin(1)]).sum(1) > .94).mean(), np.mean(np.broadcast_to(s.amp, s.n)[q]), 0, s.speed[q].mean())): R[c][name].append(val)
    print(f"{var.strip() or 'as is'} | seed {seed}: calm {200 * calmed * 15 / max(tot * 10 / 1, 1):.0f}%; apart for {len(spells)} spells, middle {med(spells):.0f} s, longest {max(spells, default=0):.0f} s{'' if split is None else ', apart at the end for %.0f s' % ((n - split) / 60)}; nearest {near:.3f}, under 3 cm {100 * b3 / tot:.2f}%, touching {100 * bw / tot:.2f}%")
    for c in R: r = R[c]; print(f"    {c:4s} polarisation {med(r['pol']):.2f} (a tenth under {np.percentile(r['pol'], 10) if r['pol'] else 0:.2f}), nearest {med(r['nn']):.2f} lengths, in one body {100 * np.mean(r['one'] or [0]):.0f}%, long {med(r['long']):.1f} wide {med(r['wide']):.1f} high {med(r['high']):.1f} m, like its neighbour {100 * np.mean(r['n20'] or [0]):.0f}%, amp {med(r['amp']):.2f}, {med(r['speed']):.2f} m/s", flush=True)
    E = np.array(ev, float).reshape(-1, 10); pil, al, wl = E[:, 0] > 0, E[:, 1] > 0, E[:, 2] > 0; o = ~pil & ~al
    print(f"    touches begun (under 4.5 cm) {len(E)}: with a pilot {pil.sum()}, startled {(al & ~pil).sum()}, calm at a wall {(o & wl).sum()}, calm in open water {(o & ~wl).sum()}; the calm ones: angle a second before {med(E[o, 3]):.0f}, now {med(E[o, 4]):.0f}, over 35 deg {100 * (E[o, 4] > 35).mean() if o.any() else 0:.0f}%, ahead/behind {100 * (E[o, 5] > .8).mean() if o.any() else 0:.0f}%, above/below {100 * (E[o, 6] > .7).mean() if o.any() else 0:.0f}%, speed differs {med(E[o, 7]):.2f}, slower one {med(E[o, 8]):.2f}, apart a second before {med(E[o, 9]):.2f}", flush=True)
