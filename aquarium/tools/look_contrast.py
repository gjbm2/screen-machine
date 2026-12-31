"""How flat a tank picture is, in the numbers of the big tank's study (aquarium/handover/big-tank-rendering.md, section 1) and the platform's check
(docs/AQUARIUM_PLATFORM.md, "Light and tone: a real black, measured"):

    python -m aquarium.tools.look_contrast still.png ["photo.jpg::0,0,1600,560"] [--json] [--check]

An argument is a picture (png or jpg, 8 bits a channel, display-referred sRGB: what goes out to an SDR screen), optionally followed by ``::`` and a
crop x0,y0,x1,y1 in pixels (or all four as fractions of width and height, 0 to 1). Crop a photograph to the tank's window only: people and hall off.

The figures, all over the crop:
  range_1_99, range_5_95   stops between the 1st and 99th (5th and 95th) percentiles of linear luminance (Rec. 709 weights on linear sRGB)
  local_rms                local contrast: rms, in stops, of log2 luminance less a Gaussian blur of it, sigma = width / 20 (``radius_px``).
                           The log is held in 8 bits at 1/16 stop, as the study's script did, so the figures agree with its table to the last digit.
  p1                       the darkest 1%: linear luminance at the 1st percentile
  p50, p99                 the same at the 50th and 99th
  middle_srgb              median sRGB of the band 42-58% down the picture ("middle water" in the study's table)
  blue_over_green          linear blue over green of the median colour of the whole crop
  warm_share               red kept: share of the crop whose linear red is a tenth of its green or more, of the pixels between 0.01 linear and the
                           95th percentile (near-black has no colour worth a ratio; white caustics and clipped highlights are not red kept)
  red_over_green_p90       the 90th percentile of linear red over green on the same pixels (real 0.03 to 0.37, the old engine 0.017)

--check: whether each picture meets the platform's target (range_1_99 >= 3.5, local_rms >= 0.45, p1 < 0.06). Exit code 1 if any fails.
Not for HDR (PQ or HLG) frames or EXR: those need their own transfer decoded first; none is decoded here.
"""
from __future__ import annotations

import argparse
import json
import sys

import numpy as np
from PIL import Image, ImageFilter

TARGET = {"range_1_99": 3.5, "local_rms": 0.45, "p1": 0.06}       # docs/AQUARIUM_PLATFORM.md; p1 must be UNDER its figure, the others at or over
REC709 = np.array([.2126, .7152, .0722])


def linear(srgb: np.ndarray) -> np.ndarray:
    """sRGB code values 0-255 -> linear 0-1."""
    c = srgb / 255.0
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def _box(box, w: int, h: int):
    if box is None:
        return None
    b = [float(v) for v in box]
    if all(0 <= v <= 1 for v in b):                                              # fractions; no real pixel crop is 1 pixel square
        b = [b[0] * w, b[1] * h, b[2] * w, b[3] * h]
    return tuple(int(round(v)) for v in b)


def measure_array(a: np.ndarray) -> dict:
    """a: H x W x 3 sRGB code values (0-255, any number type)."""
    a = np.asarray(a, float)
    h, w = a.shape[:2]
    L = linear(a) @ REC709
    p1, p5, p50, p95, p99 = np.percentile(L, [1, 5, 50, 95, 99])
    stops = lambda hi, lo: float(np.log2(max(hi, 1e-5) / max(lo, 1e-5)))          # noqa: E731
    # local contrast exactly as the study's script: log2 luminance in 8 bits (1/16 stop, 0 = -15.9 stops), less its Gaussian blur
    g = Image.fromarray(np.uint8(np.clip(np.log2(np.maximum(L, 1e-4)) * 16 + 255, 0, 255)))
    radius = w / 20
    wide = np.asarray(g.filter(ImageFilter.GaussianBlur(radius)), float)
    local = float(np.std((np.asarray(g, float) - wide) / 16))
    mid = np.median(a[int(h * .42):int(h * .58)].reshape(-1, 3), 0)
    med = np.median(a.reshape(-1, 3), 0)
    lm = linear(med)
    keep = (L < p95) & (L >= .01)
    rg = (linear(a[..., 0]) / np.maximum(linear(a[..., 1]), 1e-4))[keep] if keep.any() else np.zeros(1)
    return {"size": [w, h], "range_1_99": stops(p99, p1), "range_5_95": stops(p95, p5), "local_rms": local, "radius_px": radius,
            "p1": float(p1), "p50": float(p50), "p99": float(p99), "middle_srgb": [int(v) for v in mid],
            "blue_over_green": float(lm[2] / max(lm[1], 1e-5)), "warm_share": float(np.mean(rg >= .1)),
            "red_over_green_p90": float(np.percentile(rg, 90))}


def measure(path: str, box=None) -> dict:
    im = Image.open(path).convert("RGB")
    if (b := _box(box, *im.size)) is not None:
        im = im.crop(b)
    out = measure_array(np.asarray(im))
    out["crop"] = list(b) if b is not None else None
    return out


def check(m: dict) -> dict[str, bool]:
    return {"range_1_99": m["range_1_99"] >= TARGET["range_1_99"], "local_rms": m["local_rms"] >= TARGET["local_rms"], "p1": m["p1"] < TARGET["p1"]}


def parse(arg: str):
    path, _, box = arg.partition("::")
    return path, (box.split(",") if box else None)


def row(name: str, m: dict) -> str:
    ok = check(m)
    mark = lambda k: "" if ok[k] else " x"                                         # noqa: E731
    return ("%-34s %5.2f%s  %5.2f  %5.2f%s  %7.4f%s  %-13s %4.1f  %5.2f  %5.3f" %
            (name[-34:], m["range_1_99"], mark("range_1_99"), m["range_5_95"], m["local_rms"], mark("local_rms"), m["p1"], mark("p1"),
             ",".join(map(str, m["middle_srgb"])), m["blue_over_green"], m["warm_share"], m["red_over_green_p90"]))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pictures", nargs="+", help="path[::x0,y0,x1,y1]")
    ap.add_argument("--json", action="store_true", help="one JSON object a line")
    ap.add_argument("--check", action="store_true", help="exit 1 if any picture misses the platform's target")
    a = ap.parse_args(argv)
    failed = False
    if not a.json:
        print("%-34s %7s %6s %7s %9s %-13s %4s %6s %5s" % ("picture", "1-99", "5-95", "local", "p1", "middle", "b/g", "warm", "r/g90"))
    for arg in a.pictures:
        path, box = parse(arg)
        m = measure(path, box)
        failed |= not all(check(m).values())
        print(json.dumps({"picture": arg, **m, "meets": check(m)}) if a.json else row(path.rsplit("/", 1)[-1], m))
    return 1 if a.check and failed else 0


if __name__ == "__main__":
    sys.exit(main())
