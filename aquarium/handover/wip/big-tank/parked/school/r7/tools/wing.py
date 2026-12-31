"""wing.py FOLDER SEEDS MINUTES keys: each pass of a fish within 9 cm of a big animal: its last 1.5 s, what it felt, chose and did"""
import sys, numpy as np
from collections import deque
from scipy.spatial import cKDTree
from load import load, scene, VIEWS
load(sys.argv[1]); from aquarium.service.world import bigtank as B
P = scene(sys.argv[4:]); dg = lambda a: np.degrees((a + np.pi) % (2 * np.pi) - np.pi)
for seed in [int(x) for x in sys.argv[2].split(",")]:
    w = B.World(None, seed, VIEWS, scene=P); past = {s.row["name"]: deque(maxlen=12) for _, s in w.schools}; last = {}; close = {}
    for n in range(int(float(sys.argv[3]) * 3600)):
        w.step()
        if n % 6: continue
        for _, s in w.schools:
            nm = s.row["name"]; a, b = s.ends(); pts = np.concatenate([a, s.pos, b]); near = {}
            for k, an in enumerate(w.animals):
                z = np.linalg.norm(pts - an.pos, axis=1) < .7 * an.span + 1
                if z.any():
                    T = cKDTree(an.hull()[:, :3]); d, h = T.query(pts[z]); 
                    for q, e, hh in zip(np.nonzero(z)[0], d, h):
                        i = q % s.n
                        if e < near.get(i, (9,))[0]: near[i] = (float(e), k, int(q // s.n), int(hh))
            past[nm].append(dict(near=near, water=s.water.copy(), drift=s.its_way.copy(), out=s.out_of_it.copy(), av=s.avoid.copy(), al=s.alarm.copy(), wish=s.wish[0].copy(), wd=s.wish[1].copy(), go=s.want_yaw.copy(), gd=s.want_depth.copy(), gv=s.want_speed.copy(), yaw=s.yaw.copy(), pitch=s.pitch.copy(), turn=s.turn.copy(), v=s.speed.copy(), p=s.pos.copy(), pilot=s.host.copy()))
            for i, v in near.items():
                if v[0] < .09 and n - last.get((nm, i), -999) > 60:
                    last[nm, i] = n; an = w.animals[v[1]]; print(f"-- seed {seed} t {w.t:.1f} {nm} {i} {'pilot of %d' % s.host[i] if s.host[i] >= 0 else ''}: {100*v[0]:.1f} cm from animal {v[1]} {w.kind[v[1]]['name']} {an.do}, by its {'nose mid tail'.split()[v[2]]}, its place {v[3]}")
                    for c, q in list(enumerate(past[nm]))[::1]:
                        e = q["near"].get(i, (9., -1, 0, 0)); D = np.linalg.norm(q["p"] - q["p"][i], axis=1)
                        print(f"   -{(len(past[nm]) - 1 - c) * .1:.1f} s true {e[0]:.2f} (a{e[1]} {'nmt'[e[2]]}) sees {q['water'][i]:.2f}, skin moves {np.round(q['drift'][i], 1)}, way out {np.round(q['out'][i], 1)} | push {np.round(q['av'][i], 1)} al {q['al'][i]:.1f} | wish {dg(q['wish'][i] - q['yaw'][i]):4.0f} up {q['wd'][i] - q['p'][i, 1]:5.2f}, goes {dg(q['go'][i] - q['yaw'][i]):4.0f} up {q['gd'][i] - q['p'][i, 1]:5.2f} v {q['v'][i]:.2f}->{q['gv'][i]:.2f}; heading {dg(q['yaw'][i]):4.0f} pitch {np.degrees(q['pitch'][i]):3.0f} turns {np.degrees(q['turn'][i]):4.0f}/s; kin within .5 m {int((D < .5).sum() - 1)}", flush=True)
