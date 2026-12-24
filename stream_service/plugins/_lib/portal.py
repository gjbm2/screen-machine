"""The edge of the portal window, for the aquarium's outdoor views: a slim steel reveal and the rim of a thick pane, drawn
over a finished frame.

The layers come from ``aquarium/tools/make_portal.py`` (Cycles): for each pixel of the border, how it answers to light from
each patch of a coarse grid over the picture and to a lamp-lit room, and, in the rim of the glass, where the ray through
it goes and how much survives. Each frame the picture is averaged over the same grid, eased a little, and the answers are
summed in linear light: so a cloud, a shaft of sun or a big fish passing shows on the metal, because it is what lights it.
Only the pixels listed in the layers are touched, about one in twenty, all at the edge.

    portal = Portal(cp, folder, width, height, device)     # folder holds portal.npz
    portal.apply(rgba, dt)                                 # in place, (H, W, 4) uint8; portal.strength 0..1
    portal.close()

It never raises. Without its file, or if anything fails, it says so once in the log and leaves the frame alone.
"""
from __future__ import annotations

import json
import logging
import math
import os
import threading
from pathlib import Path
from typing import Any

import numpy as np

from stream_service.gpu import raw_module
from stream_service.plugins._lib.cuda import HELPERS, launch_2d

log = logging.getLogger("stream_service.plugins.portal")

FILE, FORMAT = "portal.npz", 2
TILES = (48, 27)                    # the picture is averaged over these first, then over the grid
STEP = 8                            # every 8th pixel each way
TAPS = 12                           # how many places the glass's edge reads the picture in, for one pixel
GLINT = 0.15                        # how much of the light above that of the water beside it the glass's edge may show
EASE_S = 0.10                       # the light's easing: glints twinkle, sampling noise does not
SEA = (0.88, 0.80, 0.70)             # the paint's answer to light: a warm grey, so blue water does not turn it blue
CHROMA = 0.8                        # and how much of the water's colour it takes; its brightness stays
ROOM = (0.72, 0.58, 0.42)           # a lamp in the room, warm; 1 is the screen's white
LOW, HALF, ROOM_S = 0.20, 0.04, 4.0 # it goes down part of the way with the sea: to LOW, half way at this mean light, this slowly

_SRC = HELPERS + r"""
__device__ __forceinline__ float lin(const float c) { return c <= 0.04045f ? c / 12.92f : powf((c + 0.055f) / 1.055f, 2.4f); }
__device__ __forceinline__ float enc(const float c) { return c <= 0.0031308f ? 12.92f * c : 1.055f * powf(c, 1.f / 2.4f) - 0.055f; }

// The mean light of one tile, from every STEP-th pixel.
extern "C" __global__
void portal_tiles(const uchar4* __restrict__ rgba, const int W, const int H, float4* __restrict__ tiles, const int TW, const int TH)
{
    const int tx = blockIdx.x * blockDim.x + threadIdx.x, ty = blockIdx.y * blockDim.y + threadIdx.y;
    if (tx >= TW || ty >= TH) return;
    const int x0 = tx * W / TW, x1 = (tx + 1) * W / TW, y0 = ty * H / TH, y1 = (ty + 1) * H / TH;
    float r = 0.f, g = 0.f, b = 0.f; int n = 0;
    for (int y = y0 + STEP / 2; y < y1; y += STEP) for (int x = x0 + STEP / 2; x < x1; x += STEP) {
        const uchar4 p = rgba[y * W + x];
        r += lin(p.x * (1.f / 255.f)); g += lin(p.y * (1.f / 255.f)); b += lin(p.z * (1.f / 255.f)); ++n;
    }
    const float k = n ? 1.f / n : 0.f;
    tiles[ty * TW + tx] = make_float4(r * k, g * k, b * k, 0.f);
}

// The light on the paint from the grid's soft, overlapping patches, and after them the room's level; `a` of the way (the
// room's: `ar`) from the last frame's to this one's.
extern "C" __global__
void portal_light(const float4* __restrict__ tiles, const int TW, const int TH, float4* __restrict__ light, const int GX, const int GY,
                  const float sr, const float sg, const float sb, const float a, const float ar)
{
    const int k = threadIdx.x;
    if (k > GX * GY) return;
    if (k == GX * GY) {
        float m = 0.f;
        for (int i = 0; i < TW * TH; ++i) m += (0.2126f * tiles[i].x + 0.7152f * tiles[i].y + 0.0722f * tiles[i].z) / (TW * TH);
        light[k].x += (LOW + (1.f - LOW) * m / (m + HALF) - light[k].x) * ar;
        return;
    }
    const int gx = k % GX, gy = k / GX;
    float r = 0.f, g = 0.f, b = 0.f, s = 0.f;
    for (int ty = 0; ty < TH; ++ty) {
        const float v = fminf(fmaxf((ty + 0.5f) / TH * GY - 0.5f, 0.f), GY - 1.f), wy = 1.f - fabsf(v - gy);
        if (wy <= 0.f) continue;
        for (int tx = 0; tx < TW; ++tx) {
            const float u = fminf(fmaxf((tx + 0.5f) / TW * GX - 0.5f, 0.f), GX - 1.f), w = wy * (1.f - fabsf(u - gx));
            if (w <= 0.f) continue;
            const float4 t = tiles[ty * TW + tx];
            r += w * t.x; g += w * t.y; b += w * t.z; s += w;
        }
    }
    r *= sr / s; g *= sg / s; b *= sb / s;
    const float grey = (1.f - CHROMA) * (0.2126f * r + 0.7152f * g + 0.0722f * b);
    const float4 l = light[k];
    light[k] = make_float4(l.x + (grey + CHROMA * r - l.x) * a, l.y + (grey + CHROMA * g - l.y) * a, l.z + (grey + CHROMA * b - l.z) * a, 0.f);
}

__device__ float3 tile(const float4* __restrict__ t, float x, float y, const int TW, const int TH) {
    x = fminf(fmaxf(x, 0.f), TW - 1.001f); y = fminf(fmaxf(y, 0.f), TH - 1.001f);
    const int i = (int)x, j = (int)y;
    const float u = x - i, v = y - j;
    const float4 a = t[j * TW + i], b = t[j * TW + i + 1], c = t[(j + 1) * TW + i], d = t[(j + 1) * TW + i + 1];
    return make_float3((1.f - v) * ((1.f - u) * a.x + u * b.x) + v * ((1.f - u) * c.x + u * d.x),
                       (1.f - v) * ((1.f - u) * a.y + u * b.y) + v * ((1.f - u) * c.y + u * d.y),
                       (1.f - v) * ((1.f - u) * a.z + u * b.z) + v * ((1.f - u) * c.z + u * d.z));
}

// One touched pixel a thread, into a list: the glass reads the picture beside it, so nothing is written yet.
extern "C" __global__
void portal_draw(const uchar4* __restrict__ rgba, const int W, const int H, const unsigned int* __restrict__ idx, const int n,
                 const unsigned short* __restrict__ base, const float scale, const float4* __restrict__ light, const int K,
                 const float* __restrict__ glass, const float4* __restrict__ tiles, const int TW, const int TH,
                 const float rr, const float rg, const float rb, const float strength, uchar4* __restrict__ out)
{
    const int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i >= n) return;
    const unsigned short* b = base + (size_t)i * (K + 1);
    float3 c = make_float3(0.f, 0.f, 0.f);
    for (int k = 0; k < K; ++k) { const float w = b[k]; c.x += w * light[k].x; c.y += w * light[k].y; c.z += w * light[k].z; }
    const float room = b[K] * light[K].x;
    c.x = scale * (c.x + room * rr); c.y = scale * (c.y + room * rg); c.z = scale * (c.z + room * rb);
    const int x = idx[i] % W, y = idx[i] / W;
    const uchar4 q = rgba[idx[i]];
    const float* g = glass + 5 * (size_t)i;              // how much comes bent, from how far off, how scattered; how much straight
    const float3 here = make_float3(lin(q.x * (1.f / 255.f)), lin(q.y * (1.f / 255.f)), lin(q.z * (1.f / 255.f)));
    c.x += g[4] * here.x; c.y += g[4] * here.y; c.z += g[4] * here.z;
    if (g[0] > 0.f) {
        const float u = x + 0.5f + g[1], v = y + 0.5f + g[2], l = sqrtf(g[1] * g[1] + g[2] * g[2]);
        const float dx = l > 0.f ? g[1] / l * g[3] : 0.f, dy = l > 0.f ? g[2] / l * g[3] : 0.f;
        float3 s = make_float3(0.f, 0.f, 0.f);
        for (int k = 0; k < TAPS; ++k) {                 // the curved edge gathers a stretch of the picture into a pixel
            const float t = 1.7f * (2.f * (k + 0.5f) / TAPS - 1.f);
            const float4 p = bilin(rgba, u + t * dx, v + t * dy, W, H);
            s.x += lin(p.x * (1.f / 255.f)) / TAPS; s.y += lin(p.y * (1.f / 255.f)) / TAPS; s.z += lin(p.z * (1.f / 255.f)) / TAPS;
        }
        const float far = smooth(0.2f * W / TW, 0.8f * W / TW, g[3]);
        if (far > 0.f) {
            const float3 m = tile(tiles, u * TW / W - 0.5f, v * TH / H - 0.5f, TW, TH);
            s.x += (m.x - s.x) * far; s.y += (m.y - s.y) * far; s.z += (m.z - s.z) * far;
        }
        // a glass edge that outshines the water beside it reads as a drawn highlight: only a little may
        const float3 by = tile(tiles, (x + 0.5f) * TW / W - 0.5f, (y + 0.5f) * TH / H - 0.5f, TW, TH);
        const float have = 0.2126f * s.x + 0.7152f * s.y + 0.0722f * s.z, most = 0.5f * (0.2126f * (by.x + here.x) + 0.7152f * (by.y + here.y) + 0.0722f * (by.z + here.z));
        if (have > most) { const float d = (most + GLINT * (have - most)) / have; s.x *= d; s.y *= d; s.z *= d; }
        c.x += g[0] * s.x; c.y += g[0] * s.y; c.z += g[0] * s.z;
    }
    const float d = 0.002f + 0.996f * hash1(x, y, 23u);  // rounding, spread; a whole code value comes back as itself
    #define MIX(v, was) (unsigned char)fminf(fmaxf((was) + (255.f * enc(clamp01(v)) - (was)) * strength + d, 0.f), 255.f)
    out[i] = make_uchar4(MIX(c.x, q.x), MIX(c.y, q.y), MIX(c.z, q.z), q.w);
}

extern "C" __global__
void portal_put(uchar4* __restrict__ rgba, const unsigned int* __restrict__ idx, const uchar4* __restrict__ from, const int n)
{
    const int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i < n) rgba[idx[i]] = from[i];
}
""".replace("STEP", str(STEP)).replace("TAPS", str(TAPS)).replace("GLINT", f"{GLINT}f").replace("CHROMA", f"{CHROMA}f") \
    .replace("LOW", f"{LOW}f").replace("HALF", f"{HALF}f")


KEPT = Path("~/.cache/screen-machine/portal")       # a copy of what lies on a Windows drive


def near(path: Path) -> Path:
    """The file itself, or this Linux's own copy of one on a Windows drive: read from there it took 23 s, and the screen's start gave
    up on the scene each time (24 Dec 2026). The copy is made again when the file changes."""
    if not str(path).startswith("/mnt/"):
        return path
    s = path.stat()                                  # missing: said by the caller, as for any file
    mine = KEPT.expanduser() / f"{s.st_mtime_ns}-{s.st_size}-{path.name}"
    try:
        if not mine.exists():
            mine.parent.mkdir(parents=True, exist_ok=True)
            part = mine.with_name(f"{mine.name}.{os.getpid()}-{threading.get_ident()}")
            part.write_bytes(path.read_bytes())
            part.replace(mine)
            for old in mine.parent.glob(f"*-{path.name}"):
                if old != mine:
                    old.unlink(missing_ok=True)
    except OSError as e:                             # no room, or not allowed: the slow way still works
        log.warning("portal: no copy of %s kept: %s", path, e)
        return path
    return mine


def load(folder: Any) -> dict:
    """The layers as they were rendered. Raises when they are missing or not understood."""
    with np.load(near(Path(folder) / FILE), allow_pickle=False) as z:
        meta = json.loads(str(z["meta"]))
        if meta.get("format") != FORMAT:
            raise ValueError(f"layers of format {meta.get('format')}, not {FORMAT}: run aquarium/tools/make_portal.py")
        out = {k: z[k] for k in ("idx", "base", "glass")}
    n, k = len(out["idx"]), meta["grid"][0] * meta["grid"][1]
    if out["base"].shape != (n, k + 1) or out["glass"].shape != (n, 5) or n == 0 \
            or int(out["idx"].max()) >= meta["w"] * meta["h"]:
        raise ValueError("the layers do not fit together")
    return {**out, **{key: meta[key] for key in ("w", "h", "grid", "scale")}}


def fit(la: dict, width: int, height: int) -> dict:
    """The layers for a frame of another size of the same shape: every pixel the mean of the area it covers."""
    w, h = la["w"], la["h"]
    if (w, h) == (width, height):
        return la
    if width < 16 or height < 16 or abs(width * h / (height * w) - 1.0) > 0.02:
        raise ValueError(f"a {width}x{height} frame is not the window's shape ({w}x{h})")
    kx, ky = w / width, h / height
    where = np.full(w * h, -1, np.int32)
    where[la["idx"]] = np.arange(len(la["idx"]), dtype=np.int32)
    # the frame's pixels that any touched one reaches
    hit = np.zeros((height, width), bool)
    sx, sy = la["idx"] % w, la["idx"] // w
    for ax in (0.0, 0.999):
        for ay in (0.0, 0.999):
            hit[np.minimum(((sy + ay) / ky).astype(int), height - 1), np.minimum(((sx + ax) / kx).astype(int), width - 1)] = True
    idx = np.flatnonzero(hit)
    x, y = idx % width, idx // width

    def spans(i, k, size):
        """The source pixels under output pixel i, one array a step, and how much of each."""
        a, b = i * k, (i + 1) * k
        first = np.floor(a + 1e-6).astype(np.int64)
        for s in range(int(math.ceil(k)) + 1):
            j = first + s
            yield np.minimum(j, size - 1), np.clip(np.minimum(j + 1, b) - np.maximum(j, a), 0, None) / k
    base = np.zeros((len(idx), la["base"].shape[1]), np.float32)
    bent, move, own = np.zeros(len(idx), np.float32), np.zeros((len(idx), 3), np.float32), np.zeros(len(idx), np.float32)
    for jy, wy in spans(y, ky, h):
        for jx, wx in spans(x, kx, w):
            weight = (wx * wy).astype(np.float32)
            j = where[jy * w + jx]
            inside = j >= 0
            j = np.maximum(j, 0)
            base += (weight * inside)[:, None] * la["base"][j]
            t = weight * inside * la["glass"][j, 0]
            bent += t
            move += t[:, None] * la["glass"][j, 1:4]
            own += weight * np.where(inside, la["glass"][j, 4], 1.0)
    move = move / np.maximum(bent, 1e-6)[:, None] / np.array([kx, ky, kx], np.float32)
    return {**la, "w": width, "h": height, "idx": idx.astype(np.uint32), "base": np.round(base).astype(np.uint16),
            "glass": np.column_stack([bent, move, own])}


class Portal:
    def __init__(self, cp, folder, width: int, height: int, device=0) -> None:
        self.cp, self.W, self.H, self.strength = cp, int(width), int(height), 1.0
        self.n, self.fresh = 0, True
        self.device = None
        try:
            if folder is None:
                raise FileNotFoundError("no folder")
            la = fit(load(folder), self.W, self.H)
            self.device = cp.cuda.Device(device) if isinstance(device, (int, np.integer)) else device
            self.grid, self.scale = la["grid"], np.float32(la["scale"])
            k = self.grid[0] * self.grid[1]
            mod = raw_module(_SRC)
            self.kernels = [mod.get_function("portal_" + f) for f in ("tiles", "light", "draw", "put")]
            with self.device:
                self.idx, self.base = cp.asarray(la["idx"]), cp.asarray(la["base"])
                self.glass = cp.asarray(la["glass"].astype(np.float32))
                self.tiles = cp.zeros((TILES[1], TILES[0], 4), cp.float32)
                self.light = cp.zeros((k + 1, 4), cp.float32)
                self.drawn = cp.empty((len(la["idx"]), 4), cp.uint8)
                cp.cuda.get_current_stream().synchronize()      # another stream may draw with them
            self.n = len(la["idx"])
        except FileNotFoundError:
            log.warning("portal: no %s in %s, so no window frame (aquarium/tools/make_portal.py makes it)", FILE, folder)
            self.close()
        except Exception as e:
            log.warning("portal: no window frame: %s: %s", type(e).__name__, e)
            self.close()

    @property
    def bytes(self) -> int:
        """GPU memory held."""
        return sum(a.nbytes for a in (self.idx, self.base, self.glass, self.tiles, self.light, self.drawn)) if self.n else 0

    def apply(self, rgba, dt: float) -> None:
        """Draw the window's edge over ``rgba``. ``dt``: seconds since the last frame."""
        if not self.n:
            return
        try:
            strength = min(1.0, max(0.0, float(self.strength)))
            if strength <= 0.0 or not math.isfinite(strength):
                self.fresh = True                               # it comes back lit by the picture of that moment
                return
            if rgba.shape != (self.H, self.W, 4) or rgba.dtype != np.uint8:
                raise ValueError(f"a frame of {rgba.shape} {rgba.dtype}, not ({self.H}, {self.W}, 4) uint8")
            self._draw(rgba, 0.0 if self.fresh else min(max(dt, 0.0), 1.0), strength)
            self.fresh = False
        except Exception:
            log.exception("portal: drawing failed; no window frame from here on")
            self.close()

    def _draw(self, rgba, dt: float, strength: float) -> None:
        i, f = np.int32, np.float32
        ease, slow = (1.0, 1.0) if self.fresh else (1.0 - math.exp(-dt / s) for s in (EASE_S, ROOM_S))
        tiles, light, draw, put = self.kernels
        (gx, gy), blocks = self.grid, ((self.n + 255) // 256, 1, 1)
        with self.device:
            launch_2d(tiles, *TILES, (rgba, i(self.W), i(self.H), self.tiles, i(TILES[0]), i(TILES[1])))
            light((1, 1, 1), (gx * gy + 1, 1, 1), (self.tiles, i(TILES[0]), i(TILES[1]), self.light, i(gx), i(gy), *map(f, SEA), f(ease), f(slow)))
            draw(blocks, (256, 1, 1), (rgba, i(self.W), i(self.H), self.idx, i(self.n), self.base, self.scale, self.light, i(gx * gy),
                                       self.glass, self.tiles, i(TILES[0]), i(TILES[1]), *map(f, ROOM), f(strength), self.drawn))
            put(blocks, (256, 1, 1), (rgba, self.idx, self.drawn, i(self.n)))

    def close(self) -> None:
        self.n = 0
        self.idx = self.base = self.glass = self.tiles = self.light = self.drawn = None
