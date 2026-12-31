"""The engine's own local exposure, worked out offline on a still, so that a strength can be chosen before a job is queued (the platform's
local-contrast trial, 25 Dec: aquarium/handover/platform/look/local.md).

    python -m aquarium.tools.look_local still.png out.png [--detail 1.5] [--blend 0]

An 8-bit still of the engine's SDR output is taken back to scene-linear light (`untone`: grade.py's copy of the engine's film curve, inverted),
local exposure is applied there as the tonemap pass applies it, and the curve is put on again (`tone`). Measure the result with look_contrast.py.

What `engine` copies (Unreal 5.9 source, read):
  - the bilateral grid: PostProcessHistogram.usf with BILATERAL_GRID; half-resolution scene colour, tiles of 64 x 64 half-res pixels, 32 bins over
    log2 luminance -8 .. 4 (the legacy range: this project does not set r.DefaultFeature.AutoExposure.ExtendDefaultLuminanceRange), each sample split
    between its two nearest bins; read back trilinearly at each pixel's own luminance (PostProcessHistogramCommon.ush, CalculateBaseLogLuminance);
  - the blurred luminance, made only when the blend is over 0: log luminance of the downsample chain's mip 4 (1/32 of the picture: PostProcessing.cpp,
    BlurredLumMip), blurred with radius = its width x KernelSizePercent / 200 (at most 31 taps) and weight exp(-16.7 (x/R)^2)
    (PostProcessWeightedSampleSum.cpp): at the default 50 %, a Gaussian of about 111 px sigma at 2560 wide. With the blend at 0 the tonemapper
    reads a black texture in its place, so a pixel the grid has no data for takes 1.0 (exposed) as its base;
  - CalculateLocalExposure with both contrast scales at 1: out = colour * 2^((DetailStrength - 1) * (log2 L - base)), base = lerp(grid, blur, blend).
Checked against the engine's own stills of the reef and the open ocean: local contrast within 0.01 stop at 1.5 and 2.0 (blend 0), 0.02 at 2.0
with blend 0.6.

`guided` and `gauss` are the two alternatives weighed against it (a self-guided filter as the ideal edge-aware material, and a plain Gaussian at
look_contrast's own scale): not in any scene.
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "handover" / "wip" / "hdr"))
import grade as G   # noqa: E402  the HDR lead's exact copy of the engine's SDR tonemapper

W709 = np.array([.2126, .7152, .0722])
_G = None


def _grade():
    global _G
    if _G is None:
        _G = G.Grade()
    return _G


def tone(rgb: np.ndarray) -> np.ndarray:
    """Scene-linear sRGB-primaries colour (H, W, 3), exposure applied -> sRGB codes 0..255 (float), as the engine's SDR output (grade.py)."""
    src = np.ascontiguousarray(np.stack([rgb[..., 1], rgb[..., 2], rgb[..., 0]]).astype(np.float32))
    return _grade()(src)[0] * 255.0


def untone(srgb8: np.ndarray) -> np.ndarray:
    """sRGB codes -> scene-linear: grade.py's SDR path inverted, all but its small AP0 glow and red modifier. Clipped codes stay clipped."""
    sdr = _grade().sdr.astype(np.float64)
    lx = np.linspace(G.LO, G.HI, G.N)
    a = G.unsrgb(np.asarray(srgb8, np.float64) / 255.0) @ G.IN.T
    l = (a @ G.Y1)[..., None]
    a = np.clip(l + (a - l) / .93, 1e-9, sdr[-1] - 1e-6)
    q = 10 ** np.interp(a, sdr, lx)
    l = (q @ G.Y1)[..., None]
    return np.maximum((l + (q - l) / .96) @ G.OUT.T, 0)


def lum(rgb: np.ndarray) -> np.ndarray:
    return np.maximum(rgb @ W709, 1e-7)


def half(rgb: np.ndarray) -> np.ndarray:
    h, w = rgb.shape[0] // 2 * 2, rgb.shape[1] // 2 * 2
    r = rgb[:h, :w]
    return .25 * (r[0::2, 0::2] + r[1::2, 0::2] + r[0::2, 1::2] + r[1::2, 1::2])


def grid_base(log_full: np.ndarray, log_half: np.ndarray, lo: float = -8.0, hi: float = 4.0, tile: int = 64, bins: int = 32):
    """The bilateral grid's base log luminance at each full-res pixel, and the grid's weight there (under 0.001: the engine uses the blur)."""
    hh, wh = log_half.shape
    nx, ny = -(-wh // tile), -(-hh // tile)
    pos = np.clip((log_half - lo) / (hi - lo), 0, 1) * (bins - 1)
    b0 = np.floor(pos).astype(int)
    f = pos - b0
    b1 = np.minimum(b0 + 1, bins - 1)
    ty, tx = np.meshgrid(np.arange(hh) // tile, np.arange(wh) // tile, indexing="ij")
    s, wt = np.zeros((ny, nx, bins)), np.zeros((ny, nx, bins))
    for b, w in ((b0, 1 - f), (b1, f)):
        np.add.at(wt, (ty, tx, b), w)
        np.add.at(s, (ty, tx, b), w * log_half)
    h, wf = log_full.shape
    gx = ((np.arange(wf) + .5) / wf) * (wh / (tile * nx)) * nx - .5
    gy = ((np.arange(h) + .5) / h) * (hh / (tile * ny)) * ny - .5
    gz = np.clip((log_full - lo) / (hi - lo), 0, 1) * (bins - 1)
    yy, xx = np.meshgrid(gy, gx, indexing="ij")
    at = np.stack([np.clip(yy, 0, ny - 1), np.clip(xx, 0, nx - 1), gz])
    sv = ndimage.map_coordinates(s, at, order=1, mode="nearest")
    wv = ndimage.map_coordinates(wt, at, order=1, mode="nearest")
    return sv / np.maximum(wv, 1e-9), wv


def big_blur(log_full: np.ndarray, percent: float = 50.0) -> np.ndarray:
    """The engine's blurred log luminance, at full size: mip 4 of the chain that starts at half size (1/32), then its Gaussian."""
    small = ndimage.zoom(log_full, 1 / 32, order=1)
    r = min(small.shape[1] * percent / 200, 31.0)
    b = ndimage.gaussian_filter(small, r / math.sqrt(2 * 16.7), mode="mirror", truncate=math.sqrt(2 * 16.7))
    return ndimage.zoom(b, (log_full.shape[0] / b.shape[0], log_full.shape[1] / b.shape[1]), order=1)


def engine(rgb: np.ndarray, detail: float, blend: float = 0.0) -> np.ndarray:
    lf, lh = np.log2(lum(rgb)), np.log2(lum(half(rgb)))
    base, w = grid_base(lf, lh)
    blur = big_blur(lf) if blend > 0 else np.zeros_like(lf)          # blend 0: the black dummy
    base = (1 - blend) * np.where(w < .001, blur, base) + blend * blur
    return rgb * np.exp2((detail - 1) * (lf - base))[..., None]


def _box(x, r):
    return ndimage.uniform_filter(x, 2 * r + 1, mode="reflect")


def _up(x, shape):
    return ndimage.zoom(x, (shape[0] / x.shape[0], shape[1] / x.shape[1]), order=1)


def guided(rgb: np.ndarray, detail: float, r: int = 96, eps: float = .25, t=(.03, .12)) -> np.ndarray:
    """Self-guided filter of log2 L at a quarter size (He et al. 2010) as the base: edges of sqrt(eps) stops or more stay in it (no halo);
    detail under t[0] stops is left alone, all of it from t[1] (grain guard)."""
    lf = np.log2(lum(rgb))
    small, rr = ndimage.zoom(lf, .25, order=1), max(1, r // 4)
    m = _box(small, rr)
    a = (_box(small * small, rr) - m * m)
    a = a / (a + eps)
    base = _up(_box(a, rr), lf.shape) * lf + _up(_box(m - a * m, rr), lf.shape)
    d = lf - base
    g = np.clip((np.abs(d) - t[0]) / (t[1] - t[0]), 0, 1)
    return rgb * np.exp2((detail - 1) * g * g * (3 - 2 * g) * d)[..., None]


def gauss(rgb: np.ndarray, detail: float, sigma: float = 128) -> np.ndarray:
    """A plain Gaussian base at look_contrast's own scale: no edge guard. It raises the number most and haloes."""
    lf = np.log2(lum(rgb))
    base = _up(ndimage.gaussian_filter(ndimage.zoom(lf, .25, order=1), sigma / 4, mode="reflect"), lf.shape)
    return rgb * np.exp2((detail - 1) * (lf - base))[..., None]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("still")
    ap.add_argument("out")
    ap.add_argument("--detail", type=float, default=1.5, help="LocalExposureDetailStrength")
    ap.add_argument("--blend", type=float, default=0.0, help="LocalExposureBlurredLuminanceBlend")
    a = ap.parse_args(argv)
    x = untone(np.asarray(Image.open(a.still).convert("RGB")))
    Image.fromarray(np.uint8(np.clip(tone(engine(x, a.detail, a.blend)) + .5, 0, 255))).save(a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
