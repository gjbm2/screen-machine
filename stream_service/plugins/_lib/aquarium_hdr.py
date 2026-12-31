"""The aquarium's HDR pictures (PQ, BT.2020, 10 bits) back to the SDR ones they were made from, on the GPU, for everything that is
drawn on or mixed with them (docs/AQUARIUM.md, "HDR").

The engine makes an HDR picture from its SDR one (aquarium/unreal, SMHdr.usf): the same up to a knee, and past it the same colour
with more light. So this is that curve backwards, by the light alone. It is exact for a neutral picture; a strong colour past the
knee comes back a little lighter or darker than the engine's own SDR, for there the light's rise depends on the colour as well.
"""
from __future__ import annotations

import math

import numpy as np

WHITE, PEAK = 203.0, 1000.0             # nits, as the engine draws (SMHdr.h)
KNEE, OVER, POWER = 0.6, 0.45, 1.0      # its curve
SLOPE, TOE, SHOULDER, WHITE_CLIP = 0.88, 0.55, 0.26, 0.04       # Unreal's film curve, which no scene of ours changes
N_PQ, N_BACK = 4096, 2048

_SRC = r"""
// One thread to a chroma sample: its four pixels. Planes of 16 bits with the 10 in the high ones.
__device__ __forceinline__ float at(const float* t, const float x, const int n) {
    const float f = fminf(fmaxf(x, 0.f), 1.f) * (n - 1);
    const int i = min((int)f, n - 2);
    return t[i] + (t[i + 1] - t[i]) * (f - i);
}
__device__ __forceinline__ float enc(const float v) {
    return v <= 0.0031308f ? 12.92f * v : 1.055f * powf(v, 1.f / 2.4f) - 0.055f;
}
__device__ __forceinline__ float dec(const float v) {
    return v <= 0.04045f ? v / 12.92f : powf((v + 0.055f) / 1.055f, 2.4f);
}
__device__ __forceinline__ float noise(const int x, const int y) {
    const float f = 0.06711056f * x + 0.00583715f * y, g = 52.9829189f * (f - floorf(f));
    return g - floorf(g);
}
extern "C" __global__
void aq_to_sdr(const unsigned char* __restrict__ yp, const int ys, const unsigned char* __restrict__ cp, const int cs,
               const int sw, const int sh, unsigned char* __restrict__ out, const int os, const int w, const int h,
               const float* __restrict__ light, const int nl, const float* __restrict__ back, const int nb,
               const float top, const float gain)
{
    const int cx = blockIdx.x * blockDim.x + threadIdx.x, cy = blockIdx.y * blockDim.y + threadIdx.y;
    if (cx >= w / 2 || cy >= h / 2) return;
    const int cw = sw / 2, ch = sh / 2;
    const float kx = (float)sw / w, ky = (float)sh / h;     // 1 but where the stream is larger than what is drawn on
    const float k = 1.f / 65472.f;                      // 1023 << 6
    float su = 0.f, sv = 0.f;
    for (int j = 0; j < 2; ++j) {
        const int y = 2 * cy + j;
        const float sy = (y + 0.5f) * ky - 0.5f, hy = 0.5f * (sy + 0.5f) - 0.5f;    // chroma stands between the rows ...
        const int y0 = (int)floorf(sy), c0 = (int)floorf(hy);
        const float ty = sy - y0, sv0 = hy - c0;
        const unsigned short* a = (const unsigned short*)(cp + min(max(c0, 0), ch - 1) * cs);
        const unsigned short* b = (const unsigned short*)(cp + min(max(c0 + 1, 0), ch - 1) * cs);
        const unsigned short* l = (const unsigned short*)(yp + min(max(y0, 0), sh - 1) * ys);
        const unsigned short* q = (const unsigned short*)(yp + min(max(y0 + 1, 0), sh - 1) * ys);
        for (int i = 0; i < 2; ++i) {
            const float sx = (2 * cx + i + 0.5f) * kx - 0.5f, hx = 0.5f * sx;       // ... on the even columns
            const int x0 = (int)floorf(sx), d0 = (int)floorf(hx);
            const float tx = sx - x0, su0 = hx - d0;
            const int m = 2 * min(max(d0, 0), cw - 1), n = 2 * min(max(d0 + 1, 0), cw - 1);
            const int p0 = min(max(x0, 0), sw - 1), p1 = min(max(x0 + 1, 0), sw - 1);
            const float u = k * ((1.f - sv0) * ((1.f - su0) * a[m] + su0 * a[n]) + sv0 * ((1.f - su0) * b[m] + su0 * b[n]));
            const float v = k * ((1.f - sv0) * ((1.f - su0) * a[m + 1] + su0 * a[n + 1]) + sv0 * ((1.f - su0) * b[m + 1] + su0 * b[n + 1]));
            const float Y = (k * ((1.f - ty) * ((1.f - tx) * l[p0] + tx * l[p1]) + ty * ((1.f - tx) * q[p0] + tx * q[p1])) - 64.f / 1023.f)
                            * (1023.f / 876.f);
            const float U = (u - 512.f / 1023.f) * (1023.f / 896.f), V = (v - 512.f / 1023.f) * (1023.f / 896.f);
            const float r = at(light, Y + 1.4746f * V, nl), g = at(light, Y - 0.16455f * U - 0.57135f * V, nl);
            const float c = at(light, Y + 1.8814f * U, nl);
            float R = 1.660491f * r - 0.587641f * g - 0.072850f * c;            // BT.2020 to BT.709
            float G = -0.124550f * r + 1.132900f * g - 0.008349f * c;
            float B = -0.018151f * r - 0.100579f * g + 1.118730f * c;
            R = fmaxf(R, 0.f); G = fmaxf(G, 0.f); B = fmaxf(B, 0.f);
            if (gain < 0.9995f) { R = dec(enc(R) / gain); G = dec(enc(G) / gain); B = dec(enc(B) / gain); }
            const float s = at(back, (0.2126f * R + 0.7152f * G + 0.0722f * B) / top, nb);
            R = enc(fminf(R * s, 1.f)); G = enc(fminf(G * s, 1.f)); B = enc(fminf(B * s, 1.f));
            const float L = 0.2126f * R + 0.7152f * G + 0.0722f * B;
            out[y * os + 2 * cx + i] = (unsigned char)(16.f + 219.f * L + noise(2 * cx + i, y));
            if (i == 0) { su += 0.5f * (B - L) / 1.8556f; sv += 0.5f * (R - L) / 1.5748f; }
        }
    }
    unsigned char* o = out + (h + cy) * os + 2 * cx;
    o[0] = (unsigned char)(128.f + 224.f * su + noise(cx + 17, cy));
    o[1] = (unsigned char)(128.f + 224.f * sv + noise(cx + 41, cy));
}
"""


def film(log_light: np.ndarray) -> np.ndarray:
    """Unreal's film curve on one channel: log10 of the light -> display light (SMHdr.usf's Film)."""
    ts, ss = 1 - TOE, 1 + WHITE_CLIP - SHOULDER
    b = .18 / ts - 1
    toe_at = math.log10(.18) - .5 * math.log((1 + b) / (1 - b)) * (ts / SLOPE)
    straight = (1 - TOE) / SLOPE - toe_at
    shoulder_at = SHOULDER / SLOPE - straight
    line = SLOPE * (log_light + straight)
    low = np.where(log_light < toe_at, 2 * ts / (1 + np.exp(-2 * SLOPE / ts * (log_light - toe_at))), line)
    high = np.where(log_light > shoulder_at, 1 + WHITE_CLIP - 2 * ss / (1 + np.exp(2 * SLOPE / ss * (log_light - shoulder_at))), line)
    t = np.clip((log_light - toe_at) / (shoulder_at - toe_at), 0, 1)
    if shoulder_at < toe_at:
        t = 1 - t
    return low + (high - low) * (3 - 2 * t) * t * t


def opened(log_light: np.ndarray, peak: float = PEAK / WHITE) -> np.ndarray:
    """The same with the engine's HDR end (``log_light``: even steps, rising)."""
    sdr = film(log_light)
    k = int(np.searchsorted(sdr, KNEE))
    ln, step = np.log(np.maximum(sdr, 1e-9)), log_light[1] - log_light[0]
    first = (ln[k] - ln[k - 1]) / step / math.log(10)
    out, top, y = sdr.copy(), math.log(peak), ln[k]
    span = top - y
    for i in range(k + 1, len(sdr)):
        u = min((log_light[i] - log_light[k]) / OVER, 1)
        steep = first + (POWER - first) * u * u * (3 - 2 * u)
        y += steep * (1 - (1 - max((top - y) / span, 0)) ** 2.5) * step * math.log(10)
        out[i] = math.exp(y)
    return out


def tables() -> tuple[np.ndarray, np.ndarray, float]:
    """(PQ code -> light, 1 is SDR white; HDR light -> what to multiply it by for SDR; the light at that table's end)."""
    e = np.linspace(0, 1, N_PQ) ** (1 / 78.84375)
    light = 10000 * (np.maximum(e - .8359375, 0) / (18.8515625 - 18.6875 * e)) ** (1 / .1593017578125) / WHITE
    x = np.linspace(-3, 3, 24001)
    sdr, hdr = film(x), opened(x)
    top = float(hdr[-1])
    at = np.linspace(0, top, N_BACK)
    back = np.where(at <= KNEE, 1.0, np.interp(at, hdr, np.minimum(sdr, 1.0)) / np.maximum(at, 1e-6))
    return light.astype(np.float32), back.astype(np.float32), top


def row_bytes(a: dict, width: int) -> int:
    """From one row of a 16 bit plane to the next. PyNvVideoCodec counts strides in samples there, not in bytes (its last one is 1)."""
    s = a.get("strides")
    return 2 * width if not s else int(s[0]) * (2 if s[-1] == 1 else 1)


class ToSdr:
    """The planes the decoder gives -> a slot (NV12, BT.709)."""

    def __init__(self, cp) -> None:
        from stream_service.gpu import raw_module
        light, back, self.top = tables()
        self.cp, self.light, self.back = cp, cp.asarray(light), cp.asarray(back)
        self.run = raw_module(_SRC).get_function("aq_to_sdr")

    def __call__(self, planes, w: int, h: int, slot, gain: float, stream) -> None:
        """``w``, ``h``: the stream's. The slot may be smaller."""
        cp, at = self.cp, []
        for plane, rows in zip(planes, (h, h // 2)):
            a = plane.__cuda_array_interface__
            if a["shape"][0] < rows or a["typestr"][1:] != "u2":
                raise ValueError(f"an HDR picture's plane of {a['shape'][0]} rows of {a['typestr']}")
            at += [cp.uint64(a["data"][0]), cp.int32(row_bytes(a, w))]
        self.run(((slot.w // 2 + 31) // 32, (slot.h // 2 + 7) // 8, 1), (32, 8, 1),
                 (*at, cp.int32(w), cp.int32(h), slot.arr, cp.int32(slot.pitch), cp.int32(slot.w), cp.int32(slot.h), self.light, cp.int32(N_PQ),
                  self.back, cp.int32(N_BACK), cp.float32(self.top), cp.float32(gain)), stream=stream)
