"""replay.py FOLDER SEED T FISH "variants" keys: one recorded pass of a trevally at a big animal, run again from its seed; from 2 s before on, that one
fish's wished speed is changed and nothing else. as: as it was; keeps: never less than the speed it had 2 s before; burst: its full burst"""
import sys, numpy as np
from scipy.spatial import cKDTree
from load import load, scene, VIEWS
load(sys.argv[1]); from aquarium.service.world import bigtank as B
seed, T, i = int(sys.argv[2]), float(sys.argv[3]), int(sys.argv[4]); P = scene(sys.argv[6:])
print("##", *sys.argv[1:6])
for how in sys.argv[5].split(","):
    w = B.World(None, seed, VIEWS, scene=P); s = [s for _, s in w.schools if s.row["name"] == "trevally"][0]; look = s.look_ahead; v0 = [None]
    def ahead(part):
        look(part)
        if w.t >= T - 2 and how != "as":
            if v0[0] is None: v0[0] = float(s.speed[i])
            s.want_speed[i] = max(s.want_speed[i], v0[0]) if how == "keeps" else s.cruise[i] * s.row["burst"]
    s.look_ahead = ahead; rows = []; near = 9.
    for n in range(int((T + 1.0) * 60)):
        w.step()
        if w.t < T - 2: continue
        a, b = s.ends(); pts = np.stack([a[i], s.pos[i], b[i]]); d = min(((float(cKDTree(an.hull()[:, :3]).query(pts)[0].min()), k["name"]) for an, k in zip(w.animals, w.kind)))
        near = min(near, d[0]); rows.append((w.t - T, d[0], s.speed[i], s.want_speed[i], np.degrees(s.body.turn[i]), np.degrees(s.turn[i]), s.bend[i], np.degrees((s.want_yaw[i] - s.yaw[i] + np.pi) % (2 * np.pi) - np.pi), np.degrees(s.pitch[i]), s.alarm[i], np.degrees(s.yaw[i])))
    r = np.array(rows); turned = np.degrees(np.unwrap(np.radians(r[:, 10])))
    print(f"{how}: nearest {100 * near:.1f} cm ({d[1]}); speed from {r[0, 2]:.2f} to {r[:120, 2].min():.2f} at the slowest; turned {np.ptp(turned[:120]):.0f} degrees in the 2 s; asked turn {np.abs(r[:120, 4]).mean():.0f}/s in the mean, achieved {np.abs(r[:120, 5]).mean():.0f}/s")
    for q in r[::12]: print("   %+.1f s  to skin %.2f m  speed %.2f (wants %.2f)  turn asked %4.0f, achieved %4.0f deg/s  bend %+.2f  heading off by %4.0f  pitch %3.0f  alarm %.1f" % tuple(q[:10]), flush=True)
