"""Do the jellies' shaders place and light an animal as the drawn prototype does? The HLSL in aquarium/unreal/Shaders/jellies_*.hlsl itself is
compiled here as C++, given one row of points made from the prototype's world (glow.py), and compared with glow.py's own surface; a picture is drawn
from the same text; and every shader goes through Microsoft's HLSL compiler in the shape the engine gives a Custom node. No Unreal, no graphics card.

    python -m aquarium.tools.jellies_shader_check [move] [compile] [picture] [--out FILE.png] [--size 1280x960] [--at SECONDS] [--scene one|tank|service]
                                                  [--species 0|1] [--mesh FILE.glb] [--zoom 1] [--tint R,G,B]
    JELLIES_SHADERS=<folder>      # drafts there instead of aquarium/unreal/Shaders
    JELLIES_PROTO=<folder>        # another copy of glow.py, bell.py, world.py, film.py
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import math
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

from aquarium.tools.common import AQ, REPO, assets, win, workspace

SHADERS = Path(os.environ.get("JELLIES_SHADERS", AQ / "unreal" / "Shaders"))
PROTO = Path(os.environ.get("JELLIES_PROTO", REPO / "research_notes" / "Aquarium views" / "prototypes" / "jelly-glow"))
W, ROWS = 576, 80
TAU = 2 * math.pi

SHIM = r"""
#include <cmath>
#include <cstring>
#include <vector>
#include <algorithm>
struct int3 { int x, y, z; int3(int a, int b, int c) : x(a), y(b), z(c) {} };
struct float2 { union { struct { float x, y; }; struct { float r, g; }; }; float2() = default; float2(float a, float b) : x(a), y(b) {} };
struct float3 { union { struct { float x, y, z; }; struct { float r, g, b; }; float2 xy; };
	float3() = default; float3(float a, float b, float c) : x(a), y(b), z(c) {} float3(float a) : x(a), y(a), z(a) {} };
struct float4 { union { struct { float x, y, z, w; }; struct { float r, g, b, a; }; float3 xyz; float3 rgb; };
	float4() = default; float4(float a_, float b_, float c, float d) : x(a_), y(b_), z(c), w(d) {} };
#define OPS2(op) static inline float2 operator op(float2 a, float2 b) { return float2(a.x op b.x, a.y op b.y); } \
	static inline float3 operator op(float3 a, float3 b) { return float3(a.x op b.x, a.y op b.y, a.z op b.z); } \
	static inline float4 operator op(float4 a, float4 b) { return float4(a.x op b.x, a.y op b.y, a.z op b.z, a.w op b.w); } \
	static inline float2 operator op(float2 a, float b) { return float2(a.x op b, a.y op b); } \
	static inline float3 operator op(float3 a, float b) { return float3(a.x op b, a.y op b, a.z op b); } \
	static inline float4 operator op(float4 a, float b) { return float4(a.x op b, a.y op b, a.z op b, a.w op b); } \
	static inline float2 operator op(float a, float2 b) { return float2(a op b.x, a op b.y); } \
	static inline float3 operator op(float a, float3 b) { return float3(a op b.x, a op b.y, a op b.z); }
OPS2(+) OPS2(-) OPS2(*) OPS2(/)
#undef OPS2
static inline float dot(float2 a, float2 b) { return a.x * b.x + a.y * b.y; }
static inline float dot(float3 a, float3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static inline float3 cross(float3 a, float3 b) { return float3(a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x); }
static inline float length(float3 a) { return sqrtf(dot(a, a)); }
static inline float3 normalize(float3 a) { return a * (1.0f / length(a)); }
#define ONE(f, g) static inline float f(float a) { return g(a); } static inline float2 f(float2 a) { return float2(g(a.x), g(a.y)); } \
	static inline float3 f(float3 a) { return float3(g(a.x), g(a.y), g(a.z)); }
ONE(abs, fabsf) ONE(exp, expf) ONE(sin, sinf) ONE(cos, cosf) ONE(floor, floorf)
static inline float sat1(float a) { return a < 0 ? 0 : a > 1 ? 1 : a; }
static inline float frac1(float a) { return a - floorf(a); }
ONE(saturate, sat1) ONE(frac, frac1)
static inline int min(int a, int b) { return a < b ? a : b; }
static inline int max(int a, int b) { return a > b ? a : b; }
static inline float min(float a, float b) { return a < b ? a : b; }
static inline float max(float a, float b) { return a > b ? a : b; }
static inline float3 max(float3 a, float b) { return float3(max(a.x, b), max(a.y, b), max(a.z, b)); }
static inline float pow(float a, float b) { return powf(a, b); }
static inline float3 pow(float3 a, float b) { return float3(powf(a.x, b), powf(a.y, b), powf(a.z, b)); }
static inline float clamp(float a, float lo, float hi) { return a < lo ? lo : a > hi ? hi : a; }
static inline float lerp(float a, float b, float t) { return a + (b - a) * t; }
static inline float3 lerp(float3 a, float3 b, float t) { return a + (b - a) * t; }
static inline float smoothstep(float a, float b, float x) { float t = sat1((x - a) / (b - a)); return t * t * (3 - 2 * t); }
// how much a value changes from one pixel to the next: the shader is run at both neighbours first, and what it asked about is remembered
static float Seen[3][16]; static int Asked = 0, Pass = 2;
static inline float fwidth(float a) { int i = Asked++; Seen[Pass][i] = a; return Pass < 2 ? 0.01f : fabsf(Seen[0][i] - a) + fabsf(Seen[1][i] - a); }
struct SamplerState {};
struct Level { int w, h; std::vector<float> v; };
struct Texture2D {
	const float *p; int w, h; std::vector<Level> small;
	float4 Load(int3 i) const { const float *q = p + 4 * ((size_t)i.y * w + i.x); return float4(q[0], q[1], q[2], q[3]); }
	void halve() { small.push_back({w, h, std::vector<float>(p, p + 4 * w * h)});
		while (small.back().w > 1 && small.back().h > 1) { const Level &a = small.back(); Level b{a.w / 2, a.h / 2, {}}; b.v.resize(4 * b.w * b.h);
			for (int y = 0; y < b.h; y++) for (int x = 0; x < b.w; x++) for (int c = 0; c < 4; c++) { float s = 0;
				for (int k = 0; k < 4; k++) s += a.v[4 * ((2 * y + k / 2) * a.w + 2 * x + k % 2) + c]; b.v[4 * (y * b.w + x) + c] = s / 4; }
			small.push_back(b); } }
	float4 one(int l, float u, float v) const { l = min(l, (int)small.size() - 1); const Level &a = small[l]; float x = frac1(u) * a.w - 0.5f, y = sat1(v) * a.h - 0.5f;
		int x0 = (int)floorf(x), y0 = (int)floorf(y); float fx = x - x0, fy = y - y0; float o[4] = {0, 0, 0, 0};
		for (int k = 0; k < 4; k++) { int xx = (x0 + k % 2 + a.w) % a.w, yy = min(max(y0 + k / 2, 0), a.h - 1); float g = (k % 2 ? fx : 1 - fx) * (k / 2 ? fy : 1 - fy);
			for (int c = 0; c < 4; c++) o[c] += g * a.v[4 * (yy * a.w + xx) + c]; } return float4(o[0], o[1], o[2], o[3]); }
};
// as a card reads a texture: the sharper direction sets how fine, and several readings are taken along the other
static float4 Texture2DSample(const Texture2D &t, SamplerState, float2 uv) {
	float a[2]; int i = Asked; fwidth(uv.x); fwidth(uv.y); if (Pass < 2 || t.small.empty()) return float4(0, 0, 0, 0);
	float d[2][2]; for (int k = 0; k < 2; k++) { d[k][0] = Seen[k][i] - uv.x; d[k][0] -= floorf(d[k][0] + 0.5f); d[k][1] = Seen[k][i + 1] - uv.y; a[k] = hypotf(d[k][0] * t.w, d[k][1] * t.h); }
	int big = a[1] > a[0]; float lo = max(max(a[0], a[1]) / 8, max(min(a[0], a[1]), 1e-3f)); int n = min(8, (int)ceilf(max(a[big] / lo, 1.0f))); float l = max(log2f(lo), 0.0f); int l0 = (int)l;
	float4 s(0, 0, 0, 0); for (int k = 0; k < n; k++) { float o = (k + 0.5f) / n - 0.5f, u = uv.x + o * d[big][0], v = uv.y + o * d[big][1];
		s = s + t.one(l0, u, v) * ((1 - (l - l0)) / n) + t.one(l0 + 1, u, v) * ((l - l0) / n); } return s; }
#define out
"""

TEX = lambda n: f"Texture2D {n}, SamplerState {n}Sampler"      # noqa: E731
PLACE = f"float3 LP, float3 WP, float3 Eye, float Px, float2 UV0, float2 UV1, float4 VC, float Row, float Old, {TEX('Points')}, float4 Form, float4 Strand, float4 Rim, float4 Arm, float Far"
LIGHT = (f"float3 WP, float3 Eye, float3 N, float4 Tell, float2 UV0, float2 UV1, {TEX('DrawTex')}, float4 Tint, float Body, float Glow, float Green, "
         "float4 Form, float4 Strand, float4 Rim, float4 Power, float4 Power2, float4 Hue, float4 Draw, float4 Own")
# the Custom nodes, as aq_jellies.py wires them: files, inputs, outputs, and which programs they run in
NODES = {
    "jellies_place": (("jellies_move", "jellies_place"), PLACE, "float3 Nrm, float4 Tell", "vs ps"),
    "jellies_light": (("jellies_light",), LIGHT, "", "ps"),
    "jellies_speck_move": (("jellies_speck_move",), f"float3 WP, float3 Eye, float Px, float2 UV0, float2 UV1, float Old, {TEX('Points')}, float3 Right, float3 Up, float Far", "float2 Tell", "vs ps"),
    "jellies_speck_light": (("jellies_speck_light",), "float2 UV0, float2 Tell, float4 Tint, float Specks, float Glow, float Bright", "", "ps"),
    "jellies_water": (("jellies_water",), "float3 WP, float4 Tint, float Water", "", "ps"),
    "jellies_grade": (("jellies_grade",), "float4 Scene, float2 Pixel, float Grain", "", "ps"),
}


def text(*names):
    return "\n".join((SHADERS / f"{n}.hlsl").read_text() for n in names)


def looks():
    """MOON, CRYSTAL and SPECKS out of aq_jellies.py without importing it: it needs the engine."""
    src = (Path(os.environ["JELLIES_PYTHON"]) if "JELLIES_PYTHON" in os.environ else AQ / "unreal" / "Python" / "aq_jellies.py").read_text()
    scope: dict = {}
    exec(re.search(r"^# -+ the look.*?(?=^# -+ )", src, re.S | re.M).group(0), scope)
    return scope


def library(folder: Path):
    def fn(name, ret="float3"):
        files, ins, outs, _ = NODES[name]
        sig = ", ".join([ins] + ["inout_ " + o.strip() for o in outs.split(",") if o.strip()])
        sig = re.sub(r"inout_ (\w+) (\w+)", r"\1 &\2", sig).replace("Texture2D ", "const Texture2D &")
        return f"static {ret} {name}({sig}) {{\n{text(*files)}\n}}\n"
    move = text("jellies_move")
    body = SHIM + fn("jellies_place").replace(move, "") + "".join(fn(n) for n in NODES if n != "jellies_place")
    # `out` marks what a method writes: a reference here. The methods move out of the function, as C++ has no Texture2D by value
    move = re.sub(r"\bout (float\d?) (\w+)", r"\1 &\2", move).replace("Texture2D T", "const Texture2D &T")
    body = body.replace("static float3 jellies_place(", move + "\nstatic float3 jellies_place(", 1)
    drive = r"""
struct Look { float4 Form, Strand, Rim, Arm, Power, Power2, Hue, Draw, Own; };
struct View { float3 Eye; float Px; int w, h; float f, cx, cy, Far; float4 Tint; float Body, Glow, Green, Specks, Bright; };
extern "C" float die(float row, float n) { JELLY j; j.seed = row; return j.die(n); }
extern "C" void place(int n, const float *uv0, const float *uv1, const float *vc, const float *home, float row, float old, const float *points, const Look *k, const View *e, float *at, float *nrm, float *tell) {
	Texture2D P{points, 576, 160, {}}; SamplerState S; float3 h(home[0], home[1], home[2]);
	for (int i = 0; i < n; i++) { float3 lp(0.3f * (i % 7), 0.1f * (i % 5), 1.0f), N; float4 T;
		float3 o = jellies_place(lp, h + lp, e->Eye, e->Px, float2(uv0[2*i], uv0[2*i+1]), float2(uv1[2*i], uv1[2*i+1]), float4(vc[2*i], vc[2*i+1], 0, 1), row, old, P, S, k->Form, k->Strand, k->Rim, k->Arm, e->Far, N, T) + lp + h;
		memcpy(at + 3 * i, &o, 12); memcpy(nrm + 3 * i, &N, 12); memcpy(tell + 4 * i, &T, 16); }
}
extern "C" void specks(int n, const float *uv0, const float *uv1, const float *points, const View *e, float *at, float *tell) {
	Texture2D P{points, 576, 160, {}}; SamplerState S;
	for (int i = 0; i < n; i++) { float2 T; float3 o = jellies_speck_move(float3(0, 0, 0), e->Eye, e->Px, float2(uv0[2*i], uv0[2*i+1]), float2(uv1[2*i], uv1[2*i+1]), 0, P, S, float3(0, 1, 0), float3(0, 0, 1), e->Far, T);
		memcpy(at + 3 * i, &o, 12); tell[2 * i] = T.x; tell[2 * i + 1] = T.y; }
}
// Triangles, added to what is there. V: position 3, normal 3, tell 4, uv0 2, uv1 2 = 14 floats a corner. what 0: an animal, 1: specks.
extern "C" long draw(int what, int nt, const int *tri, const float *V, const Look *k, const View *e, const float *drawing, int dw, int dh, float *img) {
	Texture2D D{drawing, dw, dh, {}}; if (drawing) D.halve(); SamplerState S; long painted = 0;
	for (int t = 0; t < nt; t++) { const float *q[3]; float sx[3], sy[3], iz[3]; bool ok = true;
		for (int c = 0; c < 3; c++) { q[c] = V + 14 * tri[3 * t + c]; float d = q[c][0] - e->Eye.x; if (!(d > 4)) { ok = false; break; } iz[c] = 1 / d; sx[c] = e->cx + (q[c][1] - e->Eye.y) * e->f / d; sy[c] = e->cy - (q[c][2] - e->Eye.z) * e->f / d; }
		if (!ok) continue;
		double A = (double)(sx[1] - sx[0]) * (sy[2] - sy[0]) - (double)(sx[2] - sx[0]) * (sy[1] - sy[0]); if (fabs(A) < 1e-9) continue;
		int x0 = max(0, (int)ceilf(std::min({sx[0], sx[1], sx[2]}) - 0.5f)), x1 = min(e->w - 1, (int)floorf(std::max({sx[0], sx[1], sx[2]}) - 0.5f));
		int y0 = max(0, (int)ceilf(std::min({sy[0], sy[1], sy[2]}) - 0.5f)), y1 = min(e->h - 1, (int)floorf(std::max({sy[0], sy[1], sy[2]}) - 0.5f));
		for (int y = y0; y <= y1; y++) for (int x = x0; x <= x1; x++) { double px = x + 0.5, py = y + 0.5; double w[3];
			for (int c = 0; c < 3; c++) { int a = (c + 1) % 3, b = (c + 2) % 3; w[c] = ((sx[a] - px) * (sy[b] - py) - (sx[b] - px) * (sy[a] - py)) / A; }
			bool in = true; for (int c = 0; c < 3; c++) { int a = (c + 1) % 3, b = (c + 2) % 3; if (w[c] < 0 || (w[c] == 0 && !((A > 0) == (sy[b] < sy[a] || (sy[a] == sy[b] && sx[b] > sx[a]))))) in = false; } if (!in) continue;
			float3 out_; Seen[0][0] = 0;
			for (Pass = 0; Pass < 3; Pass++) { double X = px + (Pass == 0), Y = py + (Pass == 1); float v[14]; double u[3], s = 0;
				for (int c = 0; c < 3; c++) { int a = (c + 1) % 3, b = (c + 2) % 3; u[c] = ((sx[a] - X) * (sy[b] - Y) - (sx[b] - X) * (sy[a] - Y)) / A * iz[c]; s += u[c]; }
				for (int i = 0; i < 14; i++) v[i] = (float)((u[0] * q[0][i] + u[1] * q[1][i] + u[2] * q[2][i]) / s);
				Asked = 0; float3 P(v[0], v[1], v[2]); float2 a(v[10], v[11]), b(v[12], v[13]);
				if (what == 0) out_ = jellies_light(P, e->Eye, float3(v[3], v[4], v[5]), float4(v[6], v[7], v[8], v[9]), a, b, D, S, e->Tint, e->Body, e->Glow, e->Green, k->Form, k->Strand, k->Rim, k->Power, k->Power2, k->Hue, k->Draw, k->Own);
				else { out_ = jellies_speck_light(a, float2(v[6], v[7]), e->Tint, e->Specks, e->Glow, e->Bright); if (Pass == 0) Pass = 2; } }
			Pass = 2; float *p = img + 3 * ((size_t)y * e->w + x); p[0] += out_.x; p[1] += out_.y; p[2] += out_.z; painted++; } }
	return painted;
}
extern "C" void water(const View *e, float wall, float amount, float *img) { for (int y = 0; y < e->h; y++) for (int x = 0; x < e->w; x++) { float d = wall - e->Eye.x;
	float3 c = jellies_water(float3(wall, e->Eye.y + (x + 0.5f - e->cx) * d / e->f, e->Eye.z - (y + 0.5f - e->cy) * d / e->f), e->Tint, amount); float *p = img + 3 * ((size_t)y * e->w + x); p[0] += c.x; p[1] += c.y; p[2] += c.z; } }
extern "C" void grade(int w, int h, float grain, float *img) { for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) { float *p = img + 3 * ((size_t)y * w + x);
	float3 c = jellies_grade(float4(p[0], p[1], p[2], 1), float2(x + 0.5f, y + 0.5f), grain); p[0] = c.x; p[1] = c.y; p[2] = c.z; } }
"""
    so = folder / f"jellies-{hashlib.sha1((body + drive).encode()).hexdigest()[:12]}.so"        # compiled again only when a shader has changed
    if not so.exists():
        src = so.with_suffix(".cpp")
        src.write_text(body + drive)
        subprocess.run(["g++", "-O2", "-march=native", "-fsingle-precision-constant", "-fpermissive", "-shared", "-fPIC", "-w", str(src), "-o", str(so) + ".part"], check=True)
        os.replace(str(so) + ".part", so)
    lib = ctypes.CDLL(str(so))
    lib.die.restype, lib.die.argtypes, lib.draw.restype = ctypes.c_float, [ctypes.c_float] * 2, ctypes.c_long
    return lib


f32 = lambda q: np.ascontiguousarray(q, np.float32)                                     # noqa: E731
ptr = lambda q: q.ctypes.data_as(ctypes.c_void_p)                                       # noqa: E731
UE = lambda q: np.stack([-q[..., 2], q[..., 0], q[..., 1]], -1) * 100.0                 # noqa: E731  metres, y up -> Unreal's centimetres


# ---------------------------------------------------------------- the points: rows 0-79 as the texture has them, and where each animal is

def proto():
    """glow.py's module, from its own folder."""
    if str(PROTO) not in sys.path:
        sys.path.insert(0, str(PROTO))
    import glow
    return glow


def resample(X, chains, n, m):
    """Chains of n points as chains of m: older copies of the prototype have more to a strand than the contract."""
    k = np.linspace(0, n - 1, m)
    a = np.minimum(k.astype(int), n - 2)
    X = X.reshape(chains, n, 3)
    return (X[:, a] + (k - a)[None, :, None] * (X[:, a + 1] - X[:, a])).reshape(-1, 3)


def row_of(glow, w, i):
    """One animal of the prototype's world as a row."""
    from bell import ARM, ARM_N, M, N, TENT, TENT_N
    row = np.zeros((W, 4), np.float32)
    rad, sh = 0.5 * w.D[i], glow.relax(w.shape[i:i + 1][0])
    a = TAU * np.arange(M) / M
    e = np.cos(a)[:, None] * w.R[i, 0] + np.sin(a)[:, None] * w.R[i, 2]
    row[:176, :3] = UE(rad * (sh[:, :, :1] * e[:, None] + sh[:, :, 1:] * w.R[i, 1])).reshape(-1, 3)
    X = w.X[i].T.astype(float) - w.pos[i]
    row[176:512, :3] = UE(resample(X[:TENT * TENT_N], TENT, TENT_N, 14))
    row[512:, :3] = UE(resample(X[TENT * TENT_N:TENT * TENT_N + ARM * ARM_N], ARM, ARM_N, 16))
    assert N == 10
    row[0, 3] = rad * 100
    row[1:4, 3] = UE(w.R[i, 1])
    row[4, 3], row[5, 3] = 100, 100 * np.clip(1 - sh[:, -1, 0] / 0.92, 0, 0.6).mean()
    row[6, 3] = 0.5 * w.phase[i] / w.rate[i] % (20 * TAU)
    return row


def from_proto(name, seconds, size):
    glow = proto()
    w, cam = glow.scene(name, *size)
    p0, c0 = w.pos.copy(), cam.copy()
    for _ in range(300):
        w.step()
        w.pos[:] = p0 + (w.pos - p0) * 0.9
    for _ in range(int(seconds * 60)):
        w.step()
        if name == "one":
            cam[:2] += (w.pos[0, :2] + (0.0, -0.05) - cam[:2]) * 0.008
    points = np.zeros((2 * ROWS, W, 4), np.float32)
    for i in range(w.A):
        points[i] = row_of(glow, w, i)
    r = np.random.default_rng(3)
    n = 2600 if name == "one" else 5200
    half = np.array([.75 * size[0] / size[1], .75, .6]) * (0.5 if name == "one" else 0.8)
    mid = np.array([c0[0], c0[1], -0.15 if name == "one" else -0.3])
    points[64:80].reshape(-1, 4)[:n] = np.c_[UE(mid + r.uniform(-1, 1, (n, 3)) * half), 100 * r.uniform(0.4, 1, n)]
    points[ROWS:] = points[:ROWS]
    return glow, w, points, UE(w.pos), [0] * w.A, UE(cam[:3]), float(cam[3])


def from_service(seconds, size, screen=None):
    """The scene as the service sends it (aquarium.service.world.jellies), seen through one of the windows of views.py."""
    from aquarium.tools import jellies_still as js
    points, homes, species, eye, f, centre = js.frame(seconds, size, screen)
    return None, None, points, homes, species, eye, f, centre


# ---------------------------------------------------------------- a mesh as the contract has it, for when there is no other

def mesh(species=0, nu=26, nphi=128, strands=300, along=21, arm=(97, 13)):
    uv0, uv1, vc, tri = [], [], [], []
    own = np.random.default_rng(5)
    count = 0

    def grid(a, b, part, value, swap=False):
        nonlocal count
        i, j = np.meshgrid(np.linspace(0, 1, a), np.linspace(0, 1, b), indexing="ij")
        uv0.append(np.stack([j, i] if swap else [i, j], -1).reshape(-1, 2))
        uv1.append(np.tile([part, value], (a * b, 1)))
        vc.append(np.tile([own.uniform(), 0.125], (a * b, 1)))
        q = (np.arange(a - 1)[:, None] * b + np.arange(b - 1)).ravel() + count
        tri.append(np.concatenate([np.stack([q, q + 1, q + b], -1), np.stack([q + 1, q + b + 1, q + b], -1)]))
        count += a * b
    grid(nu + 1, nphi + 1, 0, 0)
    grid(nu + 1, nphi + 1, 1, 0)
    grid(nphi + 1, 2, 4, 0, True)
    n = strands if species == 0 else 24 * 3
    for k in range(n):
        grid(along if species == 0 else 40, 2, 2, ((k + 0.4 * math.sin(k * 2.4)) / n) % 1)
    if species == 0:
        for a in range(4):
            grid(*arm, 3, a)
    else:
        grid(14, nphi + 1, 5, 0)
    return f32(np.concatenate(uv0)), f32(np.concatenate(uv1)), f32(np.concatenate(vc)), np.concatenate(tri).astype(np.int32)


def from_glb(path, name):
    """The same three out of the meshes that the Unreal project imports (level of detail 0)."""
    import json
    import struct
    b = Path(path).read_bytes()
    n = struct.unpack_from("<I", b, 12)[0]
    g, data = json.loads(b[20:20 + n]), b[20 + n + 8:]
    node = next((m for m in g["meshes"] if m.get("name") == name), g["meshes"][0])

    def read(i):
        a = g["accessors"][i]
        v = g["bufferViews"][a["bufferView"]]
        t = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}[a["componentType"]]
        c = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        return np.frombuffer(data, t, a["count"] * c, v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, c)
    p = node["primitives"][0]
    return f32(read(p["attributes"]["TEXCOORD_0"])), f32(read(p["attributes"]["TEXCOORD_1"])), f32(read(p["attributes"]["COLOR_0"])[:, :2] / 255), read(p["indices"]).reshape(-1, 3).astype(np.int32)


def look_struct(k):
    return f32(np.concatenate([k[n] for n in ("Form", "Strand", "Rim", "Arm", "Power", "Power2", "Hue", "Draw", "Own")]))


def view_struct(L, eye, f, size, centre=None, tint=None):
    v = np.zeros(17, np.float32)
    c = centre or (size[0] / 2, size[1] / 2)
    v[:4] = *eye, 0.5 / f
    v[4:6] = np.array(size, np.int32).view(np.float32)
    v[6:10] = f, *c, L["FAR"]
    v[10:14] = *(tint or L["TINT"])[:3], 0
    return np.append(v[:14], f32([1, 1, 1, 1, L["SPECK"]]))


# ---------------------------------------------------------------- the checks

def move(folder) -> bool:
    """The vertex text against glow.py's own surface(), arms and strands: distances as a share of the bell's radius, and the skin's tilt."""
    glow, w, points, homes, _, eye, f = from_proto("one", 0, (1280, 960))
    lib, L = library(folder), looks()
    k = dict(L["MOON"], Form=(0.30, 0.012, 1.0, 1.0), Strand=(0.005, 1.0, 1.0, 0.15))
    K, E = look_struct(k), view_struct(L, eye, f, (1280, 960))
    m = glow.Moon(0, w.D[0], 700, 10)
    ph = [TAU * lib.die(0.0, float(n)) for n in (1, 2, 3)]
    ok, rad = True, 50 * w.D[0]
    for beat in range(6):
        points[0] = row_of(glow, w, 0)
        m.low = sum(a * np.cos(q * m.phi + p) for (q, a), p in zip(((2, .5), (3, .6), (5, .35)), ph)).astype(np.float32)
        # glow.py folds each angle by its own spare; the row has one number for the animal
        sp = points[0, 5, 3] / 100
        clip, glow.np.clip = np.clip, lambda a, lo, hi, **kw: np.full_like(a, sp) if hi == 0.6 else clip(a, lo, hi, **kw)
        try:
            m.surface(w)
        finally:
            glow.np.clip = clip
        glow.normals(m.P2, m.Q2)
        i, j = np.meshgrid(np.arange(2, m.nu - 1, 3), np.arange(0, m.nphi, 5), indexing="ij")
        i, j = i.ravel(), j.ravel()
        for under, (P, Q) in enumerate(((m.P, m.Q), (m.P2, m.Q2))):
            n = len(i)
            at, nrm, tell = (np.zeros((n, c), np.float32) for c in (3, 3, 4))
            lib.place(n, ptr(f32(np.c_[m.u[i], j / m.nphi])), ptr(f32(np.tile([under, 0], (n, 1)))), ptr(f32(np.zeros((n, 2)))), ptr(f32(UE(w.pos[0]))), ctypes.c_float(0), ctypes.c_float(0),
                      ptr(points), ptr(K), ptr(E), ptr(at), ptr(nrm), ptr(tell))
            d = np.linalg.norm(at - UE(P[i, j].astype(float)), axis=1) / rad
            q = UE(Q[i, j].astype(float))
            c = (q * nrm).sum(1) / np.linalg.norm(q, axis=1)
            tilt = np.degrees(np.arccos(np.clip(np.abs(c), 0, 1)))
            good = d.max() < 0.005 and np.percentile(tilt, 95) < 3 and (np.sign(c) == np.sign(c[0])).all()
            ok &= bool(good)
            print(f"beat {beat} {'under' if under else 'skin '}: typical {100 * d.mean():.3f} % of the radius, worst {100 * d.max():.2f} %; tilt median {np.median(tilt):.2f}, "
                  f"95 % {np.percentile(tilt, 95):.2f}, worst {tilt.max():.1f} deg; outward {nrm[0] @ (UE(w.R[0, 1])) > 0}{'' if good else '  NOT ok'}")
        # the arms, with glow.py's ribbon given the shader's own numbers
        q = points[0, 512:, :3] / 100.0
        X = np.stack([q[:, 1], q[:, 2], -q[:, 0]], -1) + w.pos[0]
        for a in range(4):
            S, p = X[a * 16:a * 16 + 16], (a + .5) * TAU / 4
            A, clock = np.zeros((40, 13, 3), np.float32), points[0, 6, 3] / 100 * TAU
            glow.ribbon.py_func(S, 16, -math.sin(p) * w.R[0, 0] + math.cos(p) * w.R[0, 2], k["Arm"][0] * rad / 100, 6 * lib.die(0.0, 11.0 + a), 0.0, 40, 13, A) if beat == 0 else None
            if beat:
                continue
            s, v = np.meshgrid(np.linspace(0, 1, 40), np.linspace(0, 1, 13), indexing="ij")
            still = points.copy()
            still[0, 6, 3] = 0
            at, nrm, tell = (np.zeros((520, c), np.float32) for c in (3, 3, 4))
            lib.place(520, ptr(f32(np.c_[s.ravel(), v.ravel()])), ptr(f32(np.tile([3, a], (520, 1)))), ptr(f32(np.zeros((520, 2)))), ptr(f32(UE(w.pos[0]))), ctypes.c_float(0), ctypes.c_float(0), ptr(still), ptr(K), ptr(E), ptr(at), ptr(nrm), ptr(tell))
            d = np.linalg.norm(at.reshape(40, 13, 3) - UE(A.astype(float)), axis=2) / rad
            print(f"  arm {a}: typical {100 * d.mean():.2f} %, worst {100 * d.max():.2f} % of the radius")
            ok &= d.max() < 0.03
        # strands: on a simulated one, near the simulation's own points (rounded off by a sixth of each corner), and at its ends exactly
        s = np.arange(14) / 13
        for t in (0, 7, 18):
            at, nrm, tell = (np.zeros((14, c), np.float32) for c in (3, 3, 4))
            e2 = E.copy()
            e2[3] = 1e-9
            lib.place(14, ptr(f32(np.c_[s, s * 0 + .5])), ptr(f32(np.tile([2, t / 24], (14, 1)))), ptr(f32(np.zeros((14, 2)))), ptr(f32(UE(w.pos[0]))), ctypes.c_float(0), ctypes.c_float(0), ptr(points), ptr(K), ptr(e2), ptr(at), ptr(nrm), ptr(tell))
            want = points[0, 176 + t * 14:190 + t * 14, :3]
            soft = want.copy()
            soft[1:-1] = (want[:-2] + 4 * want[1:-1] + want[2:]) / 6
            ok &= bool((np.linalg.norm((at - at[0]) - (soft - soft[0]), axis=1) / rad).max() < 1e-3)
        for _ in range(int(60 / w.rate[0] / 6)):
            w.step()
    # the pass that asks where it was reads the same animal 80 rows down
    points[ROWS], points[0] = points[0].copy(), 0
    a, b, c = (np.zeros((14, n), np.float32) for n in (3, 3, 4))
    lib.place(14, ptr(f32(np.c_[s, s * 0 + .5])), ptr(f32(np.tile([2, 18 / 24], (14, 1)))), ptr(f32(np.zeros((14, 2)))), ptr(f32(UE(w.pos[0]))), ctypes.c_float(0), ctypes.c_float(80), ptr(points), ptr(K), ptr(e2), ptr(a), ptr(b), ptr(c))
    ok &= bool(np.linalg.norm(a[0] - a[-1]) > 0.1 * rad)
    print("move:", "ok" if ok else "NOT ok")
    return ok


ENGINE = "float4 Texture2DSample(Texture2D t, SamplerState s, float2 uv) { return t.Sample(s, uv); }\n"


def compile_all() -> bool:
    """Every node inside a function of the shape the engine makes for it, through dxc: those that place vertices as a vertex shader too, now and before."""
    dxc = sorted(Path("/mnt/c/Program Files (x86)/Windows Kits/10/bin").glob("*/x64/dxc.exe"))[-1]
    folder = workspace() / "assets" / "jellies" / "check"                    # dxc is a Windows program
    folder.mkdir(parents=True, exist_ok=True)
    good = True
    for name, (files, ins, outs, stages) in NODES.items():
        got = [o.split() for o in outs.split(",") if o.strip()]
        args, decl, sig, slot = [], "", [], 0
        for q in ins.split(","):
            ty, n = q.split()
            if ty in ("Texture2D", "SamplerState"):
                decl += f"{ty} g{n};\n"
                args.append("g" + n)
            else:
                sig.append(f"{ty} i{n} : A{slot}")
                args.append("i" + n)
                slot += 1
        node = f"float3 Node({ins}{''.join(f', inout {t} {n}' for t, n in got)})\n{{\n{text(*files)}\n}}\n"
        local = "".join(f"  {ty} {n} = 0;\n" for ty, n in got)
        call = "Node(" + ", ".join(args + [n for _, n in got]) + ")"
        total = " + ".join([call] + [f"{n}.{'xyz' if ty != 'float2' else 'xyx'}" + (f" + {n}.w" if ty == "float4" else "") for ty, n in got])
        for st in stages.split():
            f = folder / f"{name}.{st}.hlsl"
            sem = "SV_Target" if st == "ps" else "SV_Position"
            ent = ", ".join(sig)
            f.write_text((ENGINE if st == "ps" else "") + f"{decl}{node}float4 main({ent}) : {sem}\n{{\n{local}  float3 r = {total};\n  return float4(r, 1);\n}}\n")
            o = folder / f"{name}.{st}.dxil"
            p = subprocess.run([str(dxc), "-T", f"{st}_6_6", "-E", "main", "-HV", "2021", "-Fo", win(folder) + f"\\{o.name}", win(f)], capture_output=True, text=True, errors="replace")
            said = (p.stdout + p.stderr).strip()
            good &= p.returncode == 0
            print(f"{name} {st}: {'compiles' if p.returncode == 0 else 'DOES NOT COMPILE'} ({o.stat().st_size if p.returncode == 0 else 0} bytes)" + (f"\n{said[:1500]}" if said else ""))
    return good


def drawing(species):
    """The drawing texture that the project imports, or one made here from glow.py's canals()."""
    from PIL import Image
    f = assets() / "jellies" / ("jelly_moon_drawing.png" if species == 0 else "jelly_crystal_drawing.png")
    if f.exists() and not os.environ.get("JELLIES_OWN_DRAWING"):
        d = np.asarray(Image.open(f).convert("RGB"), np.float32) / 255
        print("drawing:", f, d.shape)
    elif species == 0:
        t, g = proto().canals(512, 2048, np.random.default_rng(10))
        d = np.stack([t, g / 1.5, t * 0], -1)
    else:
        u, a = (np.arange(256) + .5)[:, None] / 256, np.arange(1024) / 1024 * TAU
        d = np.stack([np.exp(-(np.sin(36 * a) / .25) ** 2) * np.clip((u - .3) / .05, 0, 1) + np.exp(-((u - .3) / .02) ** 2), 0 * a + 0 * u, 0 * a + 0 * u], -1)
    return f32(np.dstack([d, np.ones(d.shape[:2])]))


def picture(folder, a) -> bool:
    """What the shaders' own text draws, at twice the size and halved, through the grade and an sRGB screen."""
    import time
    from PIL import Image
    from scipy.ndimage import gaussian_filter
    size = tuple(int(x) for x in a.size.split("x"))
    ss = 2 if size[0] <= 2600 else 1                     # a 4K picture has pixels enough
    centre = None
    if a.scene == "service":
        _, _, points, homes, species, eye, f, centre = from_service(a.at, size, a.screen)
    else:
        _, _, points, homes, species, eye, f = from_proto(a.scene, a.at, size)
        f *= a.zoom
    if a.species is not None:
        species = [a.species] * len(species)
    lib, L = library(folder), looks()
    big = (size[0] * ss, size[1] * ss)
    c2 = tuple(x * ss for x in centre) if centre else None
    E = view_struct(L, eye, f * ss, big, c2, [float(x) for x in a.tint.split(",")] if a.tint else None)
    if ss == 2:
        E[3] *= 2                                        # what a pixel is, is judged at the picture's own size
    img = np.zeros((big[1], big[0], 3), np.float32)
    t0 = time.time()
    lib.water(ptr(E), ctypes.c_float(L["WALL"]), ctypes.c_float(1), ptr(img))
    kinds = {}
    for i, sp in enumerate(species):
        if sp not in kinds:
            glb = a.mesh or assets() / "jellies" / f"SM_Jelly{('Moon', 'Crystal')[sp]}{a.level and f'_L{a.level}' or ''}.glb"
            u0, u1, vc, tri = from_glb(glb, ("SM_JellyMoon", "SM_JellyCrystal")[sp]) if glb and not a.own_mesh else mesh(sp)
            kinds[sp] = u0, u1, vc, tri, look_struct(L[("MOON", "CRYSTAL")[sp]]), drawing(sp)
            print(("moon", "crystal")[sp], "mesh:", glb if glb and not a.own_mesh else "made here", len(u0), "vertices", len(tri), "triangles")
        u0, u1, vc, tri, K, d = kinds[sp]
        at, nrm, tell = (np.zeros((len(u0), c), np.float32) for c in (3, 3, 4))
        lib.place(len(u0), ptr(u0), ptr(u1), ptr(vc), ptr(f32(homes[i])), ctypes.c_float(i), ctypes.c_float(0), ptr(points), ptr(K), ptr(E), ptr(at), ptr(nrm), ptr(tell))
        assert np.isfinite(at).all() and np.isfinite(nrm).all()
        lib.draw(0, len(tri), ptr(tri), ptr(f32(np.hstack([at, nrm, tell, u0, u1]))), ptr(K), ptr(E), ptr(d), d.shape[1], d.shape[0], ptr(img))
    x, y = np.meshgrid(np.arange(W), np.arange(64, 80))
    on = points[64:80, :, 3].ravel() > 0
    t = np.repeat(np.stack([x.ravel(), y.ravel()], -1)[on], 4, 0)
    c = np.tile([[0, 0], [1, 0], [0, 1], [1, 1]], (on.sum(), 1))
    at, tell = np.zeros((len(t), 3), np.float32), np.zeros((len(t), 2), np.float32)
    lib.specks(len(t), ptr(f32(c)), ptr(f32(t)), ptr(points), ptr(E), ptr(at), ptr(tell))
    q = np.arange(0, len(t), 4)[:, None]
    lib.draw(1, 2 * len(q), ptr(np.concatenate([q + [0, 1, 2], q + [1, 3, 2]]).astype(np.int32)), ptr(f32(np.hstack([at, at * 0, tell, tell * 0, c, t]))), None, ptr(E), None, 0, 0, ptr(img))
    if ss == 2:
        img = img.reshape(size[1], 2, size[0], 2, 3).mean((1, 3))
    print(f"drawn in {time.time() - t0:.1f} s; brightest {img.max():.2f}, over 0.05: {100 * (img.max(2) > .05).mean():.1f} %, over 0.25: {100 * (img.max(2) > .25).mean():.1f} %")
    img = f32(img)
    lib.grade(size[0], size[1], ctypes.c_float(L["GRAIN"]), ptr(img))
    s = size[1] / 960
    img = img * (1 - L["BLOOM"]) + L["BLOOM"] * sum(gaussian_filter(img, (r * s, r * s, 0)) for r in (6, 25)) / 2 
    v = np.where(img <= .0031308, img * 12.92, 1.055 * np.maximum(img, 1e-9) ** (1 / 2.4) - .055)
    Image.fromarray((np.clip(v, 0, 1) * 255 + .5).astype(np.uint8)).save(a.out)
    print("picture:", a.out)
    return True


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", nargs="*")
    ap.add_argument("--out", default="jellies.png")
    ap.add_argument("--size", default="1280x960")
    ap.add_argument("--at", type=float, default=0.0)
    ap.add_argument("--scene", default="one", choices=("one", "tank", "service"))
    ap.add_argument("--screen", default=None)
    ap.add_argument("--species", type=int)
    ap.add_argument("--mesh")
    ap.add_argument("--own-mesh", action="store_true", help="the plain test mesh, not the project's")
    ap.add_argument("--level", type=int, default=0, help="which of the meshes' levels of detail")
    ap.add_argument("--zoom", type=float, default=1)
    ap.add_argument("--tint")
    a = ap.parse_args()
    what = a.what or ["move", "compile"]
    good = True
    d = Path(tempfile.gettempdir()) / "sm-jellies-check"
    d.mkdir(exist_ok=True)
    if "move" in what:
        good &= move(d)
    if "compile" in what:
        good &= compile_all()
    if "picture" in what:
        good &= picture(d, a)
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
