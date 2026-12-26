"""Render-scale helper for scenes: render into an internal (h, w) buffer, then scale it up to the output, sharp.

Nearly every scene is drawn smaller than the screen (most at half its size), and nothing after this sharpens: what leaves here is
the 4K picture. ``SHARP`` is the one filter for it, for kernels that scale up themselves too: Catmull-Rom, and what that has over a
cubic B-spline once more, held to a little past the four pixels around, so edges are crisp without halos (the aquarium's, luma_at).
Beside true 4K stills halved and brought back (25 Dec): SSIM 0.968 at twice the size and 0.985 at 1.5, bilinear 0.950 and 0.976;
AMD's FSR 1 (EASU with RCAS) 0.964 and 0.981 at twice the cost.
"""
from __future__ import annotations

import numpy as np

from stream_service.gpu import raw_module
from stream_service.plugins._lib.cuda import HELPERS, launch_2d

# after HELPERS
SHARP = r"""
__device__ __forceinline__ float up_cubic(float x) {
    x = fabsf(x);
    return x < 1.f ? (1.5f * x - 2.5f) * x * x + 1.f : x < 2.f ? ((-0.5f * x + 2.5f) * x - 4.f) * x + 2.f : 0.f;
}
__device__ __forceinline__ float up_spline(float x) {
    x = fabsf(x);
    return x < 1.f ? (0.5f * x - 1.f) * x * x + 2.f / 3.f : x < 2.f ? (2.f - x) * (2.f - x) * (2.f - x) / 6.f : 0.f;
}
__device__ __forceinline__ float up_held(const float v, const float lo, const float hi) {
    const float s = 0.12f * (hi - lo);
    return fminf(fmaxf(v, lo - s), hi + s);
}
// Output pixel (x, y) of W x H from a w x h picture. 0..255, alpha 255.
__device__ float4 sharp_up(const uchar4* __restrict__ img, const int x, const int y, const int w, const int h, const int W, const int H) {
    const float fx = (x + 0.5f) * w / W - 0.5f, fy = (y + 0.5f) * h / H - 0.5f;
    const int x0 = (int)floorf(fx), y0 = (int)floorf(fy);
    const float tx = fx - x0, ty = fy - y0;
    int cx[4];
    for (int i = 0; i < 4; ++i) cx[i] = min(max(x0 - 1 + i, 0), w - 1);
    const uchar4* r1 = img + (size_t)min(max(y0, 0), h - 1) * w;
    const uchar4* r2 = img + (size_t)min(max(y0 + 1, 0), h - 1) * w;
    const uchar4 a = r1[cx[1]], b = r1[cx[2]], c = r2[cx[1]], d = r2[cx[2]];
    const int lx = min(min((int)a.x, (int)b.x), min((int)c.x, (int)d.x)), hx = max(max((int)a.x, (int)b.x), max((int)c.x, (int)d.x));
    const int ly = min(min((int)a.y, (int)b.y), min((int)c.y, (int)d.y)), hy = max(max((int)a.y, (int)b.y), max((int)c.y, (int)d.y));
    const int lz = min(min((int)a.z, (int)b.z), min((int)c.z, (int)d.z)), hz = max(max((int)a.z, (int)b.z), max((int)c.z, (int)d.z));
    if (hx - lx < 3 && hy - ly < 3 && hz - lz < 3) {            // flat: nothing to sharpen but noise, and a quarter of the reads
        const float p = (1.f - tx) * (1.f - ty), q = tx * (1.f - ty), r = (1.f - tx) * ty, s = tx * ty;
        return make_float4(p * a.x + q * b.x + r * c.x + s * d.x, p * a.y + q * b.y + r * c.y + s * d.y,
                           p * a.z + q * b.z + r * c.z + s * d.z, 255.f);
    }
    float ax[4], ay[4], bx[4], by[4];
    for (int i = 0; i < 4; ++i) {
        ax[i] = up_cubic(i - 1 - tx); ay[i] = up_cubic(i - 1 - ty);
        bx[i] = up_spline(i - 1 - tx); by[i] = up_spline(i - 1 - ty);
    }
    float R = 0.f, G = 0.f, B = 0.f, soft = 0.f;
    for (int j = 0; j < 4; ++j) {
        const uchar4* row = img + (size_t)min(max(y0 - 1 + j, 0), h - 1) * w;
        for (int i = 0; i < 4; ++i) {
            const uchar4 p = row[cx[i]];
            const float k = ax[i] * ay[j];
            R += k * p.x; G += k * p.y; B += k * p.z;
            soft += bx[i] * by[j] * (0.2126f * p.x + 0.7152f * p.y + 0.0722f * p.z);
        }
    }
    // the light's detail for all three, so colours do not fringe; all of it from 1.5 times the size on, none at 1
    const float more = 0.6f * clamp01(2.f * ((float)H / h - 1.f)) * (0.2126f * R + 0.7152f * G + 0.0722f * B - soft);
    return make_float4(up_held(R + more, lx, hx), up_held(G + more, ly, hy), up_held(B + more, lz, hz), 255.f);
}
"""

_SRC = HELPERS + SHARP + r"""
extern "C" __global__
void upsample(const uchar4* __restrict__ src, uchar4* __restrict__ dst, const int w, const int h, const int W, const int H)
{
    const int x = blockIdx.x * blockDim.x + threadIdx.x, y = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= W || y >= H) return;
    dst[y * W + x] = pack(sharp_up(src, x, y, w, h, W, H));
}
"""


def internal_size(ctx, render_scale: float) -> tuple[int, int]:
    return (max(16, int(round(ctx.width * render_scale / 2)) * 2), max(16, int(round(ctx.height * render_scale / 2)) * 2))


def present(ctx, buf, out) -> None:
    """Copy or scale up the internal buffer ``buf`` (h, w, 4) into ``out`` (H, W, 4)."""
    h, w = buf.shape[:2]
    if (w, h) == (ctx.width, ctx.height):
        ctx.cp.copyto(out, buf)
        return
    k = raw_module(_SRC).get_function("upsample")
    launch_2d(k, ctx.width, ctx.height, (buf, out, np.int32(w), np.int32(h), np.int32(ctx.width), np.int32(ctx.height)))
