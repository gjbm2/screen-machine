"""Aquarium: a living tank seen through this screen. The reef is simulated by the aquarium service and drawn by
Unreal; this scene shows its video.

Source: Original
Author: smfx (screen-machine)
License: MIT
license_class: permissive

docs/AQUARIUM.md is the whole of it: sections 4 (the service's socket) and 5 (what is on screen when) are the ones
that bind here. ``_lib/aquarium_feed.py`` receives and decodes; a screen showing this scene is what starts the engine,
which takes a while, so the scene opens on a **loading** state (owner, 24 Dec 2026: never an empty, motionless picture): dim
moving water, what is loading, and how far it is. The tank fades up only when its pictures are really going: a good second
of them without a gap. If the pictures stop, the last one holds for three seconds and then sinks back into the loading state.
A picture made for no screen (a thumbnail) shows the **poster**, a screen's last good frame.

One kernel draws a frame straight from the NV12 pictures: a cubic upscale (the engine draws smaller than the screen)
with adaptive sharpening, the loading water, the crossfade and a static dither.

Macros: the tank does not follow the music. ``energy`` and ``speed`` are how strongly and how fast the light moves
while it loads. ``daylight`` is the time of day on the reef and goes to the service: 1 a bright morning, 0.7 noon, then golden
afternoon and dusk to 0, a moonlit night; with ``time`` on auto it follows the clock on the wall instead. A picture made for no screen (a thumbnail) never
connects.
"""
from __future__ import annotations

import logging
import math
import pathlib
import threading
import time
from typing import Any, Optional

import numpy as np

import smconfig
from stream_service.gpu import raw_module
from stream_service.plugins._lib import aquarium_feed as af
from stream_service.plugins._lib.cuda import HELPERS, launch_2d
from stream_service.plugins._lib.params import enum, num, standard_scene_params
from stream_service.plugins._lib.portal import Portal
from stream_service.plugins.base import Source

log = logging.getLogger("stream_service.plugins.aquarium")

SETUP_WAIT_S = 1.0          # a warm engine: the first frame on screen is live
STALE_S = 0.25              # no new picture for this long: holding
HOLD_S = 3.0                # ... and for this long: lost
FADE_LIVE_S, FADE_BACK_S = 2.0, 0.5    # loading to live; a held picture to live again
FADE_LOST_S = 1.5           # a held picture sinking into the loading state
UNEVEN_COVERED_S = 2.0      # ... and after this long behind a cover, where a late picture is not seen
UNEVEN_S = 6.0              # pictures that come, but never evenly for a whole second, are shown after this long
LABEL_AFTER_S, LABEL_IN_S = 0.8, 0.8   # a tank that is there at once never says that it is loading
DIM = 0.36                  # the loading water beside the poster's: the tank comes up out of the dark, by day and by night
TEXT_W = 0.0104             # the words' size, of the picture's width (the size of the art's own captions)
SHARPEN = 0.6               # at 1.5x and more; none at 1:1
FALLBACK_RGB = (6, 62, 96)
EXHIBITS = pathlib.Path(af.protocol.__file__).resolve().parents[1] / "exhibits"
FRAMED_S = 0.8               # the window's edge comes in over this, if the first pictures were drawn without it
DARK = {"jellies": 0.1}     # as DIM, for a scene with no sun in it: nearly black water
OUTDOOR = {"reef"}          # seen from a house under the sea: a window's edge is drawn round these

_SRC = HELPERS + r"""
struct Img { const unsigned char* y; int w, h, pitch; };

// Catmull-Rom, and the cubic B-spline: the same taps blurred.
__device__ __forceinline__ float cr(float x) {
    x = fabsf(x);
    return x < 1.f ? (1.5f * x - 2.5f) * x * x + 1.f : x < 2.f ? ((-0.5f * x + 2.5f) * x - 4.f) * x + 2.f : 0.f;
}
__device__ __forceinline__ float bs(float x) {
    x = fabsf(x);
    return x < 1.f ? (0.5f * x - 1.f) * x * x + 2.f / 3.f : x < 2.f ? (2.f - x) * (2.f - x) * (2.f - x) / 6.f : 0.f;
}

// Luma at (sx, sy), pixel centres on integers. `k` source pixels per output pixel when that is over 1: the filter
// widens with it, so a smaller screen does not shimmer. Sharpening is cubic minus B-spline, held to just past the
// four pixels around the point: crisp edges without halos.
__device__ float luma_at(const Img m, const float sx, const float sy, const float k, const float sharp) {
    const int T = k > 1.f ? min(4, (int)ceilf(2.f * k)) : 2;
    const int x0 = (int)floorf(sx), y0 = (int)floorf(sy);
    float wx[8], bx[8], c = 0.f, b = 0.f, cw = 0.f, bw = 0.f, lo = 255.f, hi = 0.f;
    const float r = 1.f / k;
    for (int i = 0; i < 2 * T; ++i) { const float d = (x0 - T + 1 + i - sx) * r; wx[i] = cr(d); bx[i] = bs(d); }
    for (int j = 0; j < 2 * T; ++j) {
        const float d = (y0 - T + 1 + j - sy) * r, wy = cr(d), by = bs(d);
        const unsigned char* row = m.y + min(max(y0 - T + 1 + j, 0), m.h - 1) * m.pitch;
        const bool inner_y = j == T - 1 || j == T;
        for (int i = 0; i < 2 * T; ++i) {
            const float v = row[min(max(x0 - T + 1 + i, 0), m.w - 1)];
            c += wy * wx[i] * v; cw += wy * wx[i];
            b += by * bx[i] * v; bw += by * bx[i];
            if (inner_y && (i == T - 1 || i == T)) { lo = fminf(lo, v); hi = fmaxf(hi, v); }
        }
    }
    c /= cw; b /= bw;
    const float slack = 0.12f * (hi - lo) + 1.f;
    return fminf(fmaxf(c + sharp * (c - b), lo - slack), hi + slack);
}

// Chroma for luma position (sx, sy): on the even columns, between the rows. Cubic: strong colours keep clean edges at
// twice the scale of the luma.
__device__ float2 chroma_at(const Img m, const float sx, const float sy) {
    const int cw = m.w / 2, ch = m.h / 2;
    const float fx = sx * 0.5f, fy = (sy + 0.5f) * 0.5f - 0.5f;
    const int x0 = (int)floorf(fx), y0 = (int)floorf(fy);
    const unsigned char* uv = m.y + m.h * m.pitch;
    float wx[4], u = 0.f, v = 0.f;
    for (int i = 0; i < 4; ++i) wx[i] = cr(x0 - 1 + i - fx);
    for (int j = 0; j < 4; ++j) {
        const float wy = cr(y0 - 1 + j - fy);
        const unsigned char* row = uv + min(max(y0 - 1 + j, 0), ch - 1) * m.pitch;
        for (int i = 0; i < 4; ++i) {
            const int x = 2 * min(max(x0 - 1 + i, 0), cw - 1);
            u += wy * wx[i] * row[x]; v += wy * wx[i] * row[x + 1];
        }
    }
    return make_float2(u - 128.f, v - 128.f);
}

// The picture at output pixel (px, py), filling the frame (a different shape is cropped, never barred). BT.709
// limited. 0..255.
__device__ float3 picture(const Img m, const float px, const float py, const int W, const int H, const float sharpen) {
    const float k = fminf((float)m.w / W, (float)m.h / H);
    const float sx = (px + 0.5f - 0.5f * W) * k + 0.5f * m.w - 0.5f;
    const float sy = (py + 0.5f - 0.5f * H) * k + 0.5f * m.h - 0.5f;
    const float sharp = sharpen * clamp01((1.f / k - 1.f) * 2.f);
    const float l = (255.f / 219.f) * (luma_at(m, sx, sy, fmaxf(k, 1.f), sharp) - 16.f);
    const float2 c = chroma_at(m, sx, sy);
    const float s = 255.f / 224.f;
    return make_float3(l + 1.5748f * s * c.y, l - 0.18732f * s * c.x - 0.46812f * s * c.y, l + 1.8556f * s * c.x);
}

// Distance squared to the nearest of a field of wandering points.
__device__ float cells(const float x, const float y, const float t, const unsigned int seed) {
    const int cx = (int)floorf(x), cy = (int)floorf(y);
    float best = 4.f;
    for (int j = -1; j <= 1; ++j) for (int i = -1; i <= 1; ++i) {
        const float a = hash1(cx + i, cy + j, seed), b = hash1(cx + i, cy + j, seed + 1u);
        const float dx = i + 0.5f + 0.42f * sinf(t * (0.6f + 0.5f * b) + 6.283f * a) - (x - cx);
        const float dy = j + 0.5f + 0.42f * sinf(t * (0.6f + 0.5f * a) + 6.283f * b) - (y - cy);
        best = fminf(best, dx * dx + dy * dy);
    }
    return best;
}
// Sunlight focused by a moving surface: a net of soft bright lines, where two such fields are both far from any
// point. 0..1.
__device__ float caustic(float x, float y, const float t) {
    const float wx = vnoise(x * 0.8f + 0.2f * t, y * 0.8f, 11u) - 0.5f;
    const float wy = vnoise(x * 0.8f, y * 0.8f - 0.2f * t, 12u) - 0.5f;
    x += 0.9f * wx; y += 0.9f * wy;
    const float n = clamp01(1.5f * fminf(cells(x, y, t, 13u), cells(0.73f * x + 5.f, 0.73f * y + 3.f, 0.8f * t, 15u)));
    return n * sqrtf(n) * (0.5f + vnoise(x * 0.35f - 0.1f * t, y * 0.35f, 17u));
}

// The underside of the surface: bright sky through the slopes of small waves that ride on long ones.
__device__ float ripples(const float x, const float y, const float t) {
    const float a = vnoise(x * 0.5f + 0.25f * t, y * 0.5f + 0.15f * t, 61u);
    const float b = vnoise(x * 1.3f - 0.4f * t + 2.f * a, y * 1.3f + 0.3f * t, 62u);
    const float c = vnoise(x * 3.1f + 0.5f * t + 2.f * b, y * 3.1f - 0.6f * t, 63u);
    return smooth(0.42f, 0.95f, 0.45f * a + 0.45f * b + 0.25f * c);
}

// Shafts of sun from above the frame, leaning, wandering, gone by the bottom. u across in frame heights, v down 0..1.
__device__ float shafts(const float u, const float v, const float t) {
    const float a = (u - 0.35f) / (v + 0.9f);            // they spread from a point above the glass
    const float n = vnoise(a * 7.f + t * 0.10f, t * 0.13f, 21u) * vnoise(a * 17.f - t * 0.16f, t * 0.19f + 5.f, 22u);
    return smooth(0.18f, 0.75f, n) * expf(-1.6f * v);
}

// Specks hanging in the water: one to a cell, drifting, some out of focus.
__device__ float specks(const float u, const float v, const float t, const float across, const unsigned int seed) {
    const float x = u * across + 0.35f * sinf(t * 0.21f + v * 3.f), y = v * across + t * 0.05f;
    const int cx = (int)floorf(x), cy = (int)floorf(y);
    const float h = hash1(cx, cy, seed);
    if (h > 0.45f) return 0.f;
    const float r = 0.018f + 0.05f * hash1(cx, cy, seed + 1u);
    const float ox = 0.2f + 0.6f * hash1(cx, cy, seed + 2u), oy = 0.2f + 0.6f * hash1(cx, cy, seed + 3u);
    const float dx = x - cx - ox - 0.1f * sinf(t * 0.4f + 6.28f * h * 7.f), dy = y - cy - oy;
    return expf(-(dx * dx + dy * dy) / (r * r)) * (0.02f / r) * (0.6f + 0.4f * sinf(t * 0.7f + 40.f * h));
}

__device__ __forceinline__ float shoulder(const float v) {
    return v < 190.f ? v : 190.f + 65.f * (1.f - expf((190.f - v) / 65.f));
}

// Open water with no picture yet: a bright surface above, light on sand far below, blue between.
__device__ float3 water(const float u, const float v, const float t, const float e) {
    const float side = (u - 0.75f) * (u - 0.75f);        // brightest under the sun, a little left of the middle
    float3 c = make_float3(4.f + 44.f * expf(-5.5f * v), 34.f + 128.f * expf(-2.6f * v),
                           72.f + 124.f * expf(-1.7f * v));
    const float sun = expf(-1.3f * side - 4.5f * v);
    c.x += 60.f * sun; c.y += 58.f * sun; c.z += 38.f * sun;
    if (v < 0.36f) {                                     // the surface, in perspective
        const float z = 0.17f / (0.37f - v), far = expf(-0.42f * z) * smooth(0.36f, 0.22f, v);
        const float s = ripples((u - 0.89f) * z * 6.5f, z * 8.5f, 1.6f * t) * far * (0.9f + 0.6f * e)
                      * (0.5f + 0.9f * expf(-1.2f * side));
        c.x += 165.f * s; c.y += 120.f * s; c.z += 74.f * s;
    }
    if (v > 0.66f) {                                     // the sand
        const float z = 0.16f / (v - 0.60f);
        const float near = expf(-0.62f * z) * smooth(0.66f, 0.92f, v) * (0.55f + 0.6f * expf(-1.2f * side));
        const float s = caustic((u - 0.89f) * z * 13.f, z * 15.f + 9.f, 1.7f * t) * (0.6f + 0.8f * e);
        c.x += near * (48.f + 150.f * s); c.y += near * (84.f + 190.f * s); c.z += near * (52.f + 150.f * s);
    }
    return make_float3(shoulder(c.x), shoulder(c.y), shoulder(c.z));
}

__device__ __forceinline__ unsigned char put(const float v, const float d) {
    return (unsigned char)fminf(fmaxf(v + d, 0.f), 255.f);
}

// back: the poster or a held picture (null: open water), `light` of moving water over it; front: live, `mix` of it.
// e: energy, t: the light's clock, dim: how bright the open water is.
extern "C" __global__
void aquarium_draw(const unsigned char* back, const int bw, const int bh, const int bp,
                   const unsigned char* front, const int fw, const int fh, const int fp,
                   uchar4* __restrict__ out, const int W, const int H, const float mix, const float light,
                   const float t, const float e, const float gain, const float sharpen, const float dim)
{
    const int x = blockIdx.x * blockDim.x + threadIdx.x, y = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= W || y >= H) return;
    float3 c = make_float3(0.f, 0.f, 0.f);
    if (mix < 1.f) {
        const float u = (x + 0.5f) / H, v = (y + 0.5f) / H;
        if (back) {
            const Img m = {back, bw, bh, bp};
            c = picture(m, (float)x, (float)y, W, H, sharpen);
        } else c = water(u, v, t, e);
        const float a = light * (0.5f + e);
        if (a > 0.f) {
            // cloud and swell: broad patches of light that slide over the picture and into each other
            const float patch = vnoise(u * 1.3f + t * 0.09f, v * 1.1f - t * 0.04f, 31u)
                              + vnoise(u * 3.1f - t * 0.17f, v * 2.6f + t * 0.11f, 32u) - 1.f;
            const float ray = shafts(u, v, t), k = 1.f + (back ? 0.26f * a * patch : 0.f);
            const float s = specks(u, v, t, 9.f, 41u) + 0.7f * specks(u + 3.7f, v, 0.7f * t, 17.f, 51u);
            c.x = c.x * k + a * (30.f * ray + 46.f * s);
            c.y = c.y * k + a * (52.f * ray + 58.f * s);
            c.z = c.z * k + a * (50.f * ray + 56.f * s);
        }
        if (!back) { c.x *= dim * dim; c.y *= dim * (0.45f + 0.55f * dim); c.z *= dim; }     // less light is also bluer
    }
    if (mix > 0.f) {
        const Img m = {front, fw, fh, fp};
        const float3 f = picture(m, (float)x, (float)y, W, H, sharpen);
        c.x += (f.x - c.x) * mix; c.y += (f.y - c.y) * mix; c.z += (f.z - c.z) * mix;
    }
    const float d = hash1(x, y, 7u);                     // rounding, spread: smooth blue water shows no steps
    out[y * W + x] = make_uchar4(put(c.x * gain, d), put(c.y * gain, d), put(c.z * gain, d), 255);
}

// The words and the line under them, over a box of the picture at (x0, y0). done: how far, 0..1; at: where the glint is.
extern "C" __global__
void aquarium_label(uchar4* __restrict__ out, const int W, const int H, const int x0, const int y0,
                    const unsigned char* __restrict__ ink, const int w, const int h, const int text_h, const float line,
                    const float done, const float at, const float alpha)
{
    const int x = blockIdx.x * blockDim.x + threadIdx.x, y = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= w || y >= h || x + x0 < 0 || y + y0 < 0 || x + x0 >= W || y + y0 >= H) return;
    float a = 0.f;
    if (y < text_h) a = 0.86f * ink[y * w + x] / 255.f;
    else {
        // a rounded line, `line` thick, along the bottom of the box
        const float r = 0.5f * line, px = x + 0.5f, py = y + 0.5f - (h - r - 1.f);
        const float dx = px - fminf(fmaxf(px, r), w - r), in = clamp01(r + 0.5f - sqrtf(dx * dx + py * py));
        const float g = (px / w - at) * 9.f, full = clamp01(done * w - px + 0.5f);
        a = in * (0.20f + 0.60f * full + 0.22f * expf(-g * g));
    }
    a *= alpha;
    uchar4* p = &out[(y + y0) * W + x + x0];
    p->x = (unsigned char)(p->x + (236.f - p->x) * a + 0.5f);
    p->y = (unsigned char)(p->y + (246.f - p->y) * a + 0.5f);
    p->z = (unsigned char)(p->z + (250.f - p->z) * a + 0.5f);
}
"""


class Fade:
    """What is on screen, from how long ago the last new picture came (section 5's table). ``mix``: 0 the back (the loading
    state, or a held picture), 1 the live picture; ``light``: how much the water moves over a poster."""

    def __init__(self, state: str = "loading") -> None:
        self.state = state               # loading | live | holding | lost; poster: a picture for no screen
        self.mix, self.light = 0.0, 1.0
        self.over = FADE_LIVE_S          # the length of the crossfade that is running
        self.coming = 0.0                # for how long pictures have been coming, evenly or not

    def tick(self, dt: float, age: float, picture: bool, steady: bool = True, covered: bool = False) -> bool:
        """One frame on. ``age``: seconds since a new picture was ready; ``picture``: there is one to show; ``steady``: they
        come evenly; ``covered``: something stands before it, so it need not fade in. True: the live picture on screen has just become the back."""
        dt, taken = max(0.0, dt), False
        fresh = picture and age < STALE_S
        self.coming = self.coming + dt if fresh else 0.0
        if self.state in ("loading", "lost", "poster"):
            if fresh and (steady or self.coming >= (UNEVEN_COVERED_S if covered else UNEVEN_S)):
                self.state, self.over = "live", FADE_LIVE_S
        elif fresh:
            if self.state == "holding" and self.mix >= 1.0:
                self.mix, self.light, self.over, taken = 0.0, 0.0, FADE_BACK_S, True
            self.state = "live"
        else:
            self.state = "holding" if age < HOLD_S else "lost"
        if covered and self.state == "live":
            self.mix = 1.0
        if self.state in ("live", "holding"):
            self.mix = min(1.0, self.mix + dt / self.over)
        elif self.state == "lost":
            self.mix = max(0.0, self.mix - dt / FADE_LOST_S)
            if self.mix <= 0.0:
                self.state, self.light = "loading", 1.0
        return taken

    def cut(self) -> None:
        """No crossfade from a held picture back to the live one."""
        if self.state == "live" and self.over == FADE_BACK_S:
            self.mix = 1.0

    def show(self) -> None:
        """Live from the first frame."""
        self.state, self.mix = "live", 1.0


class Loading:
    """The words and the line of the loading state: when they show, and how far the line is. It only ever goes forward, and it
    never says done before the pictures come."""

    def __init__(self) -> None:
        self.waited, self.done, self.alpha, self.at = 0.0, 0.0, 0.0, 0.0

    def tick(self, dt: float, left: Optional[float], going: bool) -> None:
        """``left``: the service's own estimate, seconds (None: it has none); ``going``: pictures have begun to come."""
        dt = max(0.0, dt)
        self.waited += dt
        self.at = math.fmod(self.at + dt / 2.6, 1.0)
        to = 1.0 if going else 0.0 if left is None else min(0.96, self.waited / (self.waited + left + 0.8))
        self.done = max(self.done, self.done + (to - self.done) * (1.0 - math.exp(-dt / 0.35)))
        if self.waited > LABEL_AFTER_S:
            self.alpha = min(1.0, self.alpha + dt / LABEL_IN_S)


def words(exhibit: str) -> str:
    """What the loading state says: the scene's own name, from its record."""
    try:
        import yaml
        label = (yaml.safe_load((EXHIBITS / f"{exhibit}.yaml").read_text()) or {}).get("label")
    except (OSError, ValueError, AttributeError, ImportError) as e:
        log.warning("aquarium: no name for %s: %s", exhibit, e)
        label = None
    return f"Loading {label or 'the aquarium'}"


def ink(text: str, width: int) -> tuple[np.ndarray, int]:
    """(the box's alpha, rows of it that are words): the words, then room for the line, for a picture ``width`` wide."""
    from PIL import Image, ImageDraw, ImageFont

    from stream_service.plugins._lib.lyric_text import font_path
    px = max(9, round(width * TEXT_W * 1.33))          # (an em is a third more than the letters' height)
    font = ImageFont.truetype(font_path("bold"), px)
    x0, y0, x1, y1 = font.getbbox(text)
    w, rows = x1 - x0 + 2, round(1.5 * px)
    im = Image.new("L", (w, rows), 0)
    ImageDraw.Draw(im).text((1 - x0, 0), text, fill=255, font=font)
    a = np.zeros((rows + round(0.8 * px), w), np.uint8)
    a[:rows] = np.asarray(im)
    return a, rows


def hidden(prop: dict) -> dict:
    return {**prop, "x-ui": {**prop["x-ui"], "hidden": True}}


class Ahead:
    """The aquarium asked for before there is a session: the engine loads and its pictures come, while the screen is on its art.
    The session's own scene then finds the feed running."""

    def __init__(self, feed: af.AquariumFeed) -> None:
        self.feed, self.loading, self.at = feed, Loading(), time.monotonic()

    def status(self) -> dict:
        now = time.monotonic()
        ready, left = self.feed.steady(), self.feed.left_s()
        self.loading.tick(now - self.at, left, ready)
        self.at = now
        return {"ready": ready, "done": round(self.loading.done, 3), "left_s": left}

    def close(self) -> None:
        af.release(self.feed)


class Aquarium(Source):
    name = "aquarium"
    hdr = "film"
    entrance = "false-painting"
    label = "Aquarium"
    description = "A living reef behind the glass: shoals, rays, corals and sunlight, drawn as it happens."
    sends_own = True
    heavy = True            # between the aquarium and a fire: behind a cover, never both at once (layers.DarkSwitchLayer)
    params = {
        **standard_scene_params(palette=None, render_scale=1.0),
        "exhibit": hidden(enum(["reef", "big-tank", "jellies", "open-ocean", "cichlid", "penguins", "deep-sea", "goldfish", "planted", "terrarium", "kelp", "home-reef"], "reef", "Exhibit")),     # (the scene is the choice)
        "daylight": num(0.0, 1.0, 0.7, "Daylight", basic=True),
        "time": enum(["set", "auto"], "set", "Time of day", tier="regional", basic=True),
        "breeze": num(0.0, 1.0, 0.5, "Wind", basic=True),
        "wind": enum(["set", "auto"], "auto", "Wind changes by itself", tier="regional", basic=True),
        "viewpoint": num(0.0, 1.0, 0.5, "Where you stand", basic=True),     # 0: in front of each screen; 1: the middle of the room
        "window": num(0.0, 1.0, 1.0, "Window edge"),
    }

    @classmethod
    def loading_words(cls, params: dict) -> Optional[str]:
        return words(params["exhibit"])

    @classmethod
    def load(cls, *, gpu: int, screen: str, width: int, height: int, fps: float, params: dict, hdr: bool = False) -> Optional[Ahead]:
        url = af.service_url()
        if not url:
            return None
        feed = af.acquire(gpu, screen, params["exhibit"], url, width, height, fps)
        feed.set_hdr(hdr and not (params["exhibit"] in OUTDOOR and float(params["window"]) > 0.0))      # as want_hdr
        feed.set_params(**cls._asked(params))
        return Ahead(feed)

    def setup(self, ctx, params: dict) -> None:
        super().setup(ctx, params)
        cp = ctx.cp
        self.W, self.H = ctx.width, ctx.height
        self.kernel = raw_module(_SRC).get_function("aquarium_draw")
        self.playout = af.Playout()
        self.portal: Optional[Portal] = None
        self.outdoor = params["exhibit"] in OUTDOOR
        self.framed, self.closed, self.first = 0.0, False, True      # how much of the window's edge is there; closed; no frame drawn yet
        self.front: Optional[af.Slot] = None         # the live picture on screen
        self.back: Optional[af.Slot] = None          # the poster, or a held picture (None: open water)
        self.t = float(np.random.default_rng().uniform(0.0, 600.0))
        self.panel_key: Any = None                   # what the engine was last given to write (direct_panel), and when
        self.panel_at = 0.0
        self.told = 0.0                              # when live_state was last replaced
        self.poster, self.broken = None, False
        self.feed: Optional[af.AquariumFeed] = None
        self.dim = DARK.get(params["exhibit"], DIM)
        self.reader: Optional[af.Reader] = None
        screen, exhibit = getattr(ctx, "screen", None) or None, params["exhibit"]
        url = af.service_url() if screen else None
        self.fade, self.loading = Fade("loading" if url else "poster"), Loading()
        self.label: Any = None                       # the loading words on the GPU
        self.baked: Any = None                       # ... and as they come from their thread
        file = None if url else af.load_poster(af.poster_path(exhibit, screen) if screen else af.newest_poster(exhibit))
        if file is not None:
            h, w = file.shape[0] * 2 // 3, file.shape[1]
            self.poster = self.back = af.Slot(-1, cp.asarray(file), w, h, w)    # (kept: a kernel may still read it)
        if url:
            events = [cp.cuda.Event(block=False, disable_timing=True) for _ in range(af.N_SLOTS)]
            self.feed = af.acquire(ctx.gpu, screen, exhibit, url, self.W, self.H, ctx.fps)
            if getattr(ctx, "hdr", False):          # (asked for later, its view is opened twice)
                self.want_hdr(True)
            self.reader = af.Reader(self.feed, events)
            self.feed.set_params(**self._asked(params))
            until = time.monotonic() + SETUP_WAIT_S
            self.write = raw_module(_SRC).get_function("aquarium_label")
            threading.Thread(target=self._bake, args=(exhibit,), name=f"aq-words-{screen}", daemon=True).start()
        if self.outdoor:
            window = threading.Thread(target=self._build_window, args=(cp, ctx.gpu), name="aq-window", daemon=True)
            window.start()
            if not url:                              # a still: nothing waits for it, and its one picture has the edge
                window.join(10.0)
        if self.feed is not None:
            while len(self.reader.ready()) < af.START_FRAMES and time.monotonic() < until:
                if (self.feed.eta_s or 0) > 3:       # the engine is still loading: do not wait for it
                    break
                time.sleep(0.01)
            if time.monotonic() - self.feed.arrived < STALE_S and self._due(0.0):
                self.fade.show()
        self._tell()

    @property
    def loading_now(self) -> bool:
        """Nothing to look at yet: whatever stands before it may stay (layers.DarkSwitchLayer)."""
        return self.reader is not None and not self.broken and (self.fade.state not in ("live", "holding") or self.fade.mix < 1.0)

    def loading_sign(self, out) -> None:
        """The words and the line, on what stands before it."""
        self._write(out, self.loading.alpha)

    def update(self, params: dict) -> None:
        super().update(params)
        if self.feed is not None and self.easer is not None:
            self.feed.set_params(**self._asked(self.easer.target))

    @classmethod
    def _asked(cls, to: dict) -> dict:
        """What the service is told: the daylight, the breeze, where the viewer stands, and any setting the view's own preset declares (its `settings`)."""
        return {**{k: v for k, v in to.items() if k not in cls.params},
                "daylight": "auto" if to["time"] == "auto" else float(to["daylight"]),
                "breeze": "auto" if to["wind"] == "auto" else float(to["breeze"]),
                "viewpoint": float(to["viewpoint"])}

    def _due(self, dt: float) -> bool:
        """Move to the picture due now, if there is one."""
        feed, ready = self.feed, self.reader.ready()
        if feed.fmt is not None:
            self.playout.fps = feed.fmt.fps
        no = self.playout.tick(dt, ready)
        slot = ready.get(no) if no is not None else None
        if slot is not None and (slot is self.front or self.reader.hold(slot, no)):
            self.front = slot
        return no is not None and self.front is not None

    def _follow(self, dt: float) -> None:
        """The live side of one frame: which picture, and how much of it."""
        was, shown = self.front, self._due(dt)
        before = self.fade.state
        if self.fade.tick(dt, time.monotonic() - self.feed.arrived, shown, self.feed.steady(), self.covered):
            self.back = was
        self.fresh = self.front is not was or self.fade.mix < 1.0               # else this frame repeats the last one
        if self.fade.state == "loading":
            if before != "loading":                  # sunk: whatever comes next is new
                self.front = self.back = None
                self.loading = Loading()
                self.playout.reset()
            self.loading.tick(dt, self.feed.left_s(), self.fade.coming > 0.0)
        elif self.fade.state == "live" and self.fade.mix < 1.0:
            self.loading.tick(dt, None, True)

    def _tell(self) -> None:
        """``live_state``: what the scene is doing, for whoever follows it (the renderer shows it as scene_state)."""
        self.told = time.monotonic()
        p, state = self.playout, {"engine": "off", "why": "no screen" if self.feed is None else ""}
        if self.feed is not None:
            state = self.feed.status()
        self.live_state = {"showing": self.fade.state, **state, "depth": p.depth, "repeats": p.repeats,
                           "skips": p.skips, "jumps": p.jumps}

    # -- its own video sent on in place of a drawn picture (stream_service/direct.py) --
    def want_hdr(self, on: bool) -> None:
        if self.feed is not None:
            edge = self.outdoor and float(self.easer.values()["window"]) > 0.0      # ours, over the picture: HDR would only be turned back
            self.feed.set_hdr(on and not edge)

    def hdr_level(self, level: float) -> None:
        if self.feed is not None:
            self.feed.set_gain(level)

    def direct_ready(self) -> bool:
        """The tank's HDR stream is all that is on screen: faded in, nothing of ours over it, and in the screen's shape."""
        feed, f = self.feed, self.fade
        fmt = feed.fmt if feed is not None else None
        if fmt is None or not fmt.hdr or self.broken or f.state not in ("live", "holding") or f.mix < 1.0 or self.front is None:
            return False
        p = self.easer.values()
        return (fmt.w * self.H == fmt.h * self.W and abs(float(p["intensity"]) - 1.0) < 0.01
                and (self.portal is None or float(p["window"]) <= 0.0))

    def direct_panel(self, hud: Any, n: int) -> bool:
        """The panel (hud.HudDraw; None: no panel) is the engine's to write into its pictures, so that they can still be sent on as they are.
        -> whether the picture on screen has it."""
        feed, now = self.feed, time.monotonic()
        if feed is None:
            return hud is None
        if hud is None:
            if self.panel_key is not None:
                self.panel_key = None
                feed.set_panel(None)
            return True
        key = hud.now(n)
        if key != self.panel_key and now - self.panel_at >= 0.1:
            self.panel_key, self.panel_at = key, now
            feed.set_panel(lambda: hud.picture(key))
        start = feed.panel_from
        return start is not None and self.direct_shown() >= start

    def direct_queue(self):
        return self.feed.tap

    def direct_shown(self) -> int:
        return -1 if self.playout.shown is None else self.playout.shown

    def direct_key(self) -> None:
        self.feed._ask_key()

    def advance(self, dt: float) -> int:
        """A frame that is not drawn: the clock and the playout move on. -> the picture that is due."""
        p = self.step_params(dt)
        self.t += dt * float(p["speed"])
        master = self.modulation.scale_dt(1.0) if self.modulation is not None else 1.0
        self._follow(dt / master if master > 1e-3 else 1.0 / self.ctx.fps)
        self.fade.cut()                              # after a held picture, straight on: the crossfade could only be drawn in SDR
        if self.fade.mix >= 1.0 and self.front is not None:
            self.back = None
        self.reader.commit(self.ctx.cp.cuda.get_current_stream(), (self.front, self.back))
        if time.monotonic() - self.told > 0.5:
            self._tell()
        return self.direct_shown()

    def render(self, t_local: float, dt: float, out) -> None:
        try:
            self._render(dt, out)
        except Exception:                            # never black, and a scene that raises is never tried again
            if not self.broken:
                log.exception("aquarium: drawing failed")
            self.broken = True
            self.ctx.kernels.fill(out, FALLBACK_RGB)

    def _render(self, dt: float, out) -> None:
        p = self.step_params(dt)
        self.t += dt * float(p["speed"])
        # the session's speed master stretches a scene's clock; pictures arrive in real time
        master = self.modulation.scale_dt(1.0) if self.modulation is not None else 1.0
        if self.reader is not None:
            self._follow(dt / master if master > 1e-3 else 1.0 / self.ctx.fps)
        f = self.fade
        k = f.mix * f.mix * (3.0 - 2.0 * f.mix) if self.front is not None else 0.0
        none = (np.uint64(0), np.int32(0), np.int32(0), np.int32(0))
        def img(s: Any) -> tuple:
            return none if s is None else (s.arr, np.int32(s.w), np.int32(s.h), np.int32(s.pitch))
        gain = max(0.0, float(p["intensity"]))
        launch_2d(self.kernel, self.W, self.H,
                  (*img(self.back), *img(self.front), out, np.int32(self.W), np.int32(self.H), np.float32(k),
                   np.float32(f.light), np.float32(math.fmod(self.t, 36000.0)), np.float32(p["energy"]),
                   np.float32(gain), np.float32(SHARPEN), np.float32(1.0 if f.state == "poster" else self.dim)))
        if self.reader is not None and k < 1.0 and self.back is None:
            self._write(out, self.loading.alpha * max(0.0, 1.0 - 2.5 * k) * min(1.0, gain))
        portal = self.portal
        if portal is not None:                       # last, and over the poster too: the window stays put
            real = dt / master if master > 1e-3 else 1.0 / self.ctx.fps
            self.framed = 1.0 if self.first else min(1.0, self.framed + real / FRAMED_S)
            portal.strength = float(p["window"]) * self.framed * self.framed * (3.0 - 2.0 * self.framed)
            portal.apply(out, real)
        self.first = False
        if self.reader is not None:
            if f.mix >= 1.0 and self.front is not None:
                self.back = None                     # covered: from here on the poster is whatever was live last
            self.reader.commit(self.ctx.cp.cuda.get_current_stream(), (self.front, self.back))
        if time.monotonic() - self.told > 0.5:
            self._tell()

    def _build_window(self, cp, gpu) -> None:
        """The window's edge, off the render thread: a scene must be ready in seconds, whatever the disk is doing."""
        try:
            ws = smconfig.load().host_path("aquarium_workspace")
            portal = Portal(cp, ws and ws / "assets" / "portal", self.W, self.H, gpu)
        except Exception:
            log.exception("aquarium: no window frame")
            return
        self.portal = portal
        if self.closed:                              # the scene went meanwhile
            portal.close()

    def _bake(self, exhibit: str) -> None:
        """The words, off the render thread: their font is a file on what may be a busy disk."""
        try:
            self.baked = ink(words(exhibit), self.W)
        except Exception:                            # no font: the water alone
            log.exception("aquarium: the loading words failed")

    def _write(self, out, alpha: float) -> None:
        """What is loading, and how far it is."""
        if self.label is None and self.baked is not None:
            a, rows = self.baked
            self.label = (self.ctx.cp.asarray(np.ascontiguousarray(a)), a.shape[1], a.shape[0], rows)
        if alpha <= 0.0 or self.label is None:
            return
        i, (a, w, h, rows) = np.int32, self.label
        launch_2d(self.write, w, h,
                  (out, i(self.W), i(self.H), i((self.W - w) // 2), i(round(0.80 * self.H)), a, i(w), i(h), i(rows),
                   np.float32(max(2.0, self.W / 960.0)), np.float32(self.loading.done),
                   np.float32(1.4 * self.loading.at - 0.2), np.float32(alpha)))

    def close(self) -> None:
        self.closed = True
        if self.portal is not None:
            self.portal.close()
        if self.reader is not None:
            try:
                with self.ctx.device:
                    self.reader.close()
            except Exception:
                log.exception("aquarium: releasing its pictures failed")
        self.feed = self.reader = self.front = self.back = self.poster = self.label = None
