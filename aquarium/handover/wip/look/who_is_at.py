"""Which colonies stand at a point of the straight-on picture (fractions from the top left), nearest the glass first.

    SM_DEPLOYMENT=<id> PYTHONPATH=. ~/.venvs/sm-aquarium/bin/python aquarium/handover/wip/look/who_is_at.py .815,.77 [more points]

It tests a sphere round each colony (from the file's own bounds), so it lists candidates: look at the first few.
"""
import functools
import json
import struct
import sys

import numpy as np

from aquarium.tools.common import assets, workspace
from aquarium.tools.unreal_run import default_view


@functools.cache
def bounds(asset):
    """Middle (above the root) and radius of a GLB, from its header alone."""
    with open(assets() / asset, "rb") as f:
        f.read(12)
        n, _ = struct.unpack("<II", f.read(8))
        g = json.loads(f.read(n))
    box = [g["accessors"][p["attributes"]["POSITION"]] for m in g["meshes"] for p in m["primitives"]]
    lo, hi = np.min([b["min"] for b in box], 0), np.max([b["max"] for b in box], 0)
    return (lo + hi) / 2, float(np.linalg.norm(hi - lo) / 2)


v = {k: np.array(p, float) for k, p in default_view().items()}
objects = json.loads((workspace() / "scene" / "reef.json").read_text())["objects"]
for point in sys.argv[1:]:
    x, y = map(float, point.split(","))
    d = v["ul"] + x * (v["lr"] - v["ll"]) + y * (v["ll"] - v["ul"]) - v["eye"]
    d /= np.linalg.norm(d)
    hits = []
    for o in objects:
        if o["role"] in ("rock", "sand"):
            continue
        X, Y, Z = o["unreal"]["location_cm"]
        at, s = np.array([Y, Z, -X]) / 100, o["unreal"]["scale"]                # docs/AQUARIUM.md: X = -z, Y = x, Z = y
        mid, r = bounds(o["asset"])
        r *= s
        c = at + np.array([0, mid[1] * s, 0]) - v["eye"]
        along = float(c @ d)
        off = float(np.linalg.norm(c - along * d))
        if along > 0 and off < r:
            hits.append((along, o["asset"], o["role"], [round(float(q), 2) for q in at], s, r, off / r))
    print(point)
    for h in sorted(hits)[:8]:
        print("   %.2f m from the eye  %-28s role %-7s at %s  scale %.2f  radius %.2f m  off-centre %.2f" % h)
