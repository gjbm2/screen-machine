"""The sizes the look ahead gives every animal, and the gap now between one animal and each of the others by those sizes and by their real outlines.
Usage: sizes.py seed animal at scene.json"""
import sys, numpy as np
from pathlib import Path
from scipy.spatial import cKDTree
from aquarium.service.world import bigtank as B
from aquarium.tools import bigtank_ahead as A_
seed, k, at = int(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3])
w = B.World(None, seed, scene=Path(sys.argv[4]), propel="shark,trevally,turtle,manta")
for n in range(int(at * 60)):
    w.step()
me = w.animals[k]; ms = A_._sizes(tuple(map(float, me.half)), me.pitch, me.bank); hm = me.hull()[:, :3]
for j, o in enumerate(w.animals):
    s = A_._sizes(tuple(map(float, o.half)), o.pitch, o.bank); d = o.pos - me.pos; far = float(np.linalg.norm(d)); u = d / max(far, 1e-9)
    t = np.empty((A_.TRACK, 4)); A_._track(tuple(map(float, me.pos)), float(me.yaw), float(me.pitch), float(me.w), float(me.speed), 0.0, 0.0, float(me.lag), 8.0, t)
    gap = far - A_._reach(ms, float(me.yaw), *u) - A_._reach(s, float(o.yaw), *(-u)) if j != k else 0
    real = float(cKDTree(o.hull()[:, :3]).query(hm)[0].min()) if j != k else 0
    print("%-2d %-12s at %+5.1f %+5.1f %+5.1f yaw %+4.0f half %s sizes %s | gap by sizes %+.2f, real %.2f | rank %.1f lag %.1f hardest %s steering %s" % (j, type(o).__name__, *o.pos, np.degrees(o.yaw), np.round(o.half, 2).tolist(), np.round(s, 2).tolist(), gap, real, o.rank, getattr(o, "lag", 0), getattr(o, "hardest", "-"), np.round(getattr(o, "steering", (0, 0)), 2).tolist()))
print("SPARE", getattr(__import__("aquarium.tools.bigtank_manta_swim", fromlist=["x"]), "SPARE"), "WATER", A_.WATER, "UNSURE", A_.UNSURE, "TRACK", A_.TRACK, "STEP", A_.STEP)
