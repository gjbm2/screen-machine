"""moments.py FOLDER SEED T1,T2,... "var;var" keys: the world copied 2 s before each moment and run on for 4 s under each variant ("as", or row keys of the
trevally set from there on, e.g. berth.dart=0.2): nearest any trevally comes to a big animal, pairs, and starts made"""
import os, sys, json, numpy as np
from scipy.spatial import cKDTree
from load import load, scene, VIEWS
load(sys.argv[1]); from aquarium.service.world import bigtank as B
seed, Ts, hows = int(sys.argv[2]), sorted(float(x) for x in sys.argv[3].split(",")), sys.argv[4].split("+"); w = B.World(None, seed, VIEWS, scene=scene(sys.argv[5:]))
def go(w, how):
    s = [s for _, s in w.schools if s.row["name"] == "trevally"][0]
    if how != "as":
        for kv in how.split(","):
            k, v = kv.split("="); k = k.split("."); o = s.row
            for q in k[:-1]: o = o[q]
            o[k[-1]] = json.loads(v)
    near, who, pair, turn = 9., None, 9., 0.
    for n in range(int(60 * float(os.environ.get("RUN", 4)))):
        w.step(); turn = max(turn, float(np.abs(s.turn).max()))
        if n % 4 == 0:
            a, b = s.ends(); pts = np.concatenate([a, s.pos, b])
            for an, k in zip(w.animals, w.kind):
                z = np.linalg.norm(pts - an.pos, axis=1) < .7 * an.span + 1
                if z.any():
                    d = cKDTree(an.hull()[:, :3]).query(pts[z])[0]
                    if d.min() < near: near, who = float(d.min()), (k["name"], int(np.nonzero(z)[0][d.argmin()] % s.n), round(w.t, 1))
        if n % 6 == 0 and os.environ.get("TRACE"):
            i = int(os.environ["TRACE"]); q = np.stack([s.ends()[0][i], s.pos[i], s.ends()[1][i]]); ds = [(float(cKDTree(an.hull()[:, :3]).query(q)[0].min()), k["name"], an) for an, k in zip(w.animals, w.kind)]; m = min(ds, key=lambda x: x[0]); T_ = cKDTree(m[2].hull()[:, :3]).query(q); h = int(T_[1][T_[0].argmin()])
            print(f"     t {w.t:.1f} skin {m[0]:.2f} (sees {s.water[i]:.2f}) its way {np.round(s.its_way[i], 1)} out {np.round(s.out_of_it[i], 1)} | dart {s.dart[i]:.2f} alarm {s.alarm[i]:.1f} | heading {np.degrees(s.yaw[i]):4.0f} wants {np.degrees((s.want_yaw[i] - s.yaw[i] + np.pi) % (2 * np.pi) - np.pi):+4.0f} turn {np.degrees(s.turn[i]):4.0f}/s bend {s.bend[i]:+.1f} | pitch {np.degrees(s.pitch[i]):3.0f} wants up {.9 * (s.want_depth[i] - s.pos[i, 1]):+.2f} | v {s.speed[i]:.2f} wants {s.want_speed[i]:.2f} | animal goes {np.round(-m[2].A[:, 2] * m[2].speed, 1)} at {np.round(s.pos[i], 1)}", flush=True)
        if n % 6 == 0:
            e = s.along(9); D = np.linalg.norm(s.pos[:, None] - s.pos[None], axis=-1); i, j = np.nonzero(np.triu((D < .8) & (D > 0)))
            if len(i): pair = min(pair, float(np.linalg.norm(e[i][:, :, None] - e[j][:, None], axis=-1).min()))
    return f"nearest {100 * near:5.1f} cm {who}, pair {100 * pair:4.1f} cm, starts {getattr(s, 'darts', 0)}, fastest turn {np.degrees(turn):.0f}/s"
for T in Ts:
    while w.t < T - 2: w.step()
    for how in hows:                                               # (a fork, not a copy: some of the world's records go by an object's own identity)
        k = os.fork()
        if k == 0:
            print(f"seed {seed} t {T} {how:42} {go(w, how)}", flush=True); os._exit(0)
        os.waitpid(k, 0)
