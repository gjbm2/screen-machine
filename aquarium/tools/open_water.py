"""The water of aq_open_water.py without Unreal: its numbers for the grey films, its daylight as a map, and pictures of it.

    W="aquarium/tools/builder_cpu.sh python -m aquarium.tools.open_water"
    $W draw kelp --photo a.jpg --look 8 --fov 22           # one picture of a view's water, beside a photograph: <workspace>/renders/open-water/kelp.png
    $W ambient kelp                                        # <workspace>/assets/kelp/ambient.hdr: the daylight from all round, to be brought as T_Kelp_Ambient, kind hdr
    $W level                                               # the same for the level with nothing but water in it (scene/open-water.json: show), and its import row
    $W check                                               # its swell against the world's (flow.py), its caustics' mean, the two ways of writing its light

    open_water.water_of("kelp"), open_water.background("kelp")         # for scene_film

A picture is made by the shaders themselves: the text that aq_open_water.py gives to Unreal, with the scene's numbers in it, compiled here as C++ (the shim
below) and read against real maps of the plug-in's sea (sea_check.py keeps some). What Unreal adds is copied as plainly as it goes: the fog's march, one sun,
light from all round, the film curve (TonemapCommon.ush). No shadows, no bounced light, no temporal smoothing: it judges colour and brightness, not finish."""
from __future__ import annotations

import argparse
import ctypes
import json
import math
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

from aquarium.tools.common import AQ, renders, workspace

UNREAL = AQ / "unreal"
_module = None


def _aq():
    """aq_open_water.py, for its text and numbers: Unreal's own part of it stood in for."""
    global _module
    if _module is None:
        from unittest.mock import MagicMock
        sys.modules.setdefault("unreal", MagicMock(name="unreal"))
        sys.path.insert(0, str(UNREAL / "Python"))
        import aq_lib
        aq_lib.PROJECT = str(UNREAL)
        import aq_open_water
        aq_open_water.PROJECT = str(UNREAL)
        _module = aq_open_water
    return _module


def block(scene) -> dict:
    """A view's name, a scene file's dict or a `water` block -> the whole block. A view whose own file has no water of this kind yet: open-water.json's."""
    if isinstance(scene, str):
        f = AQ / "scene" / f"{scene}.json"
        d = json.loads(f.read_text()) if f.is_file() else {}
        own = json.loads((AQ / "scene" / "open-water.json").read_text())
        scene = d.get("water") if "loss" in (d.get("water") or {}) else own["waters"][d.get("show", scene)]
    return _aq().whole(scene.get("water", scene) if "loss" not in scene else scene)


# ---------------------------------------------------------------- the same light in numpy (open_water.hlsl: veil, room)

def _unreal(d):
    """World directions (x right, y up, z towards us) in Unreal's axes."""
    return np.stack([-d[..., 2], d[..., 0], d[..., 1]], -1)


def veil(w: dict, d: np.ndarray) -> np.ndarray:
    """The light of endless water from directions d (..., 3), Unreal's axes."""
    h, s = w["haze"], np.array(_aq().to_sun(w["sun"]))
    c = np.array(h["level"]) * np.exp(np.array(h["up"]) * d[..., 2:3]) * (1 + h["side"] * (d[..., :2] @ s[:2])[..., None])
    return c + np.array(h["glow"]) * np.clip(d @ s, 0, 1)[..., None] ** h["glow_tight"]


def room(w: dict, d: np.ndarray, depth: float) -> np.ndarray:
    s, u = np.array(_aq().to_sun(w["sun"])), np.clip((d[..., 2:3] - .52) / .40, 0, 1)
    down = np.exp(-np.array(w["down"]) * (max(depth, 0) - w["surface"]))
    return veil(w, d) + (np.array(w["above"]["zenith"]) * u * u * (3 - 2 * u) + 1.5 * np.clip(d @ s, 0, 1)[..., None] ** 12) * down


def water_of(scene):
    """This water for scene_film: what is left of the light, the haze straight ahead, the loss."""
    from aquarium.tools.scene_film import Water
    w = block(scene)
    n = np.array(w["loss"])
    return Water(np.exp((n - n.min()) * w["neutral"]), np.array(w["haze"]["level"], float), n)


def background(scene):
    """scene_film's `background`: this water's haze by direction."""
    w = block(scene)

    def f(size, t, pane):
        W, H = size
        u, v = np.meshgrid((np.arange(W) + .5) / W, 1 - (np.arange(H) + .5) / H)
        d = pane["ll"] + u[..., None] * (pane["lr"] - pane["ll"]) + v[..., None] * (pane["ul"] - pane["ll"]) - pane["eye"]
        c = veil(w, _unreal(d / np.linalg.norm(d, axis=-1, keepdims=True)))
        return c, c
    return f


def ambient(scene: str, water=None, file="ambient.hdr") -> Path:
    """The daylight from all round, as a map for the scene's sky light."""
    from aquarium.tools.unreal_run import write_hdr
    w, h = block(water or scene), 64
    el, az = np.pi * (.5 - (np.arange(h) + .5) / h), 2 * np.pi * (np.arange(2 * h) + .5) / (2 * h) - np.pi
    d = np.stack([np.cos(el)[:, None] * np.cos(az), np.cos(el)[:, None] * np.sin(az), np.repeat(np.sin(el)[:, None], 2 * h, 1)], -1)
    out = workspace() / "assets" / scene / file
    out.parent.mkdir(parents=True, exist_ok=True)
    write_hdr(out, room(w, d, w["surface"]).astype(np.float32))
    return out


# ---------------------------------------------------------------- Unreal's film curve, with the settings of aq_level.post (no blue or gamut correction)

_IN = np.array([[.6131, .3395, .0474], [.0702, .9164, .0135], [.0206, .1096, .8698]])
_10 = np.array([[.6954522414, .1406786965, .1638690622], [.0447945634, .8596711185, .0955343182], [-.0055258826, .0040252103, 1.0015006723]])
_Y = np.array([.2722287168, .6740817658, .0536895174])


def developed(c: np.ndarray, stops: float = 0.0) -> np.ndarray:
    """Scene light -> an 8-bit picture."""
    a = np.maximum(c * 2.0 ** stops, 0) @ _IN.T @ _10.T
    lo, hi = a.min(-1), a.max(-1)
    sat = (np.maximum(hi, 1e-10) - np.maximum(lo, 1e-10)) / np.maximum(hi, 1e-2)
    r, g, b = np.moveaxis(a, -1, 0)
    yc = (r + g + b + 1.75 * np.sqrt(np.maximum(b * (b - g) + g * (g - r) + r * (r - b), 0))) / 3
    x = (sat - .4) / .2
    s = .5 * (1 + np.sign(x) * (1 - np.maximum(1 - np.abs(.5 * x), 0) ** 2)) * .05
    a = a * (1 + np.where(yc <= 2 / 3 * .08, s, np.where(yc >= .16, 0, s * (.08 / np.maximum(yc, 1e-9) - .5))))[..., None]
    hue = np.degrees(np.arctan2(math.sqrt(3) * (a[..., 1] - a[..., 2]), 2 * a[..., 0] - a[..., 1] - a[..., 2]))
    k = np.clip(1 - np.abs(2 * hue / 135), 0, 1)
    a[..., 0] += (k * k * (3 - 2 * k)) ** 2 * sat * (.03 - a[..., 0]) * .18
    w = np.maximum(a @ np.linalg.inv(_10).T, 0)
    y = (w @ _Y)[..., None]
    w = y + (w - y) * .96
    slope, toe, shoulder, white = .88, .55, .26, .04
    ts, ss = 1 - toe, 1 + white - shoulder
    bt = .18 / ts - 1
    tm = math.log10(.18) - .5 * math.log((1 + bt) / (1 - bt)) * ts / slope
    sm_ = (1 - toe) / slope - tm
    hm = shoulder / slope - sm_
    lg = np.log10(np.maximum(w, 1e-10))
    line = slope * (lg + sm_)
    low = np.where(lg < tm, 2 * ts / (1 + np.exp(-2 * slope / ts * (lg - tm))), line)
    high = np.where(lg > hm, 1 + white - 2 * ss / (1 + np.exp(2 * slope / ss * (lg - hm))), line)
    t = np.clip((lg - tm) / (hm - tm), 0, 1)
    t = 1 - t if hm < tm else t
    t = (3 - 2 * t) * t * t
    o = low + (high - low) * t
    y = (o @ _Y)[..., None]
    o = np.clip(np.maximum(y + (o - y) * .93, 0) @ np.linalg.inv(_IN).T, 0, 1)
    return (np.where(o <= .0031308, 12.92 * o, 1.055 * o ** (1 / 2.4) - .055) * 255 + .5).astype(np.uint8)


# ---------------------------------------------------------------- the shaders as C++

def _shim() -> str:
    """HLSL's words. A swizzle of two or more letters becomes a call (_cpp), a single letter is a member."""
    s = """#include <cmath>
#include <cstring>
#include <algorithm>
#define inout
namespace hl {
typedef unsigned uint;
inline float sat1(float x) { return x < 0 ? 0 : x > 1 ? 1 : x; }
struct float2; struct float3; struct float4;
struct float2 { union { struct { float x, y; }; struct { float r, g; }; float v[2]; }; float2() : x(0), y(0) {} float2(float a) : x(a), y(a) {} float2(float a, float b) : x(a), y(b) {}
 float& operator[](uint i) { return v[i]; } float operator[](uint i) const { return v[i]; } float2 xy() const { return *this; } inline float3 xyx() const; };
struct float3 { union { struct { float x, y, z; }; struct { float r, g, b; }; float v[3]; }; float3() : x(0), y(0), z(0) {} float3(float a) : x(a), y(a), z(a) {} float3(float a, float b, float c) : x(a), y(b), z(c) {}
 float3(float2 a, float c) : x(a.x), y(a.y), z(c) {} float3(float a, float2 b) : x(a), y(b.x), z(b.y) {} float& operator[](uint i) { return v[i]; } float operator[](uint i) const { return v[i]; }
 float2 xy() const { return {x, y}; } float2 yz() const { return {y, z}; } float2 xz() const { return {x, z}; } float2 rg() const { return {x, y}; } float3 rgb() const { return *this; } float3 xyz() const { return *this; }
 float3 yzx() const { return {y, z, x}; } float3 zxy() const { return {z, x, y}; } float3 yxz() const { return {y, x, z}; } };
struct float4 { union { struct { float x, y, z, w; }; struct { float r, g, b, a; }; float v[4]; }; float4() : x(0), y(0), z(0), w(0) {} float4(float a) : x(a), y(a), z(a), w(a) {} float4(float a, float b, float c, float d) : x(a), y(b), z(c), w(d) {}
 float4(float3 a, float d) : x(a.x), y(a.y), z(a.z), w(d) {} float& operator[](uint i) { return v[i]; } float operator[](uint i) const { return v[i]; }
 float3 xyz() const { return {x, y, z}; } float3 rgb() const { return {x, y, z}; } float2 xy() const { return {x, y}; } float2 rg() const { return {x, y}; } float2 yz() const { return {y, z}; } float2 zw() const { return {z, w}; } float3 gbr() const { return {y, z, x}; } float3 wyx() const { return {w, y, x}; } };
inline float3 float2::xyx() const { return {x, y, x}; }
struct int4 { int x, y, z, w; int4(int a, int b, int c, int d) : x(a), y(b), z(c), w(d) {} };
"""
    letters = "xyzw"
    for n in (2, 3, 4):
        T, L = f"float{n}", letters[:n]
        for op in "+-*/":
            s += f"inline {T} operator{op}({T} a, {T} b) {{ return {T}({', '.join(f'a.{c}{op}b.{c}' for c in L)}); }}\n"
            s += f"inline {T}& operator{op}=({T}& a, {T} b) {{ return a = a {op} b; }}\n"
        s += f"inline {T} operator-({T} a) {{ return {T}({', '.join(f'-a.{c}' for c in L)}); }}\n"
        s += f"inline float dot({T} a, {T} b) {{ return {'+'.join(f'a.{c}*b.{c}' for c in L)}; }}\ninline float length({T} a) {{ return std::sqrt(dot(a, a)); }}\n"
        s += f"inline {T} normalize({T} a) {{ return a / {T}(length(a)); }}\n"
    one = {"exp": "std::exp(a)", "log": "std::log(a)", "log2": "std::log2(a)", "sin": "std::sin(a)", "cos": "std::cos(a)", "sqrt": "std::sqrt(a)", "abs": "std::fabs(a)", "floor": "std::floor(a)",
           "round": "std::nearbyint(a)", "frac": "a - std::floor(a)", "saturate": "sat1(a)", "sign": "float((a > 0) - (a < 0))"}
    two = {"pow": "std::pow(a, b)", "min": "a < b ? a : b", "max": "a > b ? a : b", "step": "b >= a ? 1.f : 0.f"}
    three = {"lerp": "a + (b - a) * c", "clamp": "a < b ? b : a > c ? c : a", "smoothstep": "[&]{ float t = sat1((c - a) / (b - a)); return t * t * (3 - 2 * t); }()"}
    for names, args in ((one, "a"), (two, "ab"), (three, "abc")):
        for f, body in names.items():
            s += f"inline float {f}({', '.join('float ' + a for a in args)}) {{ return {body}; }}\n"
            for n in (2, 3, 4):
                s += f"inline float{n} {f}({', '.join(f'float{n} ' + a for a in args)}) {{ return float{n}({', '.join(f + '(' + ', '.join(f'{a}.{c}' for a in args) + ')' for c in letters[:n])}); }}\n"
    return s + """inline void sincos(float a, float& s, float& c) { s = std::sin(a); c = std::cos(a); }
struct SamplerState {};
struct Texture2DArray {                                   // n x n x 4 for each slice, its smaller copies after it
 const float* m[16]; int n = 0, slices = 0, levels = 0;
 float4 one(int l, int s, float u, float v) const { int k = n >> l; float x = u * k - .5f, y = v * k - .5f, fx = std::floor(x), fy = std::floor(y); int i = ((int)fx % k + k) % k, j = ((int)fy % k + k) % k, i1 = (i + 1) % k, j1 = (j + 1) % k;
  float a = x - fx, b = y - fy; const float* p = m[l] + (size_t)s * k * k * 4; float4 o; for (int c = 0; c < 4; c++) o[c] = (p[(j*k+i)*4+c] * (1-a) + p[(j*k+i1)*4+c] * a) * (1-b) + (p[(j1*k+i)*4+c] * (1-a) + p[(j1*k+i1)*4+c] * a) * b; return o; }
 float4 SampleLevel(SamplerState, float3 uv, float lod) const { lod = lod < 0 ? 0 : lod > levels - 1 ? levels - 1 : lod; int l = (int)lod; float f = lod - l; int s = (int)std::nearbyint(uv.z); float4 a = one(l, s, uv.x, uv.y);
  return f < 1e-3f || l + 1 >= levels ? a : lerp(a, one(l + 1, s, uv.x, uv.y), float4(f)); }
 float4 SampleGrad(SamplerState q, float3 uv, float2 dx, float2 dy) const { float a = length(dx) * n, b = length(dy) * n; if (a < b) { std::swap(a, b); std::swap(dx, dy); } b = std::max(b, std::max(a / 8, 1e-6f)); int k = (int)std::ceil(std::min(a / b, 8.f)); if (k < 1) k = 1;
  float4 o; for (int i = 0; i < k; i++) { float t = (i + .5f) / k - .5f; o += SampleLevel(q, float3(uv.x + dx.x * t, uv.y + dx.y * t, uv.z), std::log2(std::max(b, 1e-6f))); } return o / float4(k); }
 float4 Load(int4 i) const { const float* p = m[i.w] + ((size_t)i.z * (n >> i.w) * (n >> i.w) + i.y * (n >> i.w) + i.x) * 4; return {p[0], p[1], p[2], p[3]}; }
 void GetDimensions(float& w, float& h, float& s) const { w = h = n; s = slices; }
};
static thread_local float2 DDX, DDY;
inline float2 ddx(float2) { return DDX; }
inline float2 ddy(float2) { return DDY; }
"""


def _cpp(text: str) -> str:
    text = re.sub(r"^\s*#pragma once.*$", "", text, flags=re.M)
    text = re.sub(r"\)\.xxx\b", ") * float3(1)", text)
    return re.sub(r"(?<=[\w)\]])\.([xyzw]{2,4}|[rgba]{2,4})\b(?!\()", r".\1()", text)


_LIGHT = "float4 Sun, float4 Sky, float Clock"
_SEE = "float3 WP, float3 Cam, float3 Fwd, float Near"
_MAP = lambda *n: ", ".join(f"const Texture2DArray& Sea{m}, SamplerState Sea{m}Sampler" for m in n)      # noqa: E731

_MAIN = """
struct Eye { float cam[3], ll[3], lr[3], ul[3]; };
static Texture2DArray MV, SL, CA;
static SamplerState SS;
extern "C" void maps(int which, int n, int slices, int levels, const float* data) { Texture2DArray& t = which == 0 ? MV : which == 1 ? SL : CA; t.n = n; t.slices = slices; t.levels = levels;
 for (int l = 0; l < levels; l++) { t.m[l] = data; data += (size_t)slices * (n >> l) * (n >> l) * 4; } }
static float3 V(const float* p) { return {p[0], p[1], p[2]}; }
// light on a matt white thing as Unreal gives it: the sun through its light function, and the light from all round (a map; here what it comes to for a normal)
static float3 lit(float3 p, float3 n, float3 cam, float4 Sun, float4 Sky, float T) {
	float lf = N_sun(p * 100, cam * 100, 1, 1, CA, SS, SL, SS, Sun, Sky, T).x * CARRIED;
	return SUNC * (STRENGTH * lf * std::max(dot(n, Sun.xyz()), 0.f)) + N_round(n, Sun, Sky, T);
}
// bodies: 13 numbers each: middle, three axes scaled by one over their half sizes; colour, gloss after them (16)
extern "C" void draw(int W, int H, const Eye* e, float T, int nb, const float* B, int steps, float phase, const float* s0, float* out, float* zout) {
	float3 cam = V(e->cam), ll = V(e->ll), rx = V(e->lr) - ll, uy = V(e->ul) - ll;
	float3 fwd = normalize(float3(rx.y * uy.z - rx.z * uy.y, rx.z * uy.x - rx.x * uy.z, rx.x * uy.y - rx.y * uy.x)); if (dot(fwd, ll - cam) < 0) fwd = -fwd;
	float near_ = dot(ll - cam, fwd); float4 Sun(TOSUN, 1), Sky(1), S0(s0[0], s0[1], s0[2], s0[3]);
	auto way = [&](float i, float j) { return normalize(ll + rx * float3((i + .5f) / W) + uy * float3(1 - (j + .5f) / H) - cam); };
	for (int j = 0; j < H; j++) for (int i = 0; i < W; i++) {
		float3 d = way(i, j), c; float t = 1.225f * FAR, start = near_ / dot(d, fwd); int kind = 0, who = 0; float3 n;
		if (d.z > 1e-4f && (SURFACE - cam.z) / d.z < t) { t = (SURFACE - cam.z) / d.z; kind = 1; }
		if (HASFLOOR && d.z < -1e-4f && (BED - cam.z) / d.z < t) { t = (BED - cam.z) / d.z; kind = 2; n = float3(0, 0, 1); }
		for (int k = 0; k < nb; k++) { const float* b = B + 16 * k; float3 o = cam - V(b); float3 oo(dot(o, V(b+3)), dot(o, V(b+6)), dot(o, V(b+9))), dd(dot(d, V(b+3)), dot(d, V(b+6)), dot(d, V(b+9)));
			float A = dot(dd, dd), Bq = dot(oo, dd), C = dot(oo, oo) - 1, q = Bq * Bq - A * C; if (q <= 0) continue; float h = (-Bq - std::sqrt(q)) / A; if (h > start && h < t) { t = h; kind = 3; who = k; } }
		float3 p = cam + d * float3(t); float3 WP = p * 100, C = cam * 100;
		if (kind == 0) c = N_backdrop(WP, C, fwd, near_ * 100, Sun, Sky, T);
		else if (kind == 1) {
			auto at = [&](float a, float b) { float3 v = way(a, b); float z = std::max(v.z, 1e-3f); return (cam + v * float3((SURFACE - cam.z) / z)).xy(); };
			DDX = at(i + 1, j) - at(i, j); DDY = at(i, j + 1) - at(i, j);
			c = N_surface(WP, WP, C, fwd, near_ * 100, S0, phase, float4(SUNC, 1), MV, SS, SL, SS, Sun, Sky, T);
		} else {
			float3 col(FLOOR); float gloss = 0;
			if (kind == 3) { const float* b = B + 16 * who; float3 l(dot(p - V(b), V(b+3)), dot(p - V(b), V(b+6)), dot(p - V(b), V(b+9))); n = normalize(V(b+3) * l.x + V(b+6) * l.y + V(b+9) * l.z); col = V(b+12); gloss = b[15]; }
			else { float g = 0, f = 1; for (int o = 0; o < 4; o++) { g += (std::sin(p.x * f * 3.1f + 2 * std::sin(p.y * f * 1.7f)) * std::sin(p.y * f * 2.7f + 1.5f * std::sin(p.x * f * 2.3f))) / f; f *= 2.1f; } col = col * (1 + .10f * g); }
			c = N_wet(col, 1, WP, C, fwd, near_ * 100, Sun, Sky, T) * lit(p, n, cam, Sun, Sky, T);
			if (gloss > 0) { float3 r = d - n * float3(2 * dot(d, n)); c = lerp(c, N_mirror(r, SURFACE - p.z, WP, C, fwd, near_ * 100, Sun, Sky, T), gloss); }
		}
		// the fog, as Unreal gathers it: light sent this way out of each step, dimmed by one loss for all colours
		float end = std::min(t, FAR); float3 L; float mu = dot(d, Sun.xyz()), g = FORWARD, hg = (1 - g * g) / (4 * 3.14159265f * std::pow(1 + g * g - 2 * g * mu, 1.5f));
		float jit = std::fmod(52.9829189f * std::fmod(.06711056f * i + .00583715f * j, 1.f), 1.f), was = start;
		for (int k = 0; k < steps && was < end; k++) { float x = (k + 1.f) / steps, nx = std::min(start + (FAR - start) * x * x, end), m = was + (nx - was) * jit; float3 q = cam + d * float3(m), Al;
			float3 em = N_volume(q * 100, C, fwd, near_ * 100, Al, Sun, Sky, T);
			float ray = N_shaft(q * 100, C, 1, 1, CA, SS, SL, SS, Sun, Sky, T).x * CARRIED;
			float3 src = em + Al * FOG * N_round(float3(0), Sun, Sky, T) + Al * SUNC * float3(FOG * 3.14159265f * STRENGTH * ray * hg * SCATTER);
			L += src * float3((std::exp(-FOG * (was - start)) - std::exp(-FOG * (nx - start))) / FOG); was = nx; }
		c = c * float3(std::exp(-FOG * std::max(end - start, 0.f))) + L;
		float* o = out + (j * W + i) * 3; o[0] = c.x; o[1] = c.y; o[2] = c.z; zout[j * W + i] = kind;
	}
}
extern "C" void probe(int n, const float* P, float T, float size, float* cau, float* car) { for (int i = 0; i < n; i++) { float3 a = N_probe(V(P + 3*i), size, CA, SS, SL, SS, float4(TOSUN, 1), float4(1), T), b = N_carried(V(P + 3*i), float4(TOSUN, 1), float4(1), T); for (int k = 0; k < 3; k++) { cau[3*i+k] = a[k]; car[3*i+k] = b[k]; } } }
extern "C" void lights(int n, const float* D, float depth, float* v, float* r) { for (int i = 0; i < n; i++) { float3 a = N_veil(V(D + 3*i), float4(TOSUN, 1), float4(1), 0), b = N_room(V(D + 3*i), depth, float4(TOSUN, 1), float4(1), 0); for (int k = 0; k < 3; k++) { v[3*i+k] = a[k]; r[3*i+k] = b[k]; } } }
"""


def build(w: dict, folder: Path, above="open_water_above", storm=None, gold=None) -> ctypes.CDLL:
    """The shaders of this water as a library. storm, gold: as aq_open_water.Water's; then weather() sets how much (and the gold from the sun's colour)."""
    A = _aq()
    W, n, num = A.Water(A._S, water=w, above=above, storm=storm, gold=gold), A.numbers(w), A.number
    node = lambda name, args, text, before="": f"{before}\nfloat3 {name}({args})\n{{\n{text}\n}}\n"      # noqa: E731
    volume = (node("N_volume", f"{_SEE}, float3& Albedo, {_MAP('Caustic', 'Slope')}, {_LIGHT}", W.code("open_water_volume", sea=True)) if storm
              else node("N_volume", f"{_SEE}, float3& Albedo, {_LIGHT}", W.code("open_water_volume")))
    parts = [volume,
             node("N_backdrop", f"{_SEE}, {_LIGHT}", W.code("open_water_backdrop")),
             node("N_surface", f"float3 Calm, {_SEE}, float4 S0, float Phase, float4 SunColor, {_MAP('Move', 'Slope')}, {_LIGHT}", W.code("open_water_surface")),
             node("N_sun", f"float3 WP, float3 Cam, float Clear, float Rays, {_MAP('Caustic', 'Slope')}, {_LIGHT}", W.code("open_water_sun", sea=True)),
             node("N_shaft", f"float3 WP, float3 Cam, float Clear, float Rays, {_MAP('Caustic', 'Slope')}, {_LIGHT}", W.code("open_water_sun", sea=True), "#define LIGHT_TYPE 3") + "#undef LIGHT_TYPE\n",
             node("N_wet", f"float3 C, float Lit, {_SEE}, {_LIGHT}", W.code("open_water_wet")),
             node("N_mirror", f"float3 R, float D, {_SEE}, {_LIGHT}", W.code(more="return ow.room(R, D) * ow.tint(ow.water_path(WP, Cam, Fwd, Near));")),
             node("N_round", f"float3 N, {_LIGHT}", W.code(more="return ow.around(N);")),
             node("N_probe", f"float3 P, float Size, {_MAP('Caustic', 'Slope')}, {_LIGHT}", W.code(sea=True, more="return ow.caustic(SeaCaustic, SeaCausticSampler, SeaSlope, SeaSlopeSampler, P, Size);")),
             node("N_carried", f"float3 P, {_LIGHT}", W.code(more="return ow.carried(P, Clock);")),
             node("N_veil", f"float3 D, {_LIGHT}", W.code(more="return ow.veil(D);")),
             node("N_room", f"float3 D, float Depth, {_LIGHT}", W.code(more="return ow.room(D, Depth);"))]
    sea = (UNREAL / "SMAquarium" / "Shaders" / "Private" / "SMSeaSample.ush")
    sea = (sea if sea.is_file() else next(AQ.rglob("SMSeaSample.ush"))).read_text()
    own = {"CARRIED": n["CARRIED"], "FAR": n["FAR"], "SURFACE": n["SURFACE"], "BED": n["BED"], "FOG": n["FOG"], "STRENGTH": float(w["sun"]["strength"]), "FORWARD": float(w["shafts"]["forward"]),
           "SCATTER": float(w["shafts"]["strength"]) / A.THIN, "HASFLOOR": int(bool(w.get("floor"))), "FLOOR": n["FLOOR"], "TOSUN": f"float3({num(list(A.to_sun(w['sun'])))})",
           "SUNC": f"float3({num([float(v) for v in A.linear(w['sun']['colour'])])})"}
    folder.mkdir(parents=True, exist_ok=True)
    main = _MAIN.replace("float4 Sun(TOSUN, 1), Sky(1)", "float4 Sun(TOSUN, SUNW), Sky(SKY[0], SKY[1], SKY[2], SKY[3])").replace("SUNC * (STRENGTH * lf", "SUNC * SUNCOL * (STRENGTH * SUNW * lf")
    main = main.replace("Al * SUNC * float3(FOG * 3.14159265f * STRENGTH * ray", "Al * SUNC * SUNCOL * float3(FOG * 3.14159265f * STRENGTH * SUNW * SHAFTS * ray")
    if storm:
        main = main.replace("N_volume(q * 100, C, fwd, near_ * 100, Al, Sun, Sky, T)", "N_volume(q * 100, C, fwd, near_ * 100, Al, CA, SS, SL, SS, Sun, Sky, T)")
    weather = ("static float Storm = 0, SUNW = 1, SHAFTS = 1, SKY[4] = {1, 1, 1, 1}; static float3 SUNCOL(1); static float4 Gold(1, 1, 1, 0);\n"
               "extern \"C\" void golden(float r, float g, float b, float a) { Gold = float4(r, g, b, a); }\n"
               "extern \"C\" void weather(float storm, float sun, float shafts, const float* col, const float* sky) { Storm = storm; SUNW = sun; SHAFTS = shafts; "
               "SUNCOL = float3(col[0], col[1], col[2]); for (int k = 0; k < 4; k++) SKY[k] = sky[k]; }\n")
    text = _shim() + weather + _cpp(sea) + _cpp("\n".join(parts)) + "".join(f"#define {k} {v if isinstance(v, str) else num(v)}\n" for k, v in own.items()) + main + "}\n"
    src, lib = folder / "water.cpp", folder / f"water_{abs(hash(text)):x}.so"
    src.write_text(text)
    p = subprocess.run(["g++", "-std=gnu++17", "-O2", "-ffast-math", "-fsingle-precision-constant", "-w", "-shared", "-fPIC", "-o", str(lib), str(src)], capture_output=True, text=True)
    if p.returncode:
        raise SystemExit(p.stderr[:6000])
    return ctypes.CDLL(str(lib))


def _ptr(a):
    return a.ctypes.data_as(ctypes.POINTER(ctypes.c_float))


def give_maps(lib, folder: Path, frame=0) -> list:
    """Real maps of the plug-in's sea, with their smaller copies."""
    from aquarium.tools.sea_check import load
    kept = []
    for i, (name, slices) in enumerate((("move", 3), ("slope", 3), ("caustic", 3))):
        m = load(folder, name, frame, slices)
        out, levels = [m], 1
        while m.shape[1] > 1 and m.shape[1] % 2 == 0:
            m = m.reshape(slices, m.shape[1] // 2, 2, m.shape[2] // 2, 2, 4).mean((2, 4))
            out.append(m)
            levels += 1
        flat = np.concatenate([o.ravel() for o in out]).astype(np.float32)
        kept.append(flat)
        lib.maps(i, out[0].shape[1], slices, levels, _ptr(flat))
    return kept


def bodies(kind: str, seed=3) -> np.ndarray:
    """Plain things to see the light on: a cloud of silver fish, or stipes with their blades, or two dark birds. (n, 16), Unreal's axes, metres."""
    rng, out = np.random.default_rng(seed), []

    def put(at, axis, up, half, colour, gloss=0.0):
        a = np.array(axis, float) / np.linalg.norm(axis)
        s = np.cross(up, a)
        s /= np.linalg.norm(s)
        out.append([*at, *(a / half[0]), *(s / half[1]), *(np.cross(a, s) / half[2]), *colour, gloss])
    if kind == "fish":
        for _ in range(420):
            q = rng.normal(size=3)
            q = q / np.linalg.norm(q) * rng.uniform(.5, 1) ** (1 / 3) * (1.3, 2.0, 1.1)
            put(q + (6.0, 0.2, -.1), (-q[1] + .3 * rng.normal(), q[0] + .3 * rng.normal(), .5 * rng.normal()), (0, 0, 1), (.13, .012, .026), (.25, .32, .33), .55)
    elif kind == "kelp":
        for k in range(26):
            x, y = rng.uniform(1.5, 11), rng.uniform(-5, 5)
            for z in np.arange(-4.4, 1.9, .16):
                a = rng.uniform(0, 6.28)
                put((x + .25 * math.cos(a), y + .25 * math.sin(a), z), (math.cos(a), math.sin(a), rng.uniform(-.7, .2)), (rng.normal() * .5, rng.normal() * .5, 1), (.27, .05, .006), (.20, .13, .03))
            put((x, y, -1.2), (0, 0, 1), (0, 1, 0), (3.6, .012, .012), (.16, .11, .03))
    elif kind == "birds":
        put((1.6, -.35, .1), (.2, 1, .15), (0, 0, 1), (.27, .085, .09), (.05, .05, .06))
        put((3.0, .9, .66), (.1, -1, 0), (0, 0, 1), (.27, .085, .09), (.6, .6, .58))
    return np.array(out, np.float32).reshape(-1, 16)


def picture(w: dict, things="", size=(480, 270), look=0.0, turn=0.0, half=22.0, eye=(-1.5, 0, 0), near=1.5, sea="round_b050", t=100.0, pane=None, above="open_water_above", folder=None,
            storm=None, weather=None, swell=1.0, gold=None):
    """Scene light (h, w, 3) and what each pixel is. look, turn: degrees up and to the right; half: degrees from the middle to the top edge; or pane: a TV's (service/panes.py).
    storm: as aq_open_water.Water's. weather: {"storm": 0..1, "sun": times the level's, "shafts": the same, "color": [r, g, b] times the level's sun, "sky": [r, g, b, level]}:
    the collection's Sun and Sky as the plug-in writes them, the engine's sun as a day sets it. swell: times the scene's own."""
    import tempfile
    lib = build(w, Path(folder or tempfile.mkdtemp(prefix="open-water-")), above, storm, gold)
    if weather:
        g = {"storm": 0.0, "sun": 1.0, "shafts": 1.0, "color": [1.0, 1.0, 1.0], "sky": [1.0, 1.0, 1.0, 1.0], **weather}
        col, sky = np.array(g["color"], np.float32), np.array(g["sky"], np.float32)
        lib.weather(ctypes.c_float(g["storm"]), ctypes.c_float(g["sun"]), ctypes.c_float(g["shafts"]), _ptr(col), _ptr(sky))
        if gold:                                   # as aq_open_water.Water.light's "ow gold" works it out from the sun's colour
            c = np.maximum(np.array(_aq().linear(w["sun"]["colour"]), float) * col, 1e-4)
            k = float(np.clip((gold["from"] - c[2] / c[0]) / (gold["from"] - gold["to"]), 0, 1))
            c = c ** 1.6
            hue = np.minimum(c / max(float(c @ [0.2126, 0.7152, 0.0722]), 1e-4), 2.5)
            lib.golden(*(ctypes.c_float(float(v)) for v in (*hue, k * k * (3 - 2 * k))))
    kept = give_maps(lib, renders() / "sea" / sea)
    if pane is not None:
        cam, ll, lr, ul = (_unreal(np.asarray(pane[k], float)) for k in ("eye", "ll", "lr", "ul"))
    else:
        a, b = math.radians(turn), math.radians(look)
        f, r = np.array([math.cos(b) * math.cos(a), math.cos(b) * math.sin(a), math.sin(b)]), np.array([-math.sin(a), math.cos(a), 0])
        u, h, cam = np.cross(f, r), near * math.tan(math.radians(half)), np.array(eye, float)
        k = h * size[0] / size[1]
        ll, lr, ul = (cam + near * f + x * k * r + y * h * u for x, y in ((-1, -1), (1, -1), (-1, 1)))
    e = np.concatenate([cam, ll, lr, ul]).astype(np.float32)
    B = bodies(things) if things else np.zeros((0, 16), np.float32)
    out, kind = np.zeros((size[1], size[0], 3), np.float32), np.zeros((size[1], size[0]), np.float32)
    from aquarium.service.world import flow
    fl = flow.Flow(w, 1)
    fl.swell = swell
    s = fl.params(t)
    s0 = np.array([-s[1], s[0], 100 * s[2], s[3] / 100], np.float32)
    lib.draw(size[0], size[1], _ptr(e), ctypes.c_float(t), len(B), _ptr(B), 64, ctypes.c_float(float(s[4]) * t - float(s[5])), _ptr(s0), _ptr(out), _ptr(kind))
    del kept
    return out, kind


def check() -> bool:
    """The drawn swell and light against the world's, and how bright the caustics are over a wide patch (1 = no light made or lost)."""
    import tempfile
    from aquarium.service.world import flow
    good = True
    for name in json.loads((AQ / "scene" / "open-water.json").read_text())["waters"]:
        w = block(name)
        lib = build(w, Path(tempfile.mkdtemp(prefix="open-water-")))
        kept = give_maps(lib, renders() / "sea" / "round_b050")
        rng = np.random.default_rng(1)
        n, T = 4000, 1234.5
        P = rng.uniform((0, -6, w["bed"]), (12, 6, w["surface"]), (n, 3)).astype(np.float32)
        cau, car = np.zeros((n, 3), np.float32), np.zeros((n, 3), np.float32)
        lib.probe(n, _ptr(P), ctypes.c_float(T), ctypes.c_float(.01), _ptr(cau), _ptr(car))
        still = {**w, "tide": [0, 0], "eddies": {"count": 0, "speed": 0}}
        true = flow.Flow(still, 1).full(np.stack([P[:, 1], P[:, 2], -P[:, 0]], -1).astype(float), T)[2]
        far = np.abs(np.stack([-true[:, 2], true[:, 0], true[:, 1]], -1) - car).max()
        D = rng.normal(size=(n, 3)).astype(np.float32)
        D /= np.linalg.norm(D, axis=1, keepdims=True)
        v, r = np.zeros_like(D), np.zeros_like(D)
        lib.lights(n, _ptr(D), ctypes.c_float(3.0), _ptr(v), _ptr(r))
        light = max(np.abs(v - veil(w, D.astype(float))).max(), np.abs(r - room(w, D.astype(float), 3.0)).max())
        print(f"{name}: swell drawn against swell in the world, worst {far * 1000:.3f} mm; light in the shader against numpy, worst {light:.1e}")
        for d in (1.0, 2.0, 3.0, 3.6, 4.4, 6.0, 10.0):
            if d <= w["surface"] - w["bed"]:
                P[:, 2] = w["surface"] - d
                lib.probe(n, _ptr(P), ctypes.c_float(T), ctypes.c_float(.01), _ptr(cau), _ptr(car))
                print(f"    caustic {d:4.1f} m down: mean {cau[:, 1].mean():.3f}, spread {cau[:, 1].std():.3f}, brightest hundredth {np.percentile(cau[:, 1], 99):.2f}")
        good &= far < 2e-4 and light < 1e-4
        del kept
    return good


def sheet(pictures: list, out: Path, height=360) -> Path:
    """Pictures side by side, each (title, array or file)."""
    from PIL import Image, ImageDraw
    row = []
    for title, p in pictures:
        im = (Image.fromarray(p) if isinstance(p, np.ndarray) else Image.open(p)).convert("RGB")
        im = im.resize((round(im.width * height / im.height), height), Image.LANCZOS)
        ImageDraw.Draw(im).text((6, 6), title, fill=(255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0))
        row.append(im)
    s = Image.new("RGB", (sum(i.width for i in row) + 4 * (len(row) - 1), height))
    x = 0
    for i in row:
        s.paste(i, (x, 0))
        x += i.width + 4
    out.parent.mkdir(parents=True, exist_ok=True)
    s.save(out)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("draw", "ambient", "level", "check"))
    ap.add_argument("views", nargs="*")
    ap.add_argument("--photo", action="append", default=[])
    ap.add_argument("--look", type=float, default=0.0)
    ap.add_argument("--turn", type=float, default=0.0)
    ap.add_argument("--fov", type=float, default=22.0, help="degrees from the middle to the top edge")
    ap.add_argument("--things", default="", choices=("", "fish", "kelp", "birds"))
    ap.add_argument("--size", type=int, nargs=2, default=(480, 270))
    a = ap.parse_args()
    if a.what == "check":
        raise SystemExit(not check())
    if a.what == "level":
        from aquarium.tools import scene_glb
        maps = {}
        for v in json.loads((AQ / "scene" / "open-water.json").read_text())["waters"]:
            maps["T_OpenWater_" + v.replace("-", "_").title()] = (ambient("open-water", v, f"{v}.hdr").name, "hdr")
        print(scene_glb.write_spec("open-water", maps=maps))
    for v in a.views:
        if a.what == "ambient":
            print(ambient(v))
            continue
        w = block(v)
        c, _ = picture(w, a.things, tuple(a.size), a.look, a.turn, a.fov)
        print(sheet([(v, developed(c, w["exposure"])), *((Path(p).stem, p) for p in a.photo)], renders() / "open-water" / f"{v}.png"))


if __name__ == "__main__":
    main()
