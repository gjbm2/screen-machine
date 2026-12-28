"""The left TV's plant meshes as specks, moved by the old rule (one plant, one motion) or the new (kelp.py frond_move), for judging motion only.
python splat.py --rule old|new --dir GLBDIR --out OUT.mp4 [--seconds 20 --fps 12 --width 640 --every 2 --t0 1234.5]"""
import argparse
import subprocess
import sys

import numpy as np

from aquarium.service.world import base, flow
from aquarium.tools import kelp_engine as E
from aquarium.tools.kelp_move_check import read_glb

ap = argparse.ArgumentParser()
ap.add_argument("--rule", required=True)
ap.add_argument("--dir", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--seconds", type=float, default=20)
ap.add_argument("--fps", type=float, default=12)
ap.add_argument("--width", type=int, default=640)
ap.add_argument("--every", type=int, default=2)
ap.add_argument("--t0", type=float, default=1234.5)
ap.add_argument("--screen", default="south-screen")
a = ap.parse_args()

sc = base.read("kelp")
col = sc["set"]["column"]
water = flow.Flow(sc["water"], 1)
e, d, c, hw, hh = E.windows()[a.screen]
cut = "S" if a.screen == "south-screen" else "N"
parts = []
for name in [f"SM_Kelp_NearBlades_{cut}{b}" for b in range(3)] + [f"SM_Kelp_NearStems_{cut}{b}" for b in range(3)] + ["SM_Kelp_Far"]:
    m = read_glb(f"{a.dir}/{name}.glb")
    sl = slice(None, None, a.every)
    P = m["POSITION"][sl]
    own = np.concatenate([m["TEXCOORD_2"], m["TEXCOORD_3"]], 1)[sl]
    S = m["TEXCOORD_1"][sl, 0]
    code = m["TEXCOORD_1"][sl, 1]
    CP = E.to_unreal(P) * 100
    keep = E.seen(CP / 100, 0.3, {a.screen: (e, d, c, hw, hh)})[a.screen]
    parts.append((CP[keep], own[keep], S[keep], code[keep], "Blades" in name))
    print(name, int(keep.sum()), file=sys.stderr)
CP = np.concatenate([p[0] for p in parts])
own = np.concatenate([p[1] for p in parts])
S = np.concatenate([p[2] for p in parts])
code = np.concatenate([p[3] for p in parts])
blade = np.concatenate([np.full(len(p[0]), p[4]) for p in parts])
tb = np.asarray(col["sway"], float)


def old(t):
    """The rule as it was (kelp_engine.move before 27 Dec): the water at the plant's top, a third of a second late, the blade later by its trail."""
    foot, top, at = own[:, 0], own[:, 1], own[:, 2:4]
    f = np.clip((CP[:, 2] / 100 - foot) / np.maximum(top - foot, 1e-3), 0, 1)
    g = np.interp(f, tb[:, 0], tb[:, 1])
    tops = E.from_unreal(np.stack([at[:, 0], at[:, 1], top], 1))
    when = t - 0.3 - 1.0 * S
    out = np.zeros((len(f), 3))
    m = np.zeros((len(f), 3))
    from aquarium.service.world import kelp as K
    m = K.carried(water.F, tops, when)
    out = E.to_unreal(m * [1.0, 0.0, 1.0]) * 100 * g[:, None]
    return np.where((own[:, 0] < 50)[:, None], out, 0.0)


def new(t):
    out = E.move(water, sc, CP, own[:, 0], own[:, 1], own[:, 2:4], S, t, code)
    return np.where((own[:, 0] < 50)[:, None], out, 0.0)


W = a.width
H = int(round(W * hh / hw))
yy = np.linspace(0, 1, H)[:, None, None]
bg = (np.array([0.05, 0.22, 0.30]) * (1 - yy) + np.array([0.30, 0.62, 0.66]) * yy)[::-1] * np.ones((1, W, 1))
gold = np.array([0.42, 0.30, 0.08])
ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(a.fps), "-i", "-",
                       "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", a.out], stdin=subprocess.PIPE)
rule = old if a.rule == "old" else new
for i in range(int(a.seconds * a.fps)):
    t = a.t0 + i / a.fps
    U = (CP + rule(t)) / 100
    tt = d / np.maximum(U[:, 0] - e[0], 1e-3)
    y, z = e[1] + (U[:, 1] - e[1]) * tt, e[2] + (U[:, 2] - e[2]) * tt
    u = ((y - (c[0] - hw)) / (2 * hw) * W).astype(int)
    v = ((1 - (z - (c[1] - hh)) / (2 * hh)) * H).astype(int)
    ok = (u >= 0) & (u < W) & (v >= 0) & (v < H) & (U[:, 0] > 0)
    dist = U[ok, 0] - e[0]
    wgt = np.where(blade[ok], 0.10, 0.35) * a.every * np.minimum(1.0, (2.5 / dist) ** 2) ** 0 * np.exp(-dist / 14.0) * (6.0 / np.maximum(dist, 1.0)) ** 2 * 0.25
    D = np.zeros((H, W))
    np.add.at(D, (v[ok], u[ok]), wgt)
    k = 1 - np.exp(-D)[..., None]
    img = bg * (1 - k) + gold * k * (0.35 + 0.65 * np.exp(-D / 3)[..., None])
    ff.stdin.write((np.clip(img, 0, 1) * 255).astype(np.uint8).tobytes())
    if i % 24 == 0:
        print(i, file=sys.stderr, flush=True)
ff.stdin.close()
ff.wait()
