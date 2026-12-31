"""Offline tone sweep (aquarium/handover/platform/look/tone.md) on scene-linear EXR from the engine (MRQ, disable_tone_curve: the HDR_LinearNoToneCurve picture).

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.look_tone_sweep check  EXR_DIR PNG_DIR                  # offline default curve against the engine's own PNG
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.look_tone_sweep sweep  EXR_DIR NAME [--bias ...] [--toe ...] [--slope ...] [--shoulder ...] [--png OUTDIR]

SDR: the engine's filmic tonemapper as the lead's grade.py copies it (TonemapCommon.ush FilmToneMap, blue correction 0, expand gamut 0), with the
film constants settable, 8-bit sRGB out, measured by aquarium.tools.look_contrast.measure_array (the same figures as a PNG still).
HDR: the lead's curve (same toe and middle; past the knee 0.6 it opens to 1000 nits, SDR white 203), measured on display light / 203 with the same
formulas (range, local rms at sigma = width/20 on log2 held at 1/16 stop, p1). Exposure: the EXR times 2**bias (manual exposure is a plain gain).
HDR headroom (look/README.md, "HDR headroom"): `headroom_x`, the brightest 9x9 box mean of grade.py's MaxRGB display light over 203 nits (times SDR
white; a lone glint does not count), and `peak_x`, the brightest pixel (the lead's 582 nits = 2.87). Sunlit views want about 2.5 to 3.
"""
import argparse
import itertools
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageFilter

import importlib.util
from pathlib import Path

from aquarium.tools.look_contrast import measure_array

# the lead's HDR grade: the engine's filmic tonemapper, copied (its constants are set by set_film below)
os.environ.setdefault("NUMBA_CACHE_DIR", os.path.join(os.environ.get("TMPDIR", "/tmp"), "look_tone_numba"))     # never into the lead's folder
_spec = importlib.util.spec_from_file_location("look_tone_grade", Path(__file__).resolve().parents[1] / "handover" / "wip" / "hdr" / "grade.py")
G = importlib.util.module_from_spec(_spec)
sys.modules["look_tone_grade"] = G                          # numba's cache finds the module again by this name
_spec.loader.exec_module(G)


def set_film(slope=.88, toe=.55, shoulder=.26, white_clip=.04):
    G.SLOPE, G.TOE, G.SHOULDER, G.WHITE_CLIP = slope, toe, shoulder, white_clip
    G.TS, G.SS = 1 - toe, 1 + white_clip - shoulder
    bt = .18 / G.TS - 1
    G.TOE_AT = math.log10(.18) - .5 * math.log((1 + bt) / (1 - bt)) * (G.TS / slope)
    G.STRAIGHT = (1 - toe) / slope - G.TOE_AT
    G.SHOULDER_AT = shoulder / slope - G.STRAIGHT


def load(exr_dir):
    w, h = G.size_of(exr_dir)
    return next(G.frames(exr_dir, 0, 1, (w, h))).copy()


def render(src, bias=0.0, curve=True, **film):
    set_film(**film)
    g = G.Grade()
    x = src * np.float32(2 ** bias)
    if not curve:                                           # a scene with its tone curve off (jellies): sRGB of the graded light
        rgb = np.stack([x[2], x[0], x[1]], -1)
        return np.round(G.srgb(rgb) * 255), None, None
    s, d, n = g(np.ascontiguousarray(x))
    return np.round(np.clip(s, 0, 1) * 255), d, n


def box_max(a, k=9):
    """The largest mean of a k x k box."""
    c = np.pad(np.cumsum(np.cumsum(a.astype(np.float64), 0), 1), ((1, 0), (1, 0)))
    return float(((c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]) / (k * k)).max())


def hdr_measure(d, n=None):
    """d: PQ R'G'B' (BT.2020) -> the study's figures on display light, 1 = SDR white (203 nits)."""
    L = G.unpq(d.astype(np.float64)) @ np.array([.2627, .6780, .0593]) / 203.0
    p1, p50, p99 = np.percentile(L, [1, 50, 99])
    g = Image.fromarray(np.uint8(np.clip(np.log2(np.maximum(L, 1e-4)) * 16 + 255, 0, 255)))
    wide = np.asarray(g.filter(ImageFilter.GaussianBlur(L.shape[1] / 20)), float)
    return {"range_1_99": float(np.log2(max(p99, 1e-5) / max(p1, 1e-5))), "local_rms": float(np.std((np.asarray(g, float) - wide) / 16)),
            "p1": float(p1), "p50": float(p50), "p99": float(p99), "peak_nits": float(L.max() * 203),
            **({"headroom_x": box_max(n) / 203.0, "peak_x": float(n.max()) / 203.0} if n is not None else {})}


def short(m):
    keys = ("range_1_99", "range_5_95", "local_rms", "p1", "p50", "p99", "middle_srgb", "warm_share", "red_over_green_p90")
    return {k: (round(m[k], 4) if isinstance(m.get(k), float) else m.get(k)) for k in keys if k in m}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["check", "sweep"])
    ap.add_argument("exr")
    ap.add_argument("other")
    ap.add_argument("--bias", default="0")
    ap.add_argument("--toe", default=".55")
    ap.add_argument("--slope", default=".88")
    ap.add_argument("--shoulder", default=".26")
    ap.add_argument("--no-curve", action="store_true")
    ap.add_argument("--band", default="", help="also measure this band, y0,y1 as fractions")
    ap.add_argument("--png", default="", help="write each SDR result here")
    ap.add_argument("--hdr", action="store_true")
    a = ap.parse_args()
    src = load(a.exr)
    if a.cmd == "check":
        s, _, _ = render(src, curve=not a.no_curve)
        png = np.asarray(Image.open(sorted(p for p in os.scandir(a.other) if p.name.endswith(".png"))[0].path).convert("RGB"), float)
        diff = np.abs(s - png)
        print(json.dumps({"mean_abs_code": float(diff.mean()), "p99_abs_code": float(np.percentile(diff, 99)),
                          "offline": short(measure_array(s)), "engine_png": short(measure_array(png))}))
        return
    fl = lambda t: [float(v) for v in t.split(",")]        # noqa: E731
    for bias, toe, slope, shoulder in itertools.product(fl(a.bias), fl(a.toe), fl(a.slope), fl(a.shoulder)):
        s, d, n = render(src, bias, curve=not a.no_curve, slope=slope, toe=toe, shoulder=shoulder)
        out = {"name": a.other, "bias": bias, "toe": toe, "slope": slope, "shoulder": shoulder, "sdr": short(measure_array(s))}
        if a.band:
            y0, y1 = fl(a.band)
            h = s.shape[0]
            out["band"] = short(measure_array(s[int(h * y0):int(h * y1)]))
        if a.hdr and d is not None:
            out["hdr"] = {k: round(v, 4) for k, v in hdr_measure(d, n).items()}
        if a.png:
            os.makedirs(a.png, exist_ok=True)
            Image.fromarray(np.uint8(s)).save(os.path.join(a.png, f"{a.other}_b{bias:+.2f}_t{toe:.2f}_s{slope:.2f}_h{shoulder:.2f}.png"))
        print(json.dumps(out), flush=True)


if __name__ == "__main__":
    main()
