"""The mirror shader away from Unreal: its own text (tank_shell_mirror.hlsl), run on a colour and depth picture of the shell's stand-ins, beside the exact mirror
image of the same solids. Small: a second or two of processor.

    python -m aquarium.tools.tank_shell_mirror_check [--ruffle 0.045] [--out FILE.png]       # top: exact (flat water); bottom: the shader

The solids wear stripes 3 cm wide and a colour each, so that what comes from where can be seen. The mirror can only show what is in the picture; what is
meant to be right here is the outline, the place and the lack of steps and smears.
"""
from __future__ import annotations

import argparse
import json
import re
from dataclasses import replace
from pathlib import Path

import numpy as np

from aquarium.service.world import tank_shell as TS
from aquarium.tools import tank_shell_check as CK
from aquarium.tools import tank_shell_export as E
from aquarium.tools import tank_shell_motion as M
from aquarium.tools import shader_run

COLOURS = [(.9, .5, .3), (.4, .8, .4), (.8, .8, .3), (.4, .5, .9), (.9, .9, .9), (.9, .3, .6), (.3, .9, .9), (.7, .4, .9)]


class Solids:
    """The stand-ins, the back wall, the bed and the seams, in the shell's frame as drawn."""

    def __init__(self, s, dress=False):
        self.s, self.W, self.Dk = s, s.width / 2, s.depth / TS.K
        sq = np.array([1, 1, 1 / TS.K])
        self.things = [(k, np.array(c) * sq, np.array(r) * sq) for k, c, r, _ in M.standins(s)]
        if dress:                                                   # the river stones (their turn left out) and the pipe
            self.things = [("ball", np.array([c[0], TS.bed(s, c[2]) + c[1], c[2]]) * sq, np.array(r) * sq) for c, r, _, _ in E.STONES]
            self.things.append(("box", np.array([0.80 * s.width / 2 * s.flow, 0.60, -s.depth + 0.05]) * sq, np.array([0.011, 0.32, 0.011]) * sq))
        self.b0, self.b1 = s.substrate

    def cast(self, o, d):
        """First meeting of each ray: distance, colour. Rays run on past the ends and the surface (the caller folds them)."""
        n = len(o)
        best, col = np.full(n, 1e9), np.zeros((n, 3))

        def take(t, ok, c):
            nonlocal best, col
            hit = ok & (t > 1e-5) & (t < best)
            best = np.where(hit, t, best)
            col = np.where(hit[:, None], c, col)
        with np.errstate(all="ignore"):
            t = (-self.Dk - o[:, 2]) / d[:, 2]
            y = o[:, 1] + t * d[:, 1]
            take(t, d[:, 2] < 0, np.array([.35, .42, .5]) * (.4 + .6 * np.clip(y / self.s.height, 0, 1))[:, None])
            slope = (self.b1 - self.b0) / self.Dk
            t = (self.b0 - slope * o[:, 2] - o[:, 1]) / (d[:, 1] + slope * d[:, 2])
            p = o + t[:, None] * d
            take(t, t > 0, np.array([.8, .78, .7]) * (.8 + .2 * (np.floor(p[:, 0] / .03) % 2))[:, None])
            for (kind, c, r), colour in zip(self.things, COLOURS * 3):
                a, b = (o - c) / r, d / r
                if kind == "ball":
                    A, B, C = (b * b).sum(1), (a * b).sum(1), (a * a).sum(1) - 1
                    t = (-B - np.sqrt(B * B - A * C)) / A
                    nor = (a + t[:, None] * b)[:, 1]
                    ok = B * B > A * C
                else:
                    t0, t1 = (-1 - a) / b, (1 - a) / b
                    lo, hi = np.minimum(t0, t1), np.maximum(t0, t1)
                    t, ok = lo.max(1), lo.max(1) < hi.min(1)
                    nor = np.where(lo.argmax(1) == 1, 1.0, 0.0)
                p = o + t[:, None] * d
                take(t, ok, np.array(colour) * (.55 + .3 * nor + .15 * (np.floor(p[:, 0] / .03) % 2))[:, None])
        return best, col


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ruffle", type=float, default=0.0)
    ap.add_argument("--dress", action="store_true", help="the river stones and the pipe in place of the grey solids")
    ap.add_argument("--size", type=lambda v: tuple(int(x) for x in v.split("x")), default=(640, 360))
    ap.add_argument("--picture", type=Path, help="a still of the same solids from Unreal, for the colours: what this mirror would show in it (the exact image above it stays striped)")
    ap.add_argument("--out", type=Path, default=M.out_dir() / "mirror_check.png")
    a = ap.parse_args()
    pane = TS.panes()["south-screen"]
    s = TS.fit(replace(M.tanks("tank")[0]["south-screen"], ruffle=a.ruffle), pane)
    rec = E.record("tank-shell", "TankShell", {"south-screen": s})
    num = rec["screens"]["south-screen"]["params"]
    scene, W, H, lev = Solids(s, a.dress), s.width / 2, s.height, s.level
    eye = np.asarray(pane["eye"], float) - TS.place(pane)
    w, h = a.size
    X, Y = np.meshgrid((np.arange(w) + .5) / w * 2 * W - W, H - (np.arange(h) + .5) / h * H)
    q = np.stack([X, Y, 0 * X], -1).reshape(-1, 3)
    d = q - eye
    d /= np.linalg.norm(d, axis=1)[:, None]
    t, col = scene.cast(q, d)
    if a.picture:
        from PIL import Image
        col = np.asarray(Image.open(a.picture).convert("RGB").resize((w, h), Image.BOX), float) / 255
        col[: int(0.14 * h)] = col[int(0.14 * h)]                   # that still has its own mirror along the top: the wall goes on up behind it
        col = col.reshape(-1, 3) ** 2.2
    depth = ((eye[2] - (q + t[:, None] * d)[:, 2]) * 100).reshape(h, w)
    # where each line meets a mirror first
    with np.errstate(all="ignore"):
        te = np.where(d[:, 0] > 0, (W - q[:, 0]) / d[:, 0], (-W - q[:, 0]) / d[:, 0])
        lean = TS.DIP / scene.Dk                                    # the plane leans down to the back: tank_shell_export.py
        tw = np.where(d[:, 1] - lean * d[:, 2] > 0, (lev - q[:, 1]) / (d[:, 1] - lean * d[:, 2]), 1e9)
    tm = np.minimum(te, tw)
    on = (tm < t) & (tm > 0)
    kind = np.where(te < tw, 0.0, 1.0)
    pm, dm = (q + tm[:, None] * d)[on], d[on].copy()
    exact, o, r, live = np.zeros((on.sum(), 3)), pm.copy(), dm.copy(), np.arange(on.sum())
    r[kind[on] < .5, 0] *= -1
    r[kind[on] > .5, 1] *= -1
    for _ in range(4):                                              # fold at each further mirror
        t2, c2 = scene.cast(o + r * 1e-4, r)
        with np.errstate(all="ignore"):
            te = np.where(r[:, 0] > 0, (W - o[:, 0]) / r[:, 0], (-W - o[:, 0]) / r[:, 0])
            tw = np.where(r[:, 1] > 0, (lev - o[:, 1]) / r[:, 1], 1e9)
        te, tw = np.where(te < 1e-4, 1e9, te), np.where(tw < 1e-4, 1e9, tw)
        tb = np.minimum(te, tw)
        done = t2 <= tb
        exact[live[done]] = c2[done]
        side = te < tw
        o, r = o + tb[:, None] * r, r.copy()
        r[side, 0] *= -1
        r[~side, 1] *= -1
        o, r, live = o[~done], r[~done], live[~done]
        if not len(live):
            break
    # the shader
    ey, dist = eye[1], eye[2] * 100
    m = [0, ey / (H / 2) - 1, 0, 1, dist / (W * 100), 0, 0, 0, 0, dist / (H * 50), 0, 0, 0, 0, 0, 0]
    before = ("struct VIEWS { float4x4 TranslatedWorldToClip; float4 ScreenPositionScaleBias, BufferBilinearUVMinMax, ViewSizeAndInvSize; float3 TranslatedWorldCameraOrigin; };\n"
              f"static VIEWS ResolvedView = {{ float4x4({', '.join(str(float(v)) for v in m)}), float4(0.5, -0.5, 0.5, 0.5), float4({.5 / w}, {.5 / h}, {1 - .5 / w}, {1 - .5 / h}), float4({float(w)}, {float(h)}, {1 / w}, {1 / h}), float3(0.0, 0.0, 0.0) }};\n"
              "#define CalcSceneDepth(uv) DepthTex.Load(int3(int((uv).x * DepthTex.w), int((uv).y * DepthTex.h), 0)).x\n"
              "#define DecodeSceneColorForMaterialNode(uv) ColourTex.SampleLevel(ColourTexSampler, uv, 0).xyz\n")
    code = CK.filled(rec, "tank_shell", "tank_shell_mirror")
    ins = {"WP": 3, "Cam": 3, "Kind": 1, "Here": 4, "Dither": 1, "Time": 1, "Level": 1, **{p: 4 for p in CK.PARAMS}}
    f = shader_run.compiled(code, ins, textures=["DepthTex", "ColourTex"], before=before)
    org = np.array(num["Org"][:3])
    un = lambda v: org + np.stack([-v[:, 2], v[:, 0], v[:, 1]], 1) * 100          # noqa: E731
    ix = np.arange(w * h)[on]
    dith = np.modf(52.9829189 * np.modf(.06711056 * (ix % w) + .00583715 * (ix // w))[0])[0]
    got = f(WP=un(pm), Cam=un(eye[None]), Kind=kind[on], Here=np.c_[col[on], np.ones(on.sum())], Dither=dith, Time=2.0, Level=1.0, **{p: num[p] for p in CK.PARAMS},
            DepthTex=(depth, "clamp"), ColourTex=(col.reshape(h, w, 3), "clamp"))["return"]
    from PIL import Image
    ims = []
    for v in (exact, got):
        im = col.copy()
        im[on] = v
        ims.append(im.reshape(h, w, 3))
    off = np.abs(exact - got).max(1) > .15
    print(f"mirror pixels {on.sum()}, of them off by more than 0.15: ends {100 * off[kind[on] < .5].mean():.1f} %, surface {100 * off[kind[on] > .5].mean():.1f} %")
    Image.fromarray((np.clip(np.concatenate(ims), 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)).save(a.out)
    print(a.out)


if __name__ == "__main__":
    main()
