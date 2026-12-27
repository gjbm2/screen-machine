"""The soft band behind the karaoke lyrics, drawn into the live stream (owner, 2 Dec: "if it's a fixed bar, why not put
it as a layer into the gpu live rendering (we could do anything within reason e.g. a blur effect with alpha gradient
too)"; "it's what gpus are for").

The TV page draws the lyrics over the live video; anything translucent it draws there costs the kiosk (an Intel N95)
frames (src/pages/DisplayPage/karaoke/KaraokeLayer.tsx's rendering budget). So the band that keeps the lyrics legible
is made here instead, on the renderer's GPU, into the frame the TV receives: the bottom BAND_FRAC of the picture,
blurred and darkened along a gradient up from the bottom edge (the old look the owner liked: dark right up behind the
lines, a soft fade above them), full width, never resized.

It follows the song's lyrics (``sound.lyrics``, lyric_feed.LyricFrame): up from LEAD_S before the first line (the TV
page's intro card goes then and the first line takes its place) to AFTER_S after the last, eased over EASE_S, and
only while the session's master bus is open (as the details panel: hud.py).

Two kernels on the render stream, after rgba_to_nv12, on the encoded copy only (the RGBA frame stays clean):
``band_down`` averages the band's part of the RGBA frame into CELL x CELL cells; ``band_nv12`` blends each 2x2 block
of the NV12 frame toward a tent-filtered bilinear read of those cells (the blur) and darkens it by the gradient.
Compiled on its own: if it fails, or a frame errors, the band is off (logged) and the stream never depends on it.
"""
from __future__ import annotations

import logging
import time
from typing import Any, Optional

import numpy as np

log = logging.getLogger("stream_service.lyric_band")

BAND_FRAC = 0.62        # the band's height, of the picture's: even up to ~45% (two 2-row lines: owner, 2 Dec)
CELL = 40               # the blur's cell, px at 2160p (scaled with the height): a soft, creamy blur
BLUR = 0.85             # how much of the blurred picture shows at the band's darkest
LEAD_S = 4.0            # up this long before the first line (the TV page: PREVIEW_S + 0.4)
AFTER_S = 1.5           # down this long after the last line ends
EASE_S = 0.6

_SRC = r"""
__device__ __forceinline__ float luma709(float r, float g, float b) { return 0.2126f * r + 0.7152f * g + 0.0722f * b; }
__device__ __forceinline__ unsigned char u8(float v) { return (unsigned char)fminf(fmaxf(v + 0.5f, 0.f), 255.f); }

// The band's darkness at u (0 at the bottom edge, 1 at its top): even and light up to 72% (the top of two 2-row
// lines), then a soft fade (owner, 2 Dec: "REALLY dark now ... it needs to cover the top line of the lyrics").
__device__ __forceinline__ float prof(float u) {
    if (u <= 0.72f) return 0.45f + (0.40f - 0.45f) * (u / 0.72f);
    if (u <= 0.90f) return 0.40f + (0.12f - 0.40f) * ((u - 0.72f) / 0.18f);
    if (u <= 1.0f) return 0.12f * (1.f - (u - 0.90f) / 0.10f);
    return 0.f;
}

// One thread per cell: the mean of 4x4 samples spread over its C x C pixels.
extern "C" __global__
void band_down(const uchar4* __restrict__ rgba, float4* __restrict__ cells, const int W, const int H, const int y0,
               const int C, const int CW, const int CH)
{
    const int cx = blockIdx.x * blockDim.x + threadIdx.x;
    const int cy = blockIdx.y * blockDim.y + threadIdx.y;
    if (cx >= CW || cy >= CH) return;
    float r = 0.f, g = 0.f, b = 0.f;
    #pragma unroll
    for (int j = 0; j < 4; ++j) {
        const int y = min(y0 + cy * C + (C >> 3) + j * (C >> 2), H - 1);
        #pragma unroll
        for (int i = 0; i < 4; ++i) {
            const int x = min(cx * C + (C >> 3) + i * (C >> 2), W - 1);
            const uchar4 p = rgba[y * W + x];
            r += p.x; g += p.y; b += p.z;
        }
    }
    cells[cy * CW + cx] = make_float4(r / 16.f, g / 16.f, b / 16.f, 0.f);
}

__device__ __forceinline__ float3 cell_at(const float4* __restrict__ cells, float fx, float fy, const int CW,
                                          const int CH)
{
    fx = fminf(fmaxf(fx, 0.f), (float)(CW - 1));
    fy = fminf(fmaxf(fy, 0.f), (float)(CH - 1));
    const int ix = (int)fx, iy = (int)fy;
    const int jx = min(ix + 1, CW - 1), jy = min(iy + 1, CH - 1);
    const float tx = fx - ix, ty = fy - iy;
    const float4 a = cells[iy * CW + ix], b = cells[iy * CW + jx], c = cells[jy * CW + ix], d = cells[jy * CW + jx];
    return make_float3((1.f - ty) * ((1.f - tx) * a.x + tx * b.x) + ty * ((1.f - tx) * c.x + tx * d.x),
                       (1.f - ty) * ((1.f - tx) * a.y + tx * b.y) + ty * ((1.f - tx) * c.y + tx * d.y),
                       (1.f - ty) * ((1.f - tx) * a.z + tx * b.z) + ty * ((1.f - tx) * c.z + tx * d.z));
}

// One thread per 2x2 block of the band: blur toward the cells, then darken by the gradient (level: 0-1, the fade).
extern "C" __global__
void band_nv12(unsigned char* __restrict__ Y, unsigned char* __restrict__ UV, const float4* __restrict__ cells,
               const int W, const int H, const int y0, const int C, const int CW, const int CH, const float level,
               const float blur, const float gain)
{
    const int bx = blockIdx.x * blockDim.x + threadIdx.x;
    const int by = blockIdx.y * blockDim.y + threadIdx.y;
    const int bh = H - y0;
    if (bx >= (W >> 1) || by >= (bh >> 1)) return;
    const int x = bx << 1, y = y0 + (by << 1);
    const float u = ((float)(H - 1 - y) - 0.5f) / (float)bh;
    const float p = prof(u);
    const float a = level * p;
    if (a < 0.003f) return;
    const float bw = blur * level * fminf(p / 0.4f, 1.f);
    // the blurred picture here: a tent of four bilinear reads, a cell either way
    const float fx = ((float)x + 1.f) / (float)C - 0.5f, fy = ((float)(y - y0) + 1.f) / (float)C - 0.5f;
    const float3 s0 = cell_at(cells, fx - 1.f, fy - 1.f, CW, CH), s1 = cell_at(cells, fx + 1.f, fy - 1.f, CW, CH);
    const float3 s2 = cell_at(cells, fx - 1.f, fy + 1.f, CW, CH), s3 = cell_at(cells, fx + 1.f, fy + 1.f, CW, CH);
    const float r = 0.25f * (s0.x + s1.x + s2.x + s3.x);
    const float g = 0.25f * (s0.y + s1.y + s2.y + s3.y);
    const float b = 0.25f * (s0.z + s1.z + s2.z + s3.z);
    const float k = gain * 219.f / 255.f, c = gain * 224.f / 255.f;
    const float yb = 16.f + k * luma709(r, g, b);
    const float keep = 1.f - a;
    #pragma unroll
    for (int j = 0; j < 2; ++j) {
        unsigned char* row = Y + (y + j) * W + x;
        #pragma unroll
        for (int i = 0; i < 2; ++i) {
            const float v = (float)row[i];
            const float m = v + bw * (yb - v);
            row[i] = u8(16.f + (m - 16.f) * keep);
        }
    }
    const float cb = 128.f + c * (-0.114572f * r - 0.385428f * g + 0.5f * b);
    const float cr = 128.f + c * (0.5f * r - 0.454153f * g - 0.045847f * b);
    unsigned char* uv = UV + (y >> 1) * W + x;
    const float ck = 1.f - 0.3f * a;
    const float u0 = (float)uv[0] + bw * (cb - (float)uv[0]);
    const float v0 = (float)uv[1] + bw * (cr - (float)uv[1]);
    uv[0] = u8(128.f + (u0 - 128.f) * ck);
    uv[1] = u8(128.f + (v0 - 128.f) * ck);
}

// The same on an RGBA frame (hdr_out.py: the copy that becomes the HDR picture). Same arguments; UV is not used.
extern "C" __global__
void band_rgba(uchar4* __restrict__ out, const void* UV, const float4* __restrict__ cells,
               const int W, const int H, const int y0, const int C, const int CW, const int CH, const float level,
               const float blur, const float gain)
{
    const int x = blockIdx.x * blockDim.x + threadIdx.x, dy = blockIdx.y * blockDim.y + threadIdx.y, y = y0 + dy;
    const int bh = H - y0;
    if (x >= W || dy >= bh) return;
    const float p = prof((float)(H - 1 - y) / (float)bh), a = level * p;
    if (a < 0.003f) return;
    const float bw = blur * level * fminf(p / 0.4f, 1.f);
    const float fx = (x + 0.5f) / (float)C - 0.5f, fy = (dy + 0.5f) / (float)C - 0.5f;
    const float3 s0 = cell_at(cells, fx - 1.f, fy - 1.f, CW, CH), s1 = cell_at(cells, fx + 1.f, fy - 1.f, CW, CH);
    const float3 s2 = cell_at(cells, fx - 1.f, fy + 1.f, CW, CH), s3 = cell_at(cells, fx + 1.f, fy + 1.f, CW, CH);
    uchar4* q = out + (size_t)y * W + x;
    const float r = q->x + bw * (0.25f * (s0.x + s1.x + s2.x + s3.x) - q->x);
    const float g = q->y + bw * (0.25f * (s0.y + s1.y + s2.y + s3.y) - q->y);
    const float b = q->z + bw * (0.25f * (s0.z + s1.z + s2.z + s3.z) - q->z);
    const float l = luma709(r, g, b), ck = 1.f - 0.3f * a;
    const float f = 0.06711056f * x + 0.00583715f * y, h = 52.9829189f * (f - floorf(f)), n = h - floorf(h) - 0.5f;     // (no steps in the dark slope)
    const float d = l * (1.f - a) + n;
    q->x = u8(d + ck * (r - l)); q->y = u8(d + ck * (g - l)); q->z = u8(d + ck * (b - l));
}
"""


def target(lyr: Any) -> float:
    """1 while the band should be up for this frame's lyrics (lyric_feed.LyricFrame), else 0."""
    if lyr is None or not getattr(lyr, "present", False):
        return 0.0
    song = getattr(lyr, "song", None)
    lines = getattr(song, "lines", None) if song is not None else None
    if not lines:
        return 0.0
    t = float(getattr(lyr, "t", 0.0))
    first, last = lines[0], lines[-1]
    t0 = float(getattr(first, "start", 0.0))
    t1 = float(getattr(last, "end", getattr(last, "start", 0.0)))
    return 1.0 if t0 - LEAD_S <= t <= t1 + AFTER_S else 0.0


class LyricBand:
    """Render thread. ``step`` once a frame (the fade), ``draw`` when it is up."""

    def __init__(self, w: int, h: int, rgba: bool = False) -> None:
        """``rgba``: ``draw`` is given an RGBA frame (HDR), not NV12."""
        import cupy as cp

        from .gpu import raw_module
        mod = raw_module(_SRC)
        self.k_down = mod.get_function("band_down")
        self.k_band = mod.get_function("band_rgba" if rgba else "band_nv12")
        self.per = 1 if rgba else 2                  # pixels to a thread, each way
        self.w, self.h = int(w), int(h)
        bh = int(round(self.h * BAND_FRAC)) & ~1
        self.y0 = self.h - bh
        self.c = max(4, int(round(CELL * self.h / 2160)))
        self.cw, self.ch = -(-self.w // self.c), -(-bh // self.c)
        self.cells = cp.zeros((self.ch * self.cw * 4,), dtype=cp.float32)
        self.level = 0.0
        self._t: Optional[float] = None
        self.failed: Optional[str] = None

    def step(self, lyr: Any, bus: float) -> float:
        """The band's level for this frame: its fade toward the lyrics' target, times the bus (0 while art)."""
        now = time.monotonic()
        dt = 0.0 if self._t is None else min(0.25, max(0.0, now - self._t))
        self._t = now
        want = target(lyr)
        step = dt / EASE_S
        self.level = min(want, self.level + step) if want > self.level else max(want, self.level - step)
        e = self.level * self.level * (3.0 - 2.0 * self.level)
        return e * max(0.0, min(1.0, bus))

    def draw(self, rgba: Any, nv12: Any, level: float, gain: float = 1.0) -> None:
        if level <= 0.002:
            return
        w, h = self.w, self.h
        self.k_down(((self.cw + 15) // 16, (self.ch + 7) // 8, 1), (16, 8, 1),
                    (rgba, self.cells, np.int32(w), np.int32(h), np.int32(self.y0), np.int32(self.c),
                     np.int32(self.cw), np.int32(self.ch)))
        y, uv = nv12[: w * h], nv12[w * h:]
        bh = h - self.y0
        self.k_band(((w // self.per + 31) // 32, (bh // self.per + 7) // 8, 1), (32, 8, 1),
                    (y, uv, self.cells, np.int32(w), np.int32(h), np.int32(self.y0), np.int32(self.c),
                     np.int32(self.cw), np.int32(self.ch), np.float32(level), np.float32(BLUR),
                     np.float32(max(gain, 1e-3))))

    def fail(self, why: str) -> None:
        self.failed = why
        self.level = 0.0

