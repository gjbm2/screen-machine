"""Bubbles as a moving film on the processor, and the checks of their shaders. The HLSL of aquarium/unreal/Shaders/bubbles*.hlsl itself is compiled
here as C++ and draws the picture: what the film shows is what Unreal is given. No Unreal, no graphics card.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.bubbles_film tape                              # birds of penguins_motion.py going in: kept in ~/.cache
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.bubbles_film sheet OUT.jpg SHOT [t t t ...]    # moments, side by side
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.bubbles_film film OUT.mp4 SHOT [seconds [width [frames a second]]]
    python -m aquarium.tools.bubbles_film compile                                                         # Microsoft's compiler, in the shape Unreal gives a Custom node
    python -m aquarium.tools.bubbles_film cost                                                            # milliseconds a tick, twelve birds going in at once

SHOTS (below): `sea` the owner's picture (birds going down steeply through blue water), `side` one bird from beside, `tank` a filter's
stream, a breath let go of and single bubbles, near to. A scene's own film can draw its air with `Lib().draw(...)` over its own picture.
"""
from __future__ import annotations

import ctypes
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from aquarium.service.world import bubbles as B

ROOT = Path(__file__).resolve().parents[2]
SHADERS = ROOT / "aquarium" / "unreal" / "Shaders"
KEPT = Path.home() / ".cache" / "sm-aquarium-film"
QUADS = 256                                                         # a point's quads in the mesh: LINES of haze, the rest bubbles
LINES = 24                                                          # BB_LINES in bubbles.hlsl
LOOK = (0.026, 1.10, 1.3, 1.7)                                       # haze, threads, least size (half pixels), whiteness of a crowd

SHIM = r"""
#include <cmath>
#include <cstdint>
#include <cstring>
#include <algorithm>
#include <vector>
typedef uint32_t uint;
struct int3 { int x, y, z; int3(int a, int b, int c) : x(a), y(b), z(c) {} };
struct float2 { float x, y; float2() = default; float2(float a, float b) : x(a), y(b) {} };
struct float3 { float x, y, z; float3() = default; float3(float a, float b, float c) : x(a), y(b), z(c) {} };
struct float4 { union { struct { float x, y, z, w; }; float3 xyz; float3 rgb; }; float4() = default; float4(float a, float b, float c, float d) : x(a), y(b), z(c), w(d) {} };
#define OPS2(op) static inline float2 operator op(float2 a, float2 b) { return float2(a.x op b.x, a.y op b.y); } \
	static inline float3 operator op(float3 a, float3 b) { return float3(a.x op b.x, a.y op b.y, a.z op b.z); } \
	static inline float2 operator op(float2 a, float b) { return float2(a.x op b, a.y op b); } \
	static inline float3 operator op(float3 a, float b) { return float3(a.x op b, a.y op b, a.z op b); }
OPS2(+) OPS2(-) OPS2(*) OPS2(/)
static inline float dot(float2 a, float2 b) { return a.x * b.x + a.y * b.y; }
static inline float dot(float3 a, float3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static inline float3 cross(float3 a, float3 b) { return float3(a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x); }
static inline float clamp(float x, float a, float b) { return x < a ? a : x > b ? b : x; }
static inline float length(float3 a) { return sqrtf(dot(a, a)); }
static inline float saturate(float a) { return a < 0 ? 0 : a > 1 ? 1 : a; }
static inline float frac(float a) { return a - floorf(a); }
static inline float3 frac(float3 a) { return float3(frac(a.x), frac(a.y), frac(a.z)); }
static inline float3 floor(float3 a) { return float3(floorf(a.x), floorf(a.y), floorf(a.z)); }
static inline float3 exp(float3 a) { return float3(expf(a.x), expf(a.y), expf(a.z)); }
static inline float max(float a, float b) { return a > b ? a : b; }
static inline float min(float a, float b) { return a < b ? a : b; }
static inline float lerp(float a, float b, float t) { return a + (b - a) * t; }
static inline float3 lerp(float3 a, float3 b, float t) { return a + (b - a) * t; }
static inline float smoothstep(float a, float b, float x) { float t = saturate((x - a) / (b - a)); return t * t * (3 - 2 * t); }
struct Texture2D { const float *p; int w; float4 Load(int3 i) const { const float *q = p + 4 * ((size_t)i.y * w + i.x); return float4(q[0], q[1], q[2], q[3]); } };
#define out
"""

# the Custom nodes as a scene's script wires them: files, inputs, what they give besides their return, and which programs they run in
MOVE = "float3 WP, float3 Eye, float Px, float2 UV0, float2 UV1, float Old, Texture2D Points, float3 Right, float3 Up, float Near, float4 Grid, float4 Look"
LIGHT = "float3 WP, float3 Eye, float3 Fwd, float Near, float2 UV0, float4 Tell, float3 Right, float3 Up, float4 Grid, float4 Look"
WATER = ", float4 Top, float4 Side, float4 Deep, float4 Loss"
NODES = {"bubbles_move": (("bubbles", "bubbles_move"), MOVE, "float4 Tell", "vs"),
         "bubbles_light": (("bubbles", "bubbles_water", "bubbles_light"), LIGHT + WATER, "float Cover", "ps"),
         "bubbles_coat": (("bubbles_coat",), "float3 P, float3 N, float Coat", "", "ps")}


def text(name):
    return (SHADERS / f"{name}.hlsl").read_text()


def _source():
    shared = re.sub(r"\bout (float\d?) (\w+)", r"\1 &\2", text("bubbles"))
    water = text("bubbles_water")
    cut = water.index("bw.Top = Top;")
    fill = water[cut:water.index("#define", cut)]
    macros = water[water.index("#define", cut):]
    ref = lambda s: s.replace("Texture2D Points", "const Texture2D &Points")       # noqa: E731
    return SHIM + shared + water[:cut] + macros + f"""
static float3 bubbles_move({ref(MOVE)}, float4 &Tell) {{
{text('bubbles_move')}
}}
static float3 bubbles_light({LIGHT}, float &Cover) {{
{text('bubbles_light')}
}}
static float bubbles_coat(float3 P, float3 N, float Coat) {{
{text('bubbles_coat')}
}}
struct View {{ float eye[3], fwd[3], right[3], up[3]; float f, w, h, near; float grid[4], look[4], top[4], side[4], deep[4], loss[4]; float t; }};
#define V3(q) float3(q[0], q[1], q[2])
#define V4(q) float4(q[0], q[1], q[2], q[3])
static void water(const View *v) {{ float4 Top = V4(v->top), Side = V4(v->side), Deep = V4(v->deep), Loss = V4(v->loss); {fill} }}
""" + r"""
// where the quads of these rows are. at: a bubble's middle and half size, cm (n x 4); tell: what the mesh's corner sends on; ribbon: the four corners of each
// haze quad, place 3 and tell 4 (n x lines / quads x 4 x 7)
extern "C" void place(const View *v, int rows, const float *points, int width, float *at, float *tell, float *ribbon) {
	Texture2D P{points, width}; water(v);
	int n = (int)v->grid[0], q = (int)v->grid[1];
	float3 E = V3(v->eye), F = V3(v->fwd), R = V3(v->right), U = V3(v->up);
	#pragma omp parallel for
	for (int i = 0; i < rows * n * q; i++) { int row = i / (n * q), s = i / q % n, k = i % q; float4 T, T2;
		float2 uv1(s + (k + 0.5f) / q, row);
		auto corner = [&](float x, float y, float4 &t) { return bubbles_move(float3(0, 0, 0), E, 0.5f / v->f, float2(x, y), uv1, 0, P, R, U, v->near, V4(v->grid), V4(v->look), t); };
		if (k < BB_LINES) { float *o = ribbon + 28 * ((row * n + s) * BB_LINES + k); float most = 0; float3 m(0, 0, 0);
			for (int c = 0; c < 4; c++, o += 7) { float3 p = corner(c & 1, c >> 1, T); o[0] = p.x; o[1] = p.y; o[2] = p.z; memcpy(o + 3, &T, 16); most = max(most, T.x); m = m + p * 0.25f; }
			at[4 * i] = m.x; at[4 * i + 1] = m.y; at[4 * i + 2] = m.z; at[4 * i + 3] = 0; tell[4 * i] = most; continue; }
		float3 p = corner(1, 0.5f, T), m = corner(0.5f, 0.5f, T2);
		at[4 * i] = m.x; at[4 * i + 1] = m.y; at[4 * i + 2] = m.z; at[4 * i + 3] = length(p - m); memcpy(tell + 4 * i, &T, 16); } }
struct Pane { const View *v; float *img; const float *z; int W, H; float3 E, F, R, U; long painted; };
static void lay(Pane &q, size_t j, float3 p, float2 uv, float4 T) { float cover; float *o = q.img + 3 * j;
	float3 col = bubbles_light(p, q.E, q.F, q.v->near, uv, T, q.R, q.U, V4(q.v->grid), V4(q.v->look), cover);
	o[0] = o[0] * (1 - cover) + col.x; o[1] = o[1] * (1 - cover) + col.y; o[2] = o[2] * (1 - cover) + col.z; q.painted++; }
static void ribbons(Pane &q, const float *c) {                          // one quad: corners 0 1 / 2 3
	float sx[4], sy[4], iz[4]; for (int i = 0; i < 4; i++) { float3 r = V3((c + 7 * i)) - q.E; float d = dot(r, q.F); if (d < 3) return; iz[i] = 1 / d; sx[i] = q.W * 0.5f + dot(r, q.R) / d * q.v->f; sy[i] = q.H * 0.5f - dot(r, q.U) / d * q.v->f; }
	for (int t = 0; t < 2; t++) { int id[3] = {t ? 3 : 0, t ? 2 : 1, t ? 1 : 2}; float X[3], Y[3]; for (int i = 0; i < 3; i++) { X[i] = sx[id[i]]; Y[i] = sy[id[i]]; }
		float A = (X[1] - X[0]) * (Y[2] - Y[0]) - (X[2] - X[0]) * (Y[1] - Y[0]); if (fabsf(A) < 1e-6f) continue;
		int x0 = std::max(0, (int)ceilf(std::min({X[0], X[1], X[2]}) - 0.5f)), x1 = std::min(q.W - 1, (int)floorf(std::max({X[0], X[1], X[2]}) - 0.5f)), y0 = std::max(0, (int)ceilf(std::min({Y[0], Y[1], Y[2]}) - 0.5f)), y1 = std::min(q.H - 1, (int)floorf(std::max({Y[0], Y[1], Y[2]}) - 0.5f));
		for (int y = y0; y <= y1; y++) for (int x = x0; x <= x1; x++) { float w[3], s = 0, px = x + 0.5f, py = y + 0.5f; bool in = true;
			for (int i = 0; i < 3; i++) { int a = (i + 1) % 3, b = (i + 2) % 3; w[i] = ((X[a] - px) * (Y[b] - py) - (X[b] - px) * (Y[a] - py)) / A; if (w[i] < 0 || (t && w[i] == 0)) in = false; w[i] *= iz[id[i]]; s += w[i]; }
			if (!in) continue; float d = 1 / s; size_t j = (size_t)y * q.W + x; if (q.z[j] > 0 && q.z[j] < d) continue;
			float g[7] = {0, 0, 0, 0, 0, 0, 0}, uv[2] = {0, 0}; for (int i = 0; i < 3; i++) { float k = w[i] * d; for (int m = 0; m < 7; m++) g[m] += k * c[7 * id[i] + m]; uv[0] += k * (id[i] & 1); uv[1] += k * (id[i] >> 1); }
			lay(q, j, V3(g), float2(uv[0], uv[1]), V4((g + 3))); } } }
// drawn over a picture in linear light; z: distance along the view of what is already there (cm, 0: nothing). Within a trail the haze first, then the bubbles, unsorted, as the engine does it.
extern "C" long draw(const View *v, int rows, const int *order, const float *at, const float *tell, const float *ribbon, float *img, const float *z) {
	water(v); int per = (int)(v->grid[0] * v->grid[1]), lines = (int)v->grid[0] * BB_LINES; Pane q{v, img, z, (int)v->w, (int)v->h, V3(v->eye), V3(v->fwd), V3(v->right), V3(v->up), 0};
	for (int o = 0; o < rows; o++) { for (int i = 0; i < lines; i++) { const float *c = ribbon + 28 * ((size_t)order[o] * lines + i); if (c[3] > 0.002f || c[17] > 0.002f) ribbons(q, c); }
		for (int i = order[o] * per; i < (order[o] + 1) * per; i++) { if (tell[4 * i] <= 0 || at[4 * i + 3] <= 0) continue;
			float3 c(at[4 * i], at[4 * i + 1], at[4 * i + 2]), r = c - q.E; float d = dot(r, q.F); if (d < 3) continue;
			float cx = q.W * 0.5f + dot(r, q.R) / d * v->f, cy = q.H * 0.5f - dot(r, q.U) / d * v->f, s = at[4 * i + 3] / d * v->f;
			int x0 = std::max(0, (int)ceilf(cx - s - 0.5f)), x1 = std::min(q.W - 1, (int)floorf(cx + s - 0.5f)), y0 = std::max(0, (int)ceilf(cy - s - 0.5f)), y1 = std::min(q.H - 1, (int)floorf(cy + s - 0.5f));
			for (int y = y0; y <= y1; y++) for (int x = x0; x <= x1; x++) { size_t j = (size_t)y * q.W + x; if (z[j] > 0 && z[j] < d) continue;
				float a = (x + 0.5f - cx) / s, b = (cy - y - 0.5f) / s; lay(q, j, c + (q.R * a + q.U * b) * at[4 * i + 3], float2(a * 0.5f + 0.5f, b * 0.5f + 0.5f), V4((tell + 4 * i))); } } }
	return q.painted; }
// a plain body: corners pos 3, normal 3, colour 3, resting place 3, resting normal 3
extern "C" void body(const View *v, int nt, const int *tri, const float *V, float coat, float *img, float *z) {
	water(v); int W = (int)v->w, H = (int)v->h; float3 E = V3(v->eye), F = V3(v->fwd), R = V3(v->right), U = V3(v->up);
	for (int t = 0; t < nt; t++) { const float *q[3]; float sx[3], sy[3], iz[3]; bool ok = true;
		for (int c = 0; c < 3; c++) { q[c] = V + 15 * tri[3 * t + c]; float3 r = V3(q[c]) - E; float d = dot(r, F); if (d < 4) { ok = false; break; } iz[c] = 1 / d; sx[c] = W * 0.5f + dot(r, R) / d * v->f; sy[c] = H * 0.5f - dot(r, U) / d * v->f; }
		if (!ok) continue; float A = (sx[1] - sx[0]) * (sy[2] - sy[0]) - (sx[2] - sx[0]) * (sy[1] - sy[0]); if (fabsf(A) < 1e-9f) continue;
		int x0 = std::max(0, (int)std::min({sx[0], sx[1], sx[2]})), x1 = std::min(W - 1, (int)std::max({sx[0], sx[1], sx[2]}) + 1), y0 = std::max(0, (int)std::min({sy[0], sy[1], sy[2]})), y1 = std::min(H - 1, (int)std::max({sy[0], sy[1], sy[2]}) + 1);
		for (int y = y0; y <= y1; y++) for (int x = x0; x <= x1; x++) { float w[3], s = 0, px = x + 0.5f, py = y + 0.5f; bool in = true;
			for (int c = 0; c < 3; c++) { int a = (c + 1) % 3, b = (c + 2) % 3; w[c] = ((sx[a] - px) * (sy[b] - py) - (sx[b] - px) * (sy[a] - py)) / A; if (w[c] < 0) in = false; w[c] *= iz[c]; s += w[c]; }
			if (!in) continue; float d = 1 / s; size_t j = (size_t)y * W + x; if (z[j] > 0 && z[j] <= d) continue; z[j] = d;
			float g[15]; for (int i = 0; i < 15; i++) g[i] = (w[0] * q[0][i] + w[1] * q[1][i] + w[2] * q[2][i]) / s;
			float3 P = V3(g), N = V3((g + 3)), I = P - E; N = N * (1 / max(length(N), 1e-6f)); float away = length(I); I = I * (1 / away); if (dot(N, I) > 0) N = N * -1.0f;
			float deep = max(v->grid[2] - P.z, 0.0f) * 0.01f; float3 rn = V3((g + 12)); rn = rn * (1 / max(length(rn), 1e-6f));
			float c = coat > 0 ? bubbles_coat(V3((g + 9)), rn, coat) : 0;
			float3 light = BB_ROOM(float3(0, 0, 1), deep) * (saturate(N.z * 0.75f + 0.25f) * 0.8f + 0.16f) + BB_ROOM(float3(-F.x, -F.y, 0), deep) * 1.0f;
			float3 refl = BB_ROOM(I - N * (2 * dot(I, N)), deep); float face = 1 + dot(I, N);
			float3 col = V3((g + 6)) * light + refl * (0.02f + 0.10f * face * face * face);
			col = lerp(col, light * 0.60f + refl * 0.25f, c * 0.90f);
			float path = max(away - v->near * away / d, 0.0f) * 0.01f; col = BB_THROUGH(col, I, path); float *o = img + 3 * j; o[0] = col.x; o[1] = col.y; o[2] = col.z; } } }
static float wave(float x, float y, float t) { return 0.5f * sinf(1.9f * x + 0.7f * y - 2.1f * t) + 0.35f * sinf(-1.3f * x + 3.1f * y - 2.9f * t + 1) + 0.25f * sinf(4.3f * x + 2.6f * y - 4.0f * t + 2) + 0.16f * sinf(-6.7f * x + 5.2f * y - 5.6f * t + 4) + 0.10f * sinf(9.8f * x - 7.9f * y - 7.0f * t); }
extern "C" void room(const View *v, float ruffle, float floor_, float *img) { water(v); int W = (int)v->w, H = (int)v->h; float3 E = V3(v->eye), F = V3(v->fwd), R = V3(v->right), U = V3(v->up);
	for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) { float3 d = F + R * ((x + 0.5f - W * 0.5f) / v->f) + U * ((H * 0.5f - y - 0.5f) / v->f); d = d * (1 / length(d)); float3 c;
		if (d.z > 1e-3f) { float far = (v->grid[2] - E.z) / d.z * 0.01f; float hx = E.x * 0.01f + d.x * far, hy = E.y * 0.01f + d.y * far, e = 0.02f + 0.004f * far, s = ruffle * exp(-0.02f * far);
			float gx = s * (wave(hx + e, hy, v->t) - wave(hx - e, hy, v->t)) / (2 * e), gy = s * (wave(hx, hy + e, v->t) - wave(hx, hy - e, v->t)) / (2 * e);
			float3 N(gx, gy, -1); N = N * (1 / length(N)); float ci = -dot(d, N); float t2 = 1 - 1.7769f * (1 - ci * ci); float open = smoothstep(-0.10f, 0.25f, t2);
			float3 m = d + N * (2 * ci); m.z = -fabsf(m.z); c = lerp(bw.room(m, 0), V3(v->top) * 0.8f, open); c = BB_THROUGH(c, d, far); }
		else { c = bw.own(d); if (floor_ < 0 && d.z < -1e-3f) { float far = (floor_ - E.z) / d.z * 0.01f; float hx = E.x * 0.01f + d.x * far, hy = E.y * 0.01f + d.y * far;
			float n = 1 - fabsf(sinf(5 * hx + 1.6f * sinf(3.3f * hy + 1.3f * v->t)) * sinf(4.4f * hy + 1.5f * sinf(3.9f * hx - 1.1f * v->t))); float deep = (v->grid[2] - floor_) * 0.01f;
			c = BB_THROUGH(BB_ROOM(float3(0, 0, 1), deep) * (0.30f + 0.30f * n * n * n * n), d, far); } }
		float *o = img + 3 * ((size_t)y * W + x); o[0] = c.x; o[1] = c.y; o[2] = c.z; } }
"""


ptr = lambda q: q.ctypes.data_as(ctypes.c_void_p)                                       # noqa: E731
f32 = lambda q: np.ascontiguousarray(q, np.float32)                                     # noqa: E731
UE = lambda q: np.stack([-q[..., 2], q[..., 0], q[..., 1]], -1) * 100.0                 # noqa: E731  metres, y up -> Unreal's centimetres
DIR = lambda q: np.stack([-q[..., 2], q[..., 0], q[..., 1]], -1)                        # noqa: E731


class Lib:
    """The shaders, compiled once for each state of their text."""

    def __init__(self):
        body = _source()
        folder = Path(tempfile.gettempdir()) / "sm-bubbles-film"
        folder.mkdir(exist_ok=True)
        so = folder / f"bubbles-{hashlib.sha1(body.encode()).hexdigest()[:12]}.so"
        if not so.exists():
            src = so.with_suffix(f".{os.getpid()}.cpp")
            src.write_text(body)
            subprocess.run(["g++", "-O2", "-march=native", "-ffast-math", "-fsingle-precision-constant", "-fpermissive", "-shared", "-fPIC", "-w", str(src), "-o", f"{so}.{os.getpid()}"], check=True)
            os.replace(f"{so}.{os.getpid()}", so)
        self.c = ctypes.CDLL(str(so))
        self.c.draw.restype = ctypes.c_long

    def view(self, eye, target, size, field, water, surface, near=0.0, t=0.0, look=LOOK, points=128, quads=QUADS):
        """eye, target: metres, y up. field: across the picture, radians."""
        eye, target = UE(np.asarray(eye, float)), UE(np.asarray(target, float))
        f = target - eye
        f /= np.linalg.norm(f)
        r = np.cross([0, 0, 1.0], f)
        r /= np.linalg.norm(r)
        u = np.cross(f, r)
        v = np.concatenate([eye, f, r, u, [size[0] / 2 / np.tan(field / 2), size[0], size[1], near], [points, quads, surface * 100, 0], look,
                            water["top"], water["side"] + (0,), water["deep"] + (0,), water["loss"] + (0,), [t]])
        return f32(v)

    def place(self, view, texels):
        """Where each quad is (cm) and half its size, what it tells its pixels, and the corners of the haze's ribbons: place and tell."""
        n = len(texels) * int(view[16])
        at, tell, ribbon = np.zeros((n * int(view[17]), 4), np.float32), np.zeros((n * int(view[17]), 4), np.float32), np.zeros((n, LINES, 4, 7), np.float32)
        self.c.place(ptr(view), len(texels), ptr(f32(texels)), texels.shape[1], ptr(at), ptr(tell), ptr(ribbon))
        return at, tell, ribbon

    def draw(self, view, texels, img, z):
        """The bubbles over a picture (h x w x 3, linear, float32) with its distances (h x w, cm along the view, 0: nothing there)."""
        if not len(texels):
            return 0
        at, tell, ribbon = self.place(view, texels)
        per = len(at) // len(texels)
        far = [(-(np.average(at[i * per:(i + 1) * per, :3], 0, tell[i * per:(i + 1) * per, 0] + 1e-9) - view[:3]) @ view[3:6]) for i in range(len(texels))]
        order = np.argsort(far).astype(np.int32)
        return self.c.draw(ptr(view), len(texels), ptr(order), ptr(at), ptr(tell), ptr(ribbon), ptr(img), ptr(z))


# ---------------------------------------------------------------- the birds: penguins_motion.py's own bodies, going in off an edge

def _bird(seed, speed, steep, yaw, seconds, deep):
    """One bird leaving an edge half a metre up; from then on it is its own wings and reflexes. Its wishes: go down steeply to `deep`, level out, come up."""
    from aquarium.tools import penguins_motion as M
    pool = SimpleNamespace(top=0.0, deep=0.0, floor=lambda x, z: np.full(np.shape(x), -40.0))
    w = M.Pond(1, seed, pool, mind=False, at=[0, .45, -200.0], yaw=yaw)
    c, s = np.cos(-steep * .8), np.sin(-steep * .8)
    w.swim.R[0] = w.swim.R[0] @ np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    f = -w.swim.R[0][:, 2]
    w.swim.start(np.array([[f[0] * speed, -.8, f[2] * speed]]))
    m, out = w.reflex, []
    m.afloat[:] = False
    last = w.swim.X[0].copy()
    for k in range(int(seconds * 120)):
        t = k / 120
        y = w.swim.X[0, 1]
        down = t < 9 and y > -deep
        m.speed[:] = 1.9 if down else 1.4
        m.climb[:] = -min(steep, M.STEEP) if down else float(np.clip(.8 * (-deep * .8 - y), -.3, .4))
        m.turn[:] = .35 * np.sin(.9 * t + seed)
        w.step()
        if k % 2 == 1:
            s = w.state()
            X = s["X"][0]
            out.append({"X": X, "R": s["R"][0], "V": (X - last) * 60, "work": float(m.beating[0]), **{q: s[q][0] for q in M.Birds.POSE}})
            last = X.copy()
    return {q: np.array([o[q] for o in out]) for q in out[0]}


def tape():
    """Five birds' dives, each its own (speed off the edge, slope, heading), kept until penguins_motion.py or swim.py changes."""
    from aquarium.tools import penguins_motion as M
    key = hashlib.sha1(b"".join(Path(f).read_bytes() for f in (M.__file__, M.W.__file__)) + _bird.__code__.co_code).hexdigest()[:12]
    path = KEPT / f"bubbles-dives-{key}.npz"
    if not path.exists():
        KEPT.mkdir(parents=True, exist_ok=True)
        got = {}
        for i, (speed, steep, yaw, deep) in enumerate(((1.8, .80, 1.2, 6.0), (2.2, .75, 1.9, 5.0), (1.5, .80, .7, 7.0), (2.0, .70, 1.5, 4.0), (1.7, .80, 2.3, 6.0))):
            for q, v in _bird(i, speed, steep, yaw, 12.0, deep).items():
                got[f"{q}{i}"] = v
        np.savez(path, **got)
    d = np.load(path)
    return [{k[:-1]: d[k] for k in d.files if k.endswith(str(i))} for i in range(5)]


SEA = {"top": (2.3, 3.3, 3.5, .66), "side": (.0008, .042, .21), "deep": (.0003, .004, .040), "loss": (.20, .060, .040)}
POOL = {"top": (3.0, 3.4, 3.2, .66), "side": (.030, .42, .33), "deep": (.05, .40, .30), "loss": (.30, .085, .080)}


def _cast(rows):
    """(which dive, starts at, moved to): the same five paths used by as many birds as a shot wants."""
    return [(i, t0, np.array(at, float)) for i, t0, at in rows]


def _tank(air):
    air.stream((-.42, -.62, -.55), 5.0, radius=.7, velocity=(.45, -.05, .05), width=.008)          # a filter's outlet
    air.breath((.08, -.68, -.6), 45.0, seconds=.7, radius=3.5, velocity=(0, .1, .1))               # a turtle's breath
    for i in range(4):
        air.breath((.36 + .03 * i, -.72 + .11 * i, -.5), .03, seconds=0.0, radius=1.4 + .3 * i, width=.002)      # a fish's


SHOTS = {
    # birds, camera(t, state) -> eye, target; field; water; surface; floor
    "side": dict(birds=[(0, 0.0, (0, 0, 197.0))], follow=(0.25, .35, 2.5), field=1.0, water=SEA),
    "sea": dict(spec={"rows": 24}, birds=[(0, 0.0, (-2.2, 0, 196.0)), (1, .7, (.4, 0, 195.0)), (2, 1.5, (-1.0, 0, 194.0)), (3, 2.1, (1.6, 0, 196.2)), (4, 2.6, (.2, 0, 197.0)), (0, 3.3, (.5, 0, 195.6)),
                       (2, 3.9, (-2.6, 0, 197.0)), (4, 4.6, (2.3, 0, 194.5)), (1, 5.3, (-1.8, 0, 195.8)), (3, 6.0, (0.0, 0, 197.2))], eye=(.6, -2.7, .7), look=(.6, -1.85, -4.5), field=1.12, water=SEA),
    "tank": dict(birds=[], more=_tank, eye=(0, -.42, .65), look=(0, -.40, -.6), field=.95, water=POOL),
}


class Shot:
    def __init__(self, name, size):
        from aquarium.tools import penguins_motion as M
        self.M, self.s, self.size, self.lib = M, SHOTS[name], size, Lib()
        self.cast = _cast(self.s["birds"])
        self.tapes = tape() if self.cast else []
        self.air = B.Bubbles(self.s.get("spec", {}), surface=0.0, seed=1)
        self.birds = self.air.coats(len(self.cast)) if self.cast else None
        self.k, self.aim, self.eye = 0, None, None
        if self.cast:
            rest = M.points({q: np.zeros_like(self.tapes[0][q][:1]) for q in M.Birds.POSE})
            self.rest = np.stack([rest[:, 2], rest[:, 0], rest[:, 1]], 1) * 100
            self.restn = self._normals(self.rest)
        if "more" in self.s:
            self.s["more"](self.air)

    def _normals(self, P):
        F, N = self.M.FACES, np.zeros_like(P)
        n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
        for c in range(3):
            np.add.at(N, F[:, c], n)
        return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)

    def now(self):
        """Every bird's state at this tick: before its start it waits high and dry."""
        X, R, V, work, on = (np.zeros((len(self.cast), 3)), np.tile(np.eye(3), (len(self.cast), 1, 1)), np.zeros((len(self.cast), 3)), np.zeros(len(self.cast)), [])
        for j, (i, t0, at) in enumerate(self.cast):
            k = self.k - int(t0 * 60)
            on.append(k if 0 <= k < len(self.tapes[i]["X"]) else -1)
            X[j] = (0, 3 + j, 0)
            if on[-1] >= 0:
                X[j], R[j], V[j], work[j] = self.tapes[i]["X"][k] + at, self.tapes[i]["R"][k], self.tapes[i]["V"][k], self.tapes[i]["work"][k]
        return X, R, V, work, on

    def to(self, t):
        dt = 1 / 60
        while self.k < int(round(t * 60)):
            if self.cast:
                X, R, V, work, _ = self.now()
                self.birds.follow(dt, X, R, V, work)
            self.air.step(dt, self.s.get("flow"))
            self.k += 1
            if "follow" in self.s:
                p = self.now()[0][0]
                self.aim = p.copy() if self.aim is None else self.aim + (p - self.aim) * .10

    def picture(self):
        s, t = self.s, self.k / 60
        if "follow" in s:
            look = self.aim if self.aim is not None else self.now()[0][0]
            eye = look + np.array(s["follow"])
            eye[1] = min(eye[1], -.25)
        else:
            eye, look = np.array(s["eye"]), np.array(s["look"])
        w, h = self.size
        view = self.lib.view(eye, look, self.size, s["field"], s["water"], 0.0, near=s.get("near", 0.0), t=t, look=s.get("bubbles", LOOK), points=self.air.m)
        img, z = np.zeros((h, w, 3), np.float32), np.zeros((h, w), np.float32)
        self.lib.c.room(ptr(view), ctypes.c_float(s.get("ruffle", .035)), ctypes.c_float(s.get("floor", 0.0) * 100), ptr(img))
        if self.cast:
            X, R, _, _, on = self.now()
            tri = np.ascontiguousarray(self.M.FACES, np.int32)
            for j, k in enumerate(on):
                if k >= 0:
                    tp = self.tapes[self.cast[j][0]]
                    P = self.M.points({q: tp[q][k:k + 1] for q in self.M.Birds.POSE}) @ R[j].T + X[j]
                    U = UE(P)
                    V = f32(np.hstack([U, self._normals(U), self.M.COLOURS, self.rest, self.restn]))
                    self.lib.c.body(ptr(view), len(tri), ptr(tri), ptr(V), ctypes.c_float(self.birds.coat[j]), ptr(img), ptr(z))
        _, texels = self.air.points()
        self.painted = self.lib.draw(view, texels, img, z)
        c = np.clip(img * s.get("expose", 1.0), 0, None)
        c = c * (1 + c / 6.0) / (1 + c)                                     # a soft shoulder, as a camera's
        v = np.where(c <= .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - .055)
        return (np.clip(v, 0, 1) * 255 + np.random.default_rng(self.k).random(v.shape)).clip(0, 255).astype(np.uint8)


def sheet(path, name, times, size=(960, 540), cols=3):
    from PIL import Image, ImageDraw
    shot, tiles = Shot(name, size), []
    for t in times:
        shot.to(t)
        t0 = time.time()
        im = Image.fromarray(shot.picture())
        ImageDraw.Draw(im).text((8, 6), f"{name} {t:.2f} s", fill=(255, 255, 160))
        tiles.append(im)
        print(f"{t:.2f} s: {shot.air.report()}, {time.time() - t0:.2f} s to draw, {shot.painted / size[0] / size[1]:.2f} times the picture painted", flush=True)
    rows = (len(tiles) + cols - 1) // cols
    big = Image.new("RGB", (cols * size[0], rows * size[1]))
    for i, im in enumerate(tiles):
        big.paste(im, (i % cols * size[0], i // cols * size[1]))
    big.save(path, quality=92)


def film(path, name, seconds=9.0, width=640, fps=20, start=0.0):
    from aquarium.tools.scene_film import Film
    size = (width, width * 9 // 16 // 2 * 2)
    shot, out = Shot(name, size), Film(path, (width, width * 9 // 16 // 2 * 2), fps)
    for i in range(int(seconds * fps)):
        shot.to(start + i / fps)
        out.add(shot.picture())
    out.close()


def cost(birds=12, seconds=8.0):
    """Milliseconds a tick with every bird going in within the same two seconds and all of them trailing."""
    tapes = tape()
    air = B.Bubbles({"rows": 2 * birds + 4}, surface=0.0, seed=1)
    b = air.coats(birds)
    took = []
    for k in range(int(seconds * 60)):
        i = [(j % 5, min(max(k - j * 10, 0), 700)) for j in range(birds)]
        X, R, V, w = (np.array([tapes[a][q][n] for a, n in i]) for q in ("X", "R", "V", "work"))
        X = X + np.arange(birds)[:, None] * [.6, 0, .4]
        t = time.perf_counter()
        b.follow(1 / 60, X, R, V, w)
        air.step(1 / 60)
        m = time.perf_counter()
        air.rows()
        took.append((m - t, time.perf_counter() - m))
    q = np.array(took[60:]) * 1000
    print(f"{birds} birds, {air.report()}: step {np.median(q[:, 0]):.2f} ms at the median, {np.percentile(q[:, 0], 99):.2f} at the 99th; rows {np.median(q[:, 1]):.2f} and {np.percentile(q[:, 1], 99):.2f}")
    return q


def compile_all() -> bool:
    """Each node in a function of the shape the engine makes for it, through dxc."""
    from aquarium.tools.common import win, workspace
    dxc = sorted(Path("/mnt/c/Program Files (x86)/Windows Kits/10/bin").glob("*/x64/dxc.exe"))[-1]
    folder = workspace() / "assets" / "bubbles" / "check"
    folder.mkdir(parents=True, exist_ok=True)
    good = True
    for name, (files, ins, outs, stage) in NODES.items():
        got = [o.split() for o in outs.split(",") if o.strip()]
        decl, sig, args = "", [], []
        for i, q in enumerate(ins.split(",")):
            ty, n = q.split()
            if ty == "Texture2D":
                decl += f"{ty} g{n};\n"
                args.append("g" + n)
            else:
                sig.append(f"{ty} i{n} : A{i}")
                args.append("i" + n)
        back = "float" if name == "bubbles_coat" else "float3"
        node = f"{back} Node({ins}{''.join(f', inout {t} {n}' for t, n in got)})\n{{\n" + "\n".join(text(f) for f in files) + "\n}\n"
        call = "Node(" + ", ".join(args + [n for _, n in got]) + ")"
        rest = "".join(f" + {n}.x" for _, n in got)
        f = folder / f"{name}.hlsl"
        f.write_text(f"{decl}{node}float4 main({', '.join(sig)}) : {'SV_Target' if stage == 'ps' else 'SV_Position'}\n{{\n" + "".join(f"  {t} {n} = 0;\n" for t, n in got)
                     + f"  float4 r = 0; r.{'x' if back == 'float' else 'xyz'} = {call};\n  return r{rest};\n}}\n")
        p = subprocess.run([str(dxc), "-T", f"{stage}_6_6", "-E", "main", "-HV", "2021", "-Fo", win(folder) + f"\\{name}.dxil", win(f)], capture_output=True, text=True, errors="replace")
        said = (p.stdout + p.stderr).strip()
        good &= p.returncode == 0
        print(f"{name} {stage}: {'compiles' if p.returncode == 0 else 'DOES NOT COMPILE'}" + (f"\n{said[:1500]}" if said else ""))
    return good


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    if a[0] == "tape":
        for q in tape():
            print(np.round(q["X"][::60, :], 2).tolist(), "speed", np.round(np.linalg.norm(q["V"], axis=1)[::60], 2).tolist())
    elif a[0] == "sheet":
        sheet(a[1], a[2], [float(x) for x in a[3:]] or [1, 2, 3, 4, 5, 6])
    elif a[0] == "film":
        film(a[1], a[2], *(f(x) for f, x in zip((float, int, int, float), a[3:])))
    elif a[0] == "cost":
        cost()
    elif a[0] == "compile":
        raise SystemExit(0 if compile_all() else 1)
    else:
        raise SystemExit(__doc__)
