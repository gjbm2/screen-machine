"""var.py which minutes seed common-args -- variant args / variant args ... : several row settings in one process; contacts explained"""
import sys, os, importlib.util, numpy as np
from collections import Counter, deque
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here); import mk
path = here + "/new/bigtank_school.py"
spec = importlib.util.spec_from_file_location("aquarium.service.world.bigtank_school", path); mod = importlib.util.module_from_spec(spec); sys.modules[spec.name] = mod; spec.loader.exec_module(mod)
import aquarium.service.world as pkg; pkg.bigtank_school = mod
import aquarium.tools as tk; sp = importlib.util.spec_from_file_location('aquarium.tools.bigtank_jack_swim', '/tmp/claude-1000/s/509632751876/scratchpad/school/r4/new/bigtank_jack_swim.py'); js = importlib.util.module_from_spec(sp); sys.modules[sp.name] = js; sp.loader.exec_module(js); tk.bigtank_jack_swim = js
from aquarium.service.world import bigtank as B
a = sys.argv[1:]; minutes, seeds = float(a[0]), [int(x) for x in a[1].split(',')]; k = a.index("--"); common = a[2:k]
for var, seed in [(v, q) for v in " ".join(a[k + 1:]).split("/") for q in seeds]:
    w = B.World(None, seed, None, scene=mk.scene(common + var.split())); s = w.schools[0][1]
    OUTSIDE, GL = 0.0, -9.0
    b3, bw, tot, pol, n20, hur, pit, ev, held, past, near = 0, 0, 0, [], [], [], [], [], {}, deque(maxlen=7), 9.0
    wd = s.row.get("body", (.12,))[0] * s.len.mean()
    ROOM = os.environ.get('ROOMTEST')
    for n in range(int(minutes * 3600)):
        if ROOM: s.room = (-16.0, 16.0, -19.0) if n < 40 * 60 else (-7.0, 7.0, -9.0)
        w.step()
        if ROOM and n < 40 * 60: continue
        if ROOM and n >= 80 * 60: OUTSIDE = max(OUTSIDE, float(np.maximum(np.maximum(np.abs(s.pos[:, 0]) - 7, -9 - s.pos[:, 2]), 0).max()))
        GL = max(GL, float((s.pos[:, 2] + s.fore * s.fwd()[:, 2]).max()), float((s.pos[:, 2] - s.aft * s.fwd()[:, 2]).max()))
        if n % 10 or n < 60: continue
        f = s.fwd(); D = np.linalg.norm(s.pos[:, None] - s.pos[None], axis=-1); np.fill_diagonal(D, 9e9)
        i, j = np.nonzero(np.triu(D < 1.4 * s.len.max())); e = s.along(9); past.append((s.pos.copy(), f.copy(), s.hurry.copy(), s.turn.copy()))
        tot += 1; pol.append(np.linalg.norm(f.mean(0))); q = D.argmin(1); n20.append(((f * f[q]).sum(1) > .94).mean()); hur.append((s.hurry > .3).mean()); pit.append((np.abs(s.pitch) > .35).mean())
        if len(i):
            d = np.linalg.norm(e[i][:, :, None] - e[j][:, None], axis=-1).min((1, 2)); near = min(near, d.min()); b3 += d.min() < .03; bw += d.min() < wd
            for x in np.nonzero(d < .05)[0]:
                pr = (int(i[x]), int(j[x]))
                if n - held.get(pr, -999) > 60:
                    P, F, H, T = past[0]; o = past[-1]
                    ev.append((round(w.t, 1), pr, int(s.pilot[list(pr)].sum()), round(float(np.degrees(np.arccos(np.clip(f[pr[0]] @ f[pr[1]], -1, 1))))), round(float(np.degrees(np.arccos(np.clip(F[pr[0]] @ F[pr[1]], -1, 1))))),
                               round(float(np.linalg.norm(P[pr[0]] - P[pr[1]])), 2), [round(float(v), 1) for v in o[2][list(pr)]], [round(float(v), 1) for v in o[3][list(pr)]], [round(float(v), 2) for v in s.speed[list(pr)]], round(float(s.alarm[list(pr)].max()), 1)))
                held[pr] = n
    print(f"{var.strip() or 'as is':44s} seed {seed}: nearest {near:.3f}; under 3 cm {100*b3/tot:.2f}% of looks, skins touching {100*bw/tot:.2f}%; polarisation {np.mean(pol):.2f}, n20 {100*np.mean(n20):.0f}%; flicking {100*np.mean(hur):.1f}%, pitched {100*np.mean(pit):.1f}%; contacts begun {len(ev)}; outside {OUTSIDE:.2f} m, glass {GL:.3f}; {s.report()['stopped per fish-minute']['outline']}", flush=True)
    for x in ev[:0 if ROOM else 40]: print("     t, pair, pilots, angle now/1 s ago, apart 1 s ago, hurry, turn, speed, alarm:", x, flush=True)
