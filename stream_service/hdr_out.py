"""The drawn picture as an HDR screen gets it: RGBA (sRGB codes, 8 bits) -> P010, PQ in BT.2020 (docs/AQUARIUM.md, "HDR").

SDR white is 203 nits and nothing below about half of it is touched, so an HDR screen shows the picture an SDR one shows. What is
bright gets more light, by what the scene says of itself (``plugins.base.Source.hdr``):

* ``lift`` (a generated scene): up to twice the light at white, for sparks and glows; none of it where most of the picture is bright
  (a page of music stays paper);
* ``film`` (the aquarium): its SDR picture is its HDR one through a known curve (plugins/_lib/aquarium_hdr.py), so this is that curve back;
* ``none`` (art, photographs, film): as it is, and dark as an ordinary screen shows it (a power of 2.2, which the TV's own PC puts the
  page's still through; sRGB's curve is six times that light at the codes a picture has under the night's mask), so nothing changes where
  the page's own picture and ours change places (owner, 27 Dec: the art changed colour as the painting began to rise);
* a map (``Source.hdr_more``): the scene drew how much more light each pixel has (plugins/_lib/hdr_light.py). It holds only for its own whole
  picture, so it comes up as the scene comes to be alone on the screen, and goes as something starts to move it.
"""
from __future__ import annotations

import math
from typing import Any, Optional

import numpy as np

from .plugins._lib.cuda import launch_2d
from .plugins._lib.hdr_light import MAP

WHITE = 203.0               # nits
LIFT = 1.0                  # doublings of light at white
RISE_S, FALL_S = 1.5, 0.4   # the map's coming and going
EASE_S = 0.25               # from one scene's curve to the next one's
N_PQ = 2048

_SRC = MAP + f"#define N_PQ {N_PQ}\n" + r"""
#define DB_RANGE_ 2.911f      // gpu.py's DB_RANGE and DB_TH, in the picture's own codes
#define DB_TH_ 1.863f
__device__ __forceinline__ float clamp1(const float v) { return fminf(fmaxf(v, 0.f), 1.f); }
__device__ __forceinline__ float pq(const float* __restrict__ t, const float light) {      // 1: 10000 nits, by its fourth root
    const float f = fminf(sqrtf(sqrtf(fmaxf(light, 0.f))), 1.f) * (N_PQ - 1);
    const int i = min((int)f, N_PQ - 2);
    return t[i] + (t[i + 1] - t[i]) * (f - i);
}
__device__ __forceinline__ float at(const float* __restrict__ t, const float code) {       // a table of 256
    const float f = fminf(fmaxf(code, 0.f), 255.f);
    const int i = min((int)f, 254);
    return t[i] + (t[i + 1] - t[i]) * (f - i);
}
__device__ __forceinline__ float light_of(const float* __restrict__ lin, const float code, const float tone) {   // 256 of 2.2, then sRGB's
    const float a = tone < 1.f ? at(lin, code) : 0.f, b = tone > 0.f ? at(lin + 256, code) : 0.f;
    return a + tone * (b - a);
}
__device__ __forceinline__ float noise(const int x, const int y, const int f) {
    const float a = 0.06711056f * (x + 5.588238f * f) + 0.00583715f * (y + 5.588238f * f), b = 52.9829189f * (a - floorf(a));
    return b - floorf(b);
}
__device__ __forceinline__ unsigned short hold(const float code, const float n) {
    return (unsigned short)((int)fminf(fmaxf(floorf(code + n), 0.f), 1023.f) << 6);
}

// How much of the picture is bright: 1 (little) to 0. `cells`: the debanding's, .x their mean code.
extern "C" __global__
void hdr_mean(const float2* __restrict__ cells, const int CW, const int CH, float* sum)
{
    const int x = blockIdx.x * blockDim.x + threadIdx.x, y = blockIdx.y * blockDim.y + threadIdx.y;
    if (x < CW && y < CH) atomicAdd(sum, cells[y * CW + x].x * (1.f / 255.f));
}
extern "C" __global__
void hdr_room(float* s, const int n, const float a)
{
    if (blockIdx.x || threadIdx.x) return;
    const float t = clamp1((s[0] / n - 0.35f) / 0.25f);
    s[1] += (1.f - t * t * (3.f - 2.f * t) - s[1]) * a;
    s[0] = 0.f;
}

// The frame to lay things over: alpha 255 is "the picture", 0 the panel's own light (hud_rgba).
extern "C" __global__
void hdr_over(const unsigned int* __restrict__ in, unsigned int* __restrict__ out, const int W, const int H)
{
    const int x = blockIdx.x * blockDim.x + threadIdx.x, y = blockIdx.y * blockDim.y + threadIdx.y;
    if (x < W && y < H) out[y * W + x] = in[y * W + x] | 0xFF000000u;
}

// One thread to a chroma sample: its four pixels.
// more: the scene's map (w x h, `flip`: mirrored), `up` of it; lift: doublings of light over the root of the light, by the brightest channel (`by` 1) or
// the light (0); s[1]: hdr_room's; over: alpha counts; mask: the frame whose alpha is the scene's share of the pixel (or null); level: the room's brightness, put on the code values as for an SDR screen.
extern "C" __global__
void hdr_p010(const uchar4* __restrict__ rgba, unsigned short* __restrict__ out, const int W, const int H,
              const uchar4* __restrict__ more, const int w, const int h, const int flip, const float up,
              const float* __restrict__ lin, const float* __restrict__ code, const float* __restrict__ lift, const float by,
              const float* __restrict__ s, const int over, const uchar4* __restrict__ mask, const float tone, const float level, const float white, const int frame,
              const float2* __restrict__ cells, const float* __restrict__ smooth, const int C, const int CW, const int CH)
{
    const int cx = blockIdx.x * blockDim.x + threadIdx.x, cy = blockIdx.y * blockDim.y + threadIdx.y;
    if (cx >= W / 2 || cy >= H / 2) return;
    // debanding, as the SDR stream's (gpu.py, rgba_to_nv12): towards the smooth cells around, where there is nothing but a slope
    const float gx = (2.f * cx + 1.f) / C - 0.5f, gy = (2.f * cy + 1.f) / C - 0.5f;
    const int ix = min(max((int)floorf(gx), 0), CW - 1), iy = min(max((int)floorf(gy), 0), CH - 1);
    const int jx = min(ix + 1, CW - 1), jy = min(iy + 1, CH - 1);
    const float ax = clamp1(gx - ix), ay = clamp1(gy - iy);
    const float rg = fmaxf(fmaxf(cells[iy * CW + ix].y, cells[iy * CW + jx].y), fmaxf(cells[jy * CW + ix].y, cells[jy * CW + jx].y));
    const float sm = (1.f - ay) * ((1.f - ax) * smooth[iy * CW + ix] + ax * smooth[iy * CW + jx])
                   + ay * ((1.f - ax) * smooth[jy * CW + ix] + ax * smooth[jy * CW + jx]);
    const float wr = 1.f - clamp1((rg - 0.6f * DB_RANGE_) / (0.4f * DB_RANGE_));
    const float room = 1.f + by * (s[1] - 1.f);
    float sr = 0.f, sg = 0.f, sb = 0.f;
    for (int j = 0; j < 2; ++j) for (int i = 0; i < 2; ++i) {
        const int x = 2 * cx + i, y = 2 * cy + j;
        const uchar4 p = rgba[(size_t)y * W + x];
        const float l = 0.2126f * p.x + 0.7152f * p.y + 0.0722f * p.z, d = fabsf(l - sm);
        const float to = wr > 0.f ? wr * (1.f - clamp1((d - 0.6f * DB_TH_) / (0.4f * DB_TH_))) * (sm - l) : 0.f;
        const float A = over ? p.w * (1.f / 255.f) : 1.f, lv = 1.f + A * (level - 1.f);
        const float M = mask ? A * mask[(size_t)y * W + x].w * (1.f / 255.f) : A, T = 1.f - A + tone * M;      // (a panel is as the engine draws it)
        float r = light_of(lin, p.x + to, T), g = light_of(lin, p.y + to, T), b = light_of(lin, p.z + to, T), k = 0.f;
        const float light = 0.2126f * r + 0.7152f * g + 0.0722f * b, most = fmaxf(r, fmaxf(g, b));
        if (most > 0.45f) k = room * at(lift, 255.f * sqrtf(light + by * (most - light)));
        // (dimmed first and lifted after: up there the codes are a power of the light, so it comes to the same)
        if (lv < 0.9995f) { r = light_of(lin, lv * (p.x + to), T); g = light_of(lin, lv * (p.y + to), T); b = light_of(lin, lv * (p.z + to), T); }
        float kr = k, kg = k, kb = k;
        if (up > 0.f) {
            const float fx = (x + 0.5f) * w / W - 0.5f, fy = (y + 0.5f) * h / H - 0.5f;
            const int x0 = (int)floorf(fx), y0 = (int)floorf(fy);
            const float tx = fx - x0, ty = fy - y0;
            int xa = min(max(x0, 0), w - 1), xb = min(max(x0 + 1, 0), w - 1);
            if (flip) { xa = w - 1 - xa; xb = w - 1 - xb; }
            const int ya = min(max(y0, 0), h - 1) * w, yb = min(max(y0 + 1, 0), h - 1) * w;
            const uchar4 m = more[ya + xa], n = more[ya + xb], q = more[yb + xa], v = more[yb + xb];
            const float wa = (1.f - tx) * (1.f - ty), wb = tx * (1.f - ty), wc = (1.f - tx) * ty, wd = tx * ty;
            kr += up * ((wa * m.x + wb * n.x + wc * q.x + wd * v.x - 102.f) / 51.f - k);
            kg += up * ((wa * m.y + wb * n.y + wc * q.y + wd * v.y - 102.f) / 51.f - k);
            kb += up * ((wa * m.z + wb * n.z + wc * q.z + wd * v.z - 102.f) / 51.f - k);
        }
        if (kr != 0.f || kg != 0.f || kb != 0.f) {
            r = fmaxf((r + MAP_E) * exp2f(M * kr) - MAP_E, 0.f);
            g = fmaxf((g + MAP_E) * exp2f(M * kg) - MAP_E, 0.f);
            b = fmaxf((b + MAP_E) * exp2f(M * kb) - MAP_E, 0.f);
        }
        const float R = pq(code, white * (0.627403896f * r + 0.329283039f * g + 0.043313066f * b));
        const float G = pq(code, white * (0.069097289f * r + 0.919540395f * g + 0.011362316f * b));
        const float B = pq(code, white * (0.016391439f * r + 0.088013308f * g + 0.895595253f * b));
        out[(size_t)y * W + x] = hold(64.f + 876.f * (0.2627f * R + 0.6780f * G + 0.0593f * B), noise(x, y, frame & 63));
        sr += R; sg += G; sb += B;
    }
    sr *= 0.25f; sg *= 0.25f; sb *= 0.25f;
    const float Y = 0.2627f * sr + 0.6780f * sg + 0.0593f * sb;
    unsigned short* uv = out + (size_t)H * W + (size_t)cy * W + 2 * cx;
    uv[0] = hold(512.f + 896.f * (sb - Y) / 1.8814f, noise(cx + 17, cy, frame & 63));
    uv[1] = hold(512.f + 896.f * (sr - Y) / 1.4746f, noise(cx + 41, cy, frame & 63));
}
"""


def _lin() -> np.ndarray:
    e = np.arange(256) / 255.0
    return np.concatenate((e ** 2.2, np.where(e <= 0.04045, e / 12.92, ((e + 0.055) / 1.055) ** 2.4)))


def curves() -> dict[str, tuple[np.ndarray, float, float]]:
    """name -> (doublings of light, over 256 steps of the light's root, whether it is the brightest channel's (1) or the whole light's (0),
    how the codes are read: 0 as a page's picture (2.2), 1 as sRGB)."""
    from .plugins._lib import aquarium_hdr as aq
    lin = np.linspace(0, 1, 256) ** 2
    t = np.clip((lin - 0.5) / 0.5, 0, 1)
    _, back, top = aq.tables()
    hdr = np.linspace(0, top, len(back))
    sdr = np.maximum.accumulate(hdr * back)
    first = np.concatenate(([True], np.diff(sdr) > 1e-7))               # (it is flat where SDR is at its end)
    film = np.interp(lin, sdr[first], hdr[first])
    film = np.log2(np.maximum(film, 1e-6) / np.maximum(lin, 1e-6))
    film[lin <= aq.KNEE] = 0.0
    return {"none": (np.zeros(256), 1.0, 0.0), "lift": (LIFT * t * t * (3 - 2 * t), 1.0, 1.0), "film": (np.maximum(film, 0.0), 0.0, 1.0)}


class HdrOut:
    """Render thread. ``over()`` where something is laid on the picture, then ``draw()``."""

    def __init__(self, ctx: Any) -> None:
        from .gpu import raw_module
        cp = self.cp = ctx.cp
        self.w, self.h, self.kernels = ctx.width, ctx.height, ctx.kernels
        mod = raw_module(_SRC)
        self.k_draw, self.k_over = mod.get_function("hdr_p010"), mod.get_function("hdr_over")
        self.k_mean, self.k_room = mod.get_function("hdr_mean"), mod.get_function("hdr_room")
        y = np.linspace(0.0, 1.0, N_PQ) ** (4 * 0.1593017578125)
        self.lin = cp.asarray(_lin().astype(np.float32))
        self.code = cp.asarray((((0.8359375 + 18.8515625 * y) / (1.0 + 18.6875 * y)) ** 78.84375).astype(np.float32))
        self.state = cp.asarray(np.array([0.0, 1.0], np.float32))
        self.curves = curves()
        self.now, self.by, self.tone = self.curves["none"][0].copy(), 1.0, 0.0
        self.table, self.sent = cp.asarray(self.now.astype(np.float32)), self.now.copy()
        self.more: Optional[tuple] = None
        self.up, self.frames = 0.0, 0
        self.laid = cp.empty((self.h, self.w), cp.uint32)

    def over(self, rgba: Any) -> Any:
        """A copy of the frame to lay things on (the frame itself stays clean), as rows of 32 bit pixels."""
        launch_2d(self.k_over, self.w, self.h, (rgba, self.laid, np.int32(self.w), np.int32(self.h)))
        return self.laid.reshape(-1)

    def follow(self, want: Optional[tuple[np.ndarray, float, float]], more: Optional[tuple], dt: float, snap: bool = False) -> None:
        """``want``: the curve of what is on screen (None: as it was); ``more``: the map of the one scene that is all of it."""
        dt = max(0.0, dt)
        if want is not None:
            a = 1.0 if snap or not self.frames else 1.0 - math.exp(-dt / EASE_S)
            self.now += (want[0] - self.now) * a
            self.by += (want[1] - self.by) * a
            self.tone += (want[2] - self.tone) * a
        if more is not None:
            if self.more is not None and more[0] is not self.more[0]:
                self.up = 0.0                       # another scene's
            self.more, self.up = more, 1.0 if snap else min(1.0, self.up + dt / RISE_S)
        elif self.more is not None:
            self.up = 0.0 if snap else max(0.0, self.up - dt / FALL_S)
            if self.up <= 0.0:
                self.more = None

    def draw(self, rgba: Any, out: Any, level: float, dt: float, laid: bool = False, masked: bool = False) -> None:
        """``laid``: draw what ``over()`` gave instead of ``rgba``; ``masked``: ``rgba``'s alpha is how much of the pixel is the scene."""
        i, f, w, h = np.int32, np.float32, self.w, self.h
        pic = self.laid if laid else rgba
        if np.abs(self.now - self.sent).max() > 1e-3:
            self.table, self.sent = self.cp.asarray(self.now.astype(np.float32)), self.now.copy()
        cells, smooth, c, cw, ch = self.kernels.deband(pic, w, h)
        launch_2d(self.k_mean, cw, ch, (cells, i(cw), i(ch), self.state))
        self.k_room((1, 1, 1), (1, 1, 1), (self.state, i(cw * ch), f(1.0 if not self.frames else 1.0 - math.exp(-max(0.0, dt) / 0.5))))
        m = self.more
        k = self.up * self.up * (3.0 - 2.0 * self.up)
        launch_2d(self.k_draw, w // 2, h // 2,
                  (pic, out, i(w), i(h), m[0] if m else np.uint64(0), i(m[1] if m else 0), i(m[2] if m else 0), i(bool(m and m[3])), f(k if m else 0.0),
                   self.lin, self.code, self.table, f(self.by), self.state, i(laid), rgba if masked else np.uint64(0), f(self.tone), f(level), f(WHITE / 10000.0), i(self.frames & 63),
                   cells, smooth, i(c), i(cw), i(ch)))
        self.frames += 1
