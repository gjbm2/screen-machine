"""What do the jellies' shaders draw? The HLSL in aquarium/unreal/Shaders/jellies_*.hlsl itself is compiled here as C++, given rows of points as
the engine gets them, and drawn through a true pane at the room's scale; and every shader goes through Microsoft's HLSL compiler in the shape the
engine gives a Custom node. No Unreal, no graphics card.

    python -m aquarium.tools.jellies_shader_check [move] [compile] [picture] [--out FILE.png] [--size 1920x1080] [--moment FILE.npz | --world SECONDS]
                [--screen south-screen] [--page-eye] [--near ANIMAL [--share 0.6]] [--level 0] [--fresh] [--tint R,G,B] [--body 2.2] [--ss 1]
                [--sums FILE.npy]
                [--set Thread=.0026,380,.8,.16 ...]

A moment is a frame saved from the live page (points, places and its lamp's colour); --world takes the scene's own world after so many seconds.
--page-eye looks from where the page's eye stands, to lay beside its picture of the same moment; --near fills the picture with one animal.
--sums keeps what the sheets add up to before the grade (lit, depth, warm: jellies_light.hlsl), to try the grade's numbers on without drawing again.
Beside it FILE_far.npy: the nearest sheet's distance from the eye's plane a pixel (cm), as the animals' second pass writes it into the scene's depth,
which the grade's lens reads (stage 3 of the realism pass). The grade here is the shader's own text too: it reads its neighbours through stand-ins for
the engine's functions (SHIM), and the halo is the engine's one bloom size, about.
The animals' dice are `precise` in the shaders (jellies_noise.hlsl): the same throw gives the same number whatever text stands round it. Here that
is g++ told never to join a multiply and an add into one step, for all of the text: two texts that differ only in work whose answer is nothing draw
the same picture to the last bit. (Since the realism pass's stage 9; pictures drawn before it have other dice, so each animal's own traits differ.)
JELLIES_KEEP=FOLDER keeps each --world moment there (world_SECONDS.npz) and reads it back the next time: many pictures of one moment, or a clip
whose moments another script has put there, without running the world again for each.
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
import time
from pathlib import Path

import numpy as np

from aquarium.tools import jellies_export as ex
from aquarium.tools.common import AQ, win, workspace

SHADERS = Path(os.environ.get("JELLIES_SHADERS", AQ / "unreal" / "Shaders"))     # drafts elsewhere
KEPT = Path.home() / ".local" / "share" / "screen-machine-jellies" / "page"
W, ROWS = 1232, 80
CM = 13.0                                       # one of the page's lengths: an animal of size 1 is a bell of this radius

SHIM = r"""
#include <cmath>
#include <cstring>
#include <algorithm>
struct int3 { int x, y, z; int3(int a, int b, int c) : x(a), y(b), z(c) {} };
struct float2 { union { struct { float x, y; }; struct { float r, g; }; }; float2() = default; float2(float a, float b) : x(a), y(b) {} };
struct float3 { union { struct { float x, y, z; }; struct { float r, g, b; }; float2 xy; };
	float3() = default; float3(float a, float b, float c) : x(a), y(b), z(c) {} float3(float a) : x(a), y(a), z(a) {} };
struct float4 { union { struct { float x, y, z, w; }; struct { float r, g, b, a; }; float3 xyz; float3 rgb; };
	float4() = default; float4(float a_, float b_, float c, float d) : x(a_), y(b_), z(c), w(d) {} float4(float3 v, float d) : x(v.x), y(v.y), z(v.z), w(d) {} };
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
static inline void sincos(float a, float &s, float &c) { s = sinf(a); c = cosf(a); }
// how much a value changes from one pixel to the next: the light asks it of UV0.x and then UV0.y and of nothing else, so the driver looks at both neighbours beforehand
static float Seen[2][2]; static int Asked = 0;
static inline float fwidth(float a) { int i = Asked++; return fabsf(Seen[0][i] - a) + fabsf(Seen[1][i] - a); }
static inline float log(float a) { return logf(a); }
// and from one pixel to the next across and down: of the place (a float3: WP), and of UV0.x and then Lit.x, in that order and of nothing else
static float3 SeenP[2]; static float SeenS[2][2]; static int Dx = 0, Dy = 0;
static inline float3 ddx(float3 p) { return SeenP[0] - p; }
static inline float3 ddy(float3 p) { return SeenP[1] - p; }
static inline float ddx(float a) { return SeenS[0][Dx++] - a; }
static inline float ddy(float a) { return SeenS[1][Dy++] - a; }
// What the engine gives the grade, a post material's Custom node, to read the picture round its own pixel (MaterialTemplate.ush): here from the sums
// the sheets added up and from the nearest sheet's distance, a pixel each.
struct FMaterialPixelParameters { float2 uv; };
static FMaterialPixelParameters Parameters;
static const float *GSum = 0, *GFar = 0; static int GW = 1, GH = 1; static float GHigh = 1;
#define PPI_SceneDepth 1
#define PPI_PostProcessInput0 14
static inline float2 GetDefaultSceneTextureUV(const FMaterialPixelParameters &P, int) { return P.uv; }
static inline float4 GetSceneTextureBufferSize(int) { return float4((float)GW, (float)GH, 1.0f / GW, 1.0f / GH); }
static inline float4 GetSceneTextureViewSize(int) { return float4((float)GW, GHigh, 1.0f / GW, 1.0f / GHigh); }
static inline float2 ClampSceneTextureUV(float2 u, int) { return float2(clamp(u.x, 0.5f / GW, 1 - 0.5f / GW), clamp(u.y, 0.5f / GH, 1 - 0.5f / GH)); }
static inline float4 SceneTextureLookup(float2 u, int, bool) { float x = u.x * GW - 0.5f, y = u.y * GH - 0.5f; int x0 = (int)floorf(x), y0 = (int)floorf(y); float fx = x - x0, fy = y - y0, o[3] = {0, 0, 0};
	for (int j = 0; j < 2; j++) for (int i = 0; i < 2; i++) { int X = min(max(x0 + i, 0), GW - 1), Y = min(max(y0 + j, 0), GH - 1); float w = (i ? fx : 1 - fx) * (j ? fy : 1 - fy); const float *q = GSum + 3 * ((size_t)Y * GW + X);
		o[0] += w * q[0]; o[1] += w * q[1]; o[2] += w * q[2]; }
	return float4(o[0], o[1], o[2], 0); }
static inline float CalcSceneDepth(float2 u) { int X = min(max((int)floorf(u.x * GW), 0), GW - 1), Y = min(max((int)floorf(u.y * GH), 0), GH - 1); return GFar[(size_t)Y * GW + X]; }
struct SamplerState {};
struct Texture2D { const float *p; int w; float4 Load(int3 i) const { const float *q = p + 4 * ((size_t)i.y * w + i.x); return float4(q[0], q[1], q[2], q[3]); } };
#define out
#define precise
"""

# the engine's own, for the compile step: the names the grade calls, in the shapes MaterialTemplate.ush has them
ENGINE = """struct FMaterialPixelParameters { float2 uv; };
static FMaterialPixelParameters Parameters;
Texture2D gIn; Texture2D gDepth; SamplerState gS;
#define PPI_SceneDepth 1
#define PPI_PostProcessInput0 14
float2 GetDefaultSceneTextureUV(FMaterialPixelParameters P, const uint i) { return P.uv; }
float4 GetSceneTextureBufferSize(const uint i) { return float4(3840, 2160, 1.0 / 3840, 1.0 / 2160); }
float4 GetSceneTextureViewSize(const uint i) { return float4(3840, 2160, 1.0 / 3840, 1.0 / 2160); }
float2 ClampSceneTextureUV(float2 u, const uint i) { return saturate(u); }
float4 SceneTextureLookup(float2 u, int i, bool f) { return gIn.SampleLevel(gS, u, 0); }
float CalcSceneDepth(float2 u) { return gDepth.SampleLevel(gS, u, 0).r; }
"""
TEX = lambda n: f"Texture2D {n}, SamplerState {n}Sampler"      # noqa: E731
V4 = lambda *n: ", ".join(f"float4 {x}" for x in n)             # noqa: E731
VECTORS = ("Gel", "Fold", "Thread", "Arm", "Rim", "Power", "Lamp", "Depth", "Pale", "Warm", "Hue", "Film", "Shade", "Lens", "Own", "Gonad", "Milk", "Line")
# the Custom nodes, as aq_jellies.py is to wire them: files, inputs, outputs, and which programs they run in
NODES = {
    "jellies_place": (("jellies_noise", "jellies_move", "jellies_place"),
                      f"float3 LP, float3 WP, float3 Eye, float Px, float2 UV0, float2 UV1, float Row, float Old, {TEX('Points')}, float Body, " + V4("Gel", "Fold", "Thread", "Arm", "Rim", "Power", "Lamp", "Depth", "Shade", "Own"),
                      "float4 Nrm, float4 Tell, float4 Lit", "vs ps"),
    "jellies_light": (("jellies_noise", "jellies_light"),
                      "float3 WP, float3 Eye, float4 N, float4 Tell, float4 Lit, float2 UV0, float2 UV1, float Front, float Glow, float Px, "
                      + V4("Gel", "Fold", "Thread", "Arm", "Rim", "Power", "Lamp", "Depth", "Film", "Shade", "Own", "Gonad", "Milk", "Line"), "", "ps"),
    "jellies_speck_move": (("jellies_speck_move",), f"float3 WP, float3 Eye, float Px, float2 UV0, float2 UV1, float Old, {TEX('Points')}, float3 Right, float3 Up, float Far, float Focus, float Time",
                           "float2 Tell", "vs ps"),
    "jellies_speck_light": (("jellies_speck_light",), "float2 UV0, float2 Tell, float Specks, float Glow, float Bright", "", "ps"),
    "jellies_water": (("jellies_water",), "float3 WP, float4 Tint, float Water", "", "ps"),
    "jellies_grade": (("jellies_grade",), "float4 Scene, float Far, float2 Pixel, float Grain, float4 Tint, float3 Eye, float Px, float Wall, " + V4("Hue", "Film", "Pale", "Warm", "Depth", "Lens"), "", "ps"),
}


def text(*names):
    return "\n".join((SHADERS / f"{n}.hlsl").read_text() for n in names)


def library(folder: Path):
    def fn(name):
        files, ins, outs, _ = NODES[name]
        sig = ", ".join([ins] + ["inout_ " + o.strip() for o in outs.split(",") if o.strip()])
        sig = re.sub(r"inout_ (\w+) (\w+)", r"\1 &\2", sig).replace("Texture2D ", "const Texture2D &")
        return f"static float3 {name}({sig}) {{\n{text(files[-1])}\n}}\n"
    # `out` marks what a method writes: a reference here
    shared = re.sub(r"\bout (float\d?) (\w+)", r"\1 &\2", text("jellies_noise", "jellies_move")).replace("Texture2D T", "const Texture2D &T")
    drive = r"""
struct Look { float4 Gel, Fold, Thread, Arm, Rim, Power, Lamp, Depth, Pale, Warm, Hue, Film, Shade, Lens, Own, Gonad, Milk, Line; };
struct View { float3 Eye; float Px; int w, h; float f, cx, cy, Focus; float4 Tint; float Bright, Time, Body; };
extern "C" void place(int n, const float *uv0, const float *uv1, const float *home, float row, float old, const float *points, const Look *k, const View *e, float *at, float *nrm, float *tell, float *mid, float *veil) {
	Texture2D P{points, 1232}; SamplerState S; float3 h(home[0], home[1], home[2]);
	for (int i = 0; i < n; i++) { float3 lp(0.3f * (i % 7), 0.1f * (i % 5), 1.0f); float4 N, M, T;
		float3 o = jellies_place(lp, h + lp, e->Eye, e->Px, float2(uv0[2*i], uv0[2*i+1]), float2(uv1[2*i], uv1[2*i+1]), row, old, P, S, e->Body, k->Gel, k->Fold, k->Thread, k->Arm, k->Rim, k->Power, k->Lamp, k->Depth, k->Shade, k->Own, N, T, M) + lp + h;
		memcpy(at + 3 * i, &o, 12); memcpy(nrm + 3 * i, &N, 12); memcpy(tell + 4 * i, &T, 16); memcpy(mid + 3 * i, &M, 12); veil[2 * i] = M.w; veil[2 * i + 1] = N.w; }          // the fourth of Lit and of Nrm: the bell's shade, and whether the bell lies before the point
}
extern "C" void specks(int n, const float *uv0, const float *uv1, const float *points, const Look *k, const View *e, float *at, float *tell) {
	Texture2D P{points, 1232}; SamplerState S;
	for (int i = 0; i < n; i++) { float2 T; float3 o = jellies_speck_move(float3(0, 0, 0), e->Eye, e->Px, float2(uv0[2*i], uv0[2*i+1]), float2(uv1[2*i], uv1[2*i+1]), 0, P, S, float3(0, 1, 0), float3(0, 0, 1), k->Depth.x, e->Focus, e->Time, T);
		memcpy(at + 3 * i, &o, 12); tell[2 * i] = T.x; tell[2 * i + 1] = T.y; }
}
// Triangles, added to what is there. V: position 3, normal 3, tell 4, uv0 2, uv1 2, lit 3, and the fourth of lit and of the normal = 19 floats a corner. what 0: an animal, 1: specks.
// back: of what is drawn of the bell's two sheets, how much has a normal that disagrees with which side is seen (by area).
extern "C" long draw(int what, int nt, const int *tri, const float *V, const Look *k, const View *e, float *img, long *back, float *far_) {
	long painted = 0;
	for (int t = 0; t < nt; t++) { const float *q[3]; float sx[3], sy[3], iz[3]; bool ok = true;
		for (int c = 0; c < 3; c++) { q[c] = V + 19 * tri[3 * t + c]; float d = q[c][0] - e->Eye.x; if (!(d > 4)) { ok = false; break; } iz[c] = 1 / d; sx[c] = e->cx + (q[c][1] - e->Eye.y) * e->f / d; sy[c] = e->cy - (q[c][2] - e->Eye.z) * e->f / d; }
		if (!ok) continue;
		double A = (double)(sx[1] - sx[0]) * (sy[2] - sy[0]) - (double)(sx[2] - sx[0]) * (sy[1] - sy[0]); if (fabs(A) < 1e-9) continue;
		float front = A < 0 ? 1.0f : -1.0f;                                   // anticlockwise on the screen, as the files have their fronts
		int x0 = max(0, (int)ceilf(std::min({sx[0], sx[1], sx[2]}) - 0.5f)), x1 = min(e->w - 1, (int)floorf(std::max({sx[0], sx[1], sx[2]}) - 0.5f));
		int y0 = max(0, (int)ceilf(std::min({sy[0], sy[1], sy[2]}) - 0.5f)), y1 = min(e->h - 1, (int)floorf(std::max({sy[0], sy[1], sy[2]}) - 0.5f));
		for (int y = y0; y <= y1; y++) for (int x = x0; x <= x1; x++) { double px = x + 0.5, py = y + 0.5; double w[3];
			for (int c = 0; c < 3; c++) { int a = (c + 1) % 3, b = (c + 2) % 3; w[c] = ((sx[a] - px) * (sy[b] - py) - (sx[b] - px) * (sy[a] - py)) / A; }
			bool in = true; for (int c = 0; c < 3; c++) { int a = (c + 1) % 3, b = (c + 2) % 3; if (w[c] < 0 || (w[c] == 0 && !((A > 0) == (sy[b] < sy[a] || (sy[a] == sy[b] && sx[b] > sx[a]))))) in = false; } if (!in) continue;
			float v[19];
			for (int pass = 0; pass < 3; pass++) { double X = px + (pass == 0), Y = py + (pass == 1), u[3], s = 0;
				for (int c = 0; c < 3; c++) { int a = (c + 1) % 3, b = (c + 2) % 3; u[c] = ((sx[a] - X) * (sy[b] - Y) - (sx[b] - X) * (sy[a] - Y)) / A * iz[c]; s += u[c]; }
				for (int i = 0; i < 19; i++) v[i] = (float)((u[0] * q[0][i] + u[1] * q[1][i] + u[2] * q[2][i]) / s);
				if (pass < 2) { Seen[pass][0] = v[10]; Seen[pass][1] = v[11]; SeenP[pass] = float3(v[0], v[1], v[2]); SeenS[pass][0] = v[10]; SeenS[pass][1] = v[14]; } }
			if (v[0] < 0) continue;                                              // the engine's camera draws from the glass on
			Asked = 0; Dx = 0; Dy = 0; float3 P(v[0], v[1], v[2]), N(v[3], v[4], v[5]), o; float2 a(v[10], v[11]), b(v[12], v[13]);
			if (what == 0) { o = jellies_light(P, e->Eye, float4(v[3], v[4], v[5], v[18]), float4(v[6], v[7], v[8], v[9]), float4(v[14], v[15], v[16], v[17]), a, b, front, 1, e->Px, k->Gel, k->Fold, k->Thread, k->Arm, k->Rim, k->Power, k->Lamp, k->Depth, k->Film, k->Shade, k->Own, k->Gonad, k->Milk, k->Line);
				if (b.x < 1.5f) { back[0]++; back[1] += dot(N, e->Eye - P) * front < 0; } }
			else o = jellies_speck_light(a, float2(v[6], v[7]), 1, 1, e->Bright);
			float *p = img + 3 * ((size_t)y * e->w + x); p[0] += o.x; p[1] += o.y; p[2] += o.z; painted++;
			if (what == 0) { float *z = far_ + (size_t)y * e->w + x; *z = min(*z, v[0] - e->Eye.x); } } }
	return painted;
}
extern "C" void water(const View *e, float wall, float *img) { for (int y = 0; y < e->h; y++) for (int x = 0; x < e->w; x++) { float d = wall - e->Eye.x;
	float3 c = jellies_water(float3(wall, e->Eye.y + (x + 0.5f - e->cx) * d / e->f, e->Eye.z - (y + 0.5f - e->cy) * d / e->f), e->Tint, 1); float *p = img + 3 * ((size_t)y * e->w + x); p[0] += c.x; p[1] += c.y; p[2] += c.z; } }
// sums: what the sheets added up, far_: the nearest sheet's distance, both at the picture's size; img: the picture. high: the lines of the whole view this is a part of.
extern "C" void grade(int w, int h, float grain, const Look *k, const View *e, const float *sums, const float *far_, float high, float px, float wall, float *img) { GSum = sums; GFar = far_; GW = w; GH = h; GHigh = high;
	for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) { const float *p = sums + 3 * ((size_t)y * w + x); float *o = img + 3 * ((size_t)y * w + x); Parameters.uv = float2((x + 0.5f) / w, (y + 0.5f) / h);
	float3 c = jellies_grade(float4(p[0], p[1], p[2], 1), far_[(size_t)y * w + x], float2(x + 0.5f, y + 0.5f), grain, e->Tint, e->Eye, px, wall, k->Hue, k->Film, k->Pale, k->Warm, k->Depth, k->Lens); o[0] = c.x; o[1] = c.y; o[2] = c.z; } }
"""
    body = SHIM + "#define static\n" + shared + "".join(fn(n) for n in NODES) + "#undef static\n" + drive   # jellies_place keeps a vertex's answer in statics for the engine's four calls a value; here they would outlive the vertex
    # No multiply and add joined into one step: joined, which g++ does here and there as it sees fit, a throw of the dice (NOISE::die) came out another
    # number when nothing but the text round it had changed. The shaders say `precise` for the same reason.
    exact = ["-ffp-contract=off"]
    so = folder / f"jellies-{hashlib.sha1((body + ' '.join(exact)).encode()).hexdigest()[:12]}.so"        # compiled again only when a shader has changed
    if not so.exists():
        src = so.with_suffix(".cpp")
        src.write_text(body)
        subprocess.run(["g++", "-O2", "-march=native", *exact, "-fsingle-precision-constant", "-fpermissive", "-shared", "-fPIC", "-w", str(src), "-o", str(so) + ".part"], check=True)
        os.replace(str(so) + ".part", so)
    lib = ctypes.CDLL(str(so))
    lib.draw.restype = ctypes.c_long
    return lib


f32 = lambda q: np.ascontiguousarray(q, np.float32)                                     # noqa: E731
ptr = lambda q: q.ctypes.data_as(ctypes.c_void_p)                                       # noqa: E731
UE = lambda q: np.stack([-q[..., 2], q[..., 0], q[..., 1]], -1) * 100.0                 # noqa: E731  metres, y up -> Unreal's centimetres


# ---------------------------------------------------------------- the points, as the texture has them, and where each animal is (cm)

def from_moment(file, mid):
    """A frame of the live page behind the window whose middle is `mid` (cm). The page: x right, y away with the glass at 9.9, z up, in radii of a size-1 bell."""
    d = np.load(file)
    turn = lambda q: np.stack([q[..., 1], q[..., 0], q[..., 2]], -1)                     # noqa: E731
    size, n = d["size"].astype(float), len(d["size"])
    points = np.zeros((2 * ROWS, W, 4), np.float32)
    points[:n, :, :3] = turn((d["pt"][:, :W, :3] - d["c"][:, None]) * size[:, None, None] * CM)
    points[:n, 0, 3] = size * CM
    points[:n, 1:4, 3] = turn(d["ax"]) * 100
    points[:n, 4, 3] = 100
    points[:n, 5, 3] = 100 * np.clip((0.86 - d["open"]) / 0.28, 0, 1)
    points[:n, 6, 3] = 100 * ((np.arange(n) * 0.61803399 + 0.13) % 1)
    sp = d["sp"][:2 * W]
    points[64:66].reshape(-1, 4)[:len(sp)] = np.c_[turn((sp[:, :3] - [0, 9.9, 0]) * CM) + mid, np.full(len(sp), 100)]
    points[ROWS:] = points[:ROWS]
    return points, turn(d["c"] * size[:, None] - [0, 9.9, 0]) * CM + mid, d["lamp"].tolist(), float(d["t"])


def from_world(seconds, panes, seed=1):
    """The scene's own world after so many seconds, read back from the message it sends."""
    from aquarium.service import panes as pn
    from aquarium.service import protocol as pr
    from aquarium.service import shapes
    from aquarium.service.world.jellies import World
    w = World(None, seed, pn.as_views(panes))
    for _ in range(int(seconds * 60)):
        w.step()
    points, homes = np.zeros((2 * ROWS, W, 4), np.float32), {}
    for h, body in shapes.split(w.message(0, 0.0)):
        if h.type == pr.STATE:
            for _, first, rec in pr.unpack_state(h, body)[1]:
                for i, r in enumerate(rec):
                    homes[first + i] = r["p"].astype(float)
        elif h.type == shapes.SHAPE:
            for row, _, _, a in shapes.unpack_shapes(h, body):
                points[row, :a.shape[0]] = a
    points[ROWS:] = points[:ROWS]
    return points, np.array([homes[i] for i in range(len(homes))]), None, seconds


def look(change=()):
    k = dict(ex.LOOK)
    for c in change:
        name, v = c.split("=")
        k[name] = tuple(float(x) for x in v.split(","))
        assert len(k[name]) == 4 and name in VECTORS, c
    return f32(np.concatenate([k[n] for n in VECTORS]))


def view(eye, f, size, centre, tint=None, t=0.0, body=1.0):
    """body: MPC_Jellies.Body, which the service raises by day (service/glow.py, DAY)."""
    v = np.zeros(17, np.float32)
    v[16] = body
    v[:4] = *eye, 0.5 / f
    v[4:6] = np.array(size, np.int32).view(np.float32)
    v[6:10] = f, *centre, ex.SCENE["Focus"]
    v[10:14] = *(tint or ex.SCENE["Tint"])[:3], 0
    v[14:16] = ex.SCENE["Speck"], t
    return v


def place(lib, uv0, uv1, home, row, points, K, E, old=0):
    at, nrm, tell, mid, veil = (np.zeros((len(uv0), c), np.float32) for c in (3, 3, 4, 3, 2))
    lib.place(len(uv0), ptr(f32(uv0)), ptr(f32(uv1)), ptr(f32(home)), ctypes.c_float(row), ctypes.c_float(old), ptr(points), ptr(K), ptr(E), ptr(at), ptr(nrm), ptr(tell), ptr(mid), ptr(veil))
    assert np.isfinite(at).all() and np.isfinite(nrm).all() and np.isfinite(tell).all() and np.isfinite(mid).all() and np.isfinite(veil).all()
    place.lit = np.hstack([mid, veil])                   # the rest of what the vertex shader hands on (Lit: the way to the lamp, measured here; then the fourth of Lit and of Nrm: the bell's shade, and whether the bell lies before the point)
    return at, nrm, tell


# ---------------------------------------------------------------- the checks

def move(folder, a) -> bool:
    """The vertex text against the points themselves: the under sheet, the threads and the arms go through or by them, the skin stands off by the
    gel, the normals are those of the surface drawn, and the pass that asks where it was reads 80 rows down."""
    lib, ok = library(folder), True
    points, homes, _, _ = from_moment(a.moment, np.zeros(3))
    E = view((-150, 0, -6.5), 1745.0, (1920, 1080), (960, 540))
    E[3] = 1e-9                                                                          # no thread is widened to a pixel
    plain, full = look(["Fold=0,0,0,200", "Thread=.003,380,.8,.16", "Own=0,0,0,0"]), look()
    m, q = (g.ravel() for g in np.meshgrid(np.arange(32), np.arange(10), indexing="ij"))
    worst = dict.fromkeys(("points", "skin", "root", "tilt under", "tilt skin", "tilt arm", "tilt lip", "crown"), 0.0)
    up = 1.0
    for i in range(len(homes)):
        rad, h = points[i, 0, 3], homes[i]
        u, t = (q + 0.35) / 9.35, m / 32
        x, n, _ = place(lib, np.c_[u, t], np.tile([1, 0], (320, 1)), h, i, points, plain, E)
        worst["points"] = max(worst["points"], np.abs(x - h - points[i, :320, :3]).max() / rad)
        y, _, _ = place(lib, np.c_[u, t], np.tile([0, 0], (320, 1)), h, i, points, plain, E)
        gap, curve = np.linalg.norm(y - x, axis=1) / rad, 1 - u ** 4.5                                 # the gel: the look's thickness, times 0.85 to 1.15 by the animal, by one curve
        thick = float((gap * curve).sum() / (curve * curve).sum())
        worst["skin"] = max(worst["skin"], np.abs(gap - thick * curve).max(), abs(thick / ex.LOOK["Gel"][0] - 1) - 0.15)
        ax = points[i, 1:4, 3] / 100
        up = min(up, float((n[q == 0].mean(0) @ ax)))                                    # outward is up at the crown
        s, _, _ = place(lib, np.c_[np.zeros(32), np.full(32, .5)], np.c_[np.full(32, 2.01), np.arange(32) / 32], h, i, points, plain, E)
        r, _, _ = place(lib, np.c_[np.full(32, .988), np.arange(32) / 32], np.tile([1, 0], (32, 1)), h, i, points, plain, E)
        worst["root"] = max(worst["root"], np.abs(s - r).max() / rad)
        c, _, _ = place(lib, np.c_[np.zeros(32), np.arange(32) / 32], np.tile([1, 0], (32, 1)), h, i, points, plain, E)
        worst["crown"] = max(worst["crown"], np.abs(c - c[0]).max() / rad)
        r = np.random.default_rng(i)
        for name, part, lo, hi in (("tilt under", 1, .06, .99), ("tilt skin", 0, .06, .95), ("tilt arm", 3, .02, .98), ("tilt lip", 4, .22, .82)):
            uv = np.c_[r.uniform(lo, hi, 400), r.uniform(.05 if part == 4 else .01, .99, 400)]
            own = np.tile([3.2, i % 4 + (4 + 4 * (i % 2) if part == 4 else 0)] if part >= 3 else [part, 0], (400, 1))   # an arm of 200 steps: with all its frills; and one of its second lips
            d = 2e-3
            g = [place(lib, uv + o, own, h, i, points, full, E)[0].astype(float) for o in ((d, 0), (-d, 0), (0, d), (0, -d))]
            z = np.cross(g[2] - g[3], g[0] - g[1]) if part < 3 else np.cross(g[0] - g[1], g[2] - g[3])
            z /= np.linalg.norm(z, axis=1, keepdims=True) + 1e-9
            along = (z * place(lib, uv, own, h, i, points, full, E)[1]).sum(1)
            tilt = np.degrees(np.arccos(np.clip(np.abs(along) if part == 4 else along, -1, 1)))
            worst[name] = max(worst[name], float(np.percentile(tilt, 90)))
    print("worst of", len(homes), "animals, shares of the radius:", {k: round(float(v), 4) for k, v in worst.items() if "tilt" not in k},
          "| nine tenths of the normals within (degrees):", {k: round(v, 1) for k, v in worst.items() if "tilt" in k})
    ok &= up > 0.5 and max(worst["points"], worst["root"], worst["crown"]) < 2e-3 and worst["skin"] < 5e-3 and max(worst["tilt under"], worst["tilt skin"]) < 12 and max(worst["tilt arm"], worst["tilt lip"]) < 25
    before = points.copy()
    before[0], before[ROWS] = 0, points[0]
    uv, own = np.c_[np.linspace(0, 1, 9), np.linspace(0, 1, 9)], np.tile([1, 0], (9, 1))
    was = np.abs(place(lib, uv, own, homes[0], 0, before, full, E, 80)[0] - place(lib, uv, own, homes[0], 0, points, full, E)[0]).max()
    empty = np.ptp(place(lib, uv, own, homes[0], 0, before, full, E)[0], axis=0).max()       # an empty row draws nothing
    ok &= bool(was < 1e-3 and empty < 1e-3)
    print(f"move: {'ok' if ok else 'NOT ok'}; crowns up {up:.2f}, 80 rows down within {was:.5f} cm, an empty row {empty:.5f} cm across")
    return bool(ok)


def compile_all() -> bool:
    """Every node inside a function of the shape the engine makes for it, through dxc: those that place vertices as a vertex shader too, now and before.
    At the language level the engine compiles materials with (2018), where a loop's counter belongs to the whole block round the loop: at 2021 a
    second `q` after `for (int q ...)` passed here and failed in Unreal (1 Jan)."""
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
            f.write_text(f"{ENGINE if name == 'jellies_grade' else ''}{decl}{node}float4 main({ent}) : {sem}\n{{\n{local}  float3 r = {total};\n  return float4(r, 1);\n}}\n")
            o = folder / f"{name}.{st}.dxil"
            p = subprocess.run([str(dxc), "-T", f"{st}_6_6", "-E", "main", "-HV", "2018", "-Fo", win(folder) + f"\\{o.name}", win(f)], capture_output=True, text=True, errors="replace")
            said = (p.stdout + p.stderr).strip()
            good &= p.returncode == 0
            print(f"{name} {st}: {'compiles' if p.returncode == 0 else 'DOES NOT COMPILE'} ({o.stat().st_size if p.returncode == 0 else 0} bytes)" + (f"\n{said[:1500]}" if said else ""))
    return good


def picture(folder, a) -> bool:
    """What the shaders' own text draws, at twice the size and halved, through the grade, the engine's bloom (about) and an sRGB screen."""
    from PIL import Image
    from scipy.ndimage import gaussian_filter
    from aquarium.service import panes as pn
    size = tuple(int(x) for x in a.size.split("x"))
    ss = a.ss or (2 if size[0] <= 2600 else 1)           # a 4K picture has pixels enough. The engine draws each pixel once: --ss 1 to judge crawl and fine lines
    windows = pn.panes(scale=1.0, eye_back=1.5, eye_drop=0.065, strength=0.0)
    w = windows[a.screen]
    mid, eye = UE(w["mid"]), UE(w["eye"])
    if a.world is not None and os.environ.get("JELLIES_KEEP"):
        kept = Path(os.environ["JELLIES_KEEP"]) / f"world_{a.world:g}.npz"
        if not kept.exists():
            p_, h_, _, _ = from_world(a.world, windows)
            np.savez(kept, p=p_, h=h_)
        z = np.load(kept)
        points, homes, tint, t = z["p"], z["h"], None, a.world
    else:
        points, homes, tint, t = from_world(a.world, windows) if a.world is not None else from_moment(a.moment, mid)
    f = size[0] * (mid[0] - eye[0]) / (w["width"] * 100)
    centre = [size[0] / 2 + (eye[1] - mid[1]) / (w["width"] * 100) * size[0], size[1] / 2 - (eye[2] - mid[2]) / (w["height"] * 100) * size[1]]
    if a.page_eye:
        eye, f, centre = mid + [-9.9 * CM, 0, 0.1 * CM], 0.78 * size[0], [size[0] / 2, size[1] / 2]
    if a.near is not None:                               # the same eye, a longer lens
        h = homes[a.near] - eye
        centre = [size[0] / 2, size[1] / 2]
        g = a.share * size[1] / (2 * points[a.near, 0, 3]) * h[0]
        centre, f = [centre[0] - h[1] / h[0] * g, centre[1] + h[2] / h[0] * g], g
    if a.tint:
        tint = [float(x) for x in a.tint.split(",")]
    lib, K, big = library(folder), look(a.set), (size[0] * ss, size[1] * ss)
    E = view(eye, f * ss, big, [x * ss for x in centre], tint, t, a.body)
    E[3] *= ss                                           # what a pixel is, is judged at the picture's own size
    img, t0, back = np.zeros((big[1], big[0], 3), np.float32), time.time(), np.zeros(2, np.int64)
    far = np.full((big[1], big[0]), ex.SCENE["Wall"] - eye[0], np.float32)       # the nearest sheet's distance from the eye's plane (cm): behind everything the water's wall
    lib.water(ptr(E), ctypes.c_float(ex.SCENE["Wall"]), ptr(img))
    m = ex.read(ex.NAMES[a.level]) if not a.fresh else ex.animal(a.level)
    uv0, uv1, tri = f32(m["uv0"]), f32(m["uv1"]), np.ascontiguousarray(m["faces"], np.int32)
    painted = 0
    for i in range(len(homes)):
        at, nrm, tell = place(lib, uv0, uv1, homes[i], i, points, K, E)
        painted += lib.draw(0, len(tri), ptr(tri), ptr(f32(np.hstack([at, nrm, tell, uv0, uv1, place.lit]))), ptr(K), ptr(E), ptr(img), ptr(back), ptr(far))
    m = ex.specks()
    uv0, uv1, tri = f32(m["uv0"]), f32(m["uv1"]), np.ascontiguousarray(m["faces"], np.int32)
    at, tell = np.zeros((len(uv0), 3), np.float32), np.zeros((len(uv0), 2), np.float32)
    lib.specks(len(uv0), ptr(uv0), ptr(uv1), ptr(points), ptr(K), ptr(E), ptr(at), ptr(tell))
    lib.draw(1, len(tri), ptr(tri), ptr(f32(np.hstack([at, at * 0, tell, tell * 0, uv0, uv1, at * 0, tell * 0]))), ptr(K), ptr(E), ptr(img), ptr(back), ptr(far))
    print(f"{len(homes)} animals drawn in {time.time() - t0:.1f} s, each pixel of the picture {painted / big[0] / big[1]:.1f} times; brightest {img.max():.2f}, darkest {img.min():.4f}, "
          f"over 0.05: {100 * (img.max(2) > .05).mean():.1f} %, over 0.25: {100 * (img.max(2) > .25).mean():.1f} %; side and normal disagree on {100 * back[1] / max(back[0], 1):.2f} % of the bells")
    if ss == 2:
        img, far = img.reshape(size[1], 2, size[0], 2, 3).mean((1, 3)), far.reshape(size[1], 2, size[0], 2).min((1, 3))
    sums, far = f32(img), f32(far)
    if a.sums:                                           # what the sheets add up to, before the grade: lit, depth, warm; and the nearest sheet's distance
        np.save(a.sums, sums)
        np.save(a.sums[:-4] + "_far.npy", far)
    img = np.zeros_like(sums)
    high = f * w["height"] * 100 / (mid[0] - eye[0])     # the lines of the whole view at this lens: the picture's own, but for --near
    lib.grade(size[0], size[1], ctypes.c_float(ex.SCENE["Grain"]), ptr(K), ptr(E), ptr(sums), ptr(far), ctypes.c_float(high), ctypes.c_float(0.5 / f), ctypes.c_float(ex.SCENE["Wall"]), ptr(img))
    b, r = ex.SCENE["Bloom"], ex.SCENE["Halo"] * 0.005 * high * size[0] / size[1] / 2.6     # the engine's one bloom size, about: a Gaussian that ends at half the diameter
    if b > 0:
        img = img + b * gaussian_filter(img, (r, r, 0))
    v = np.where(img <= .0031308, img * 12.92, 1.055 * np.maximum(img, 1e-9) ** (1 / 2.4) - .055)
    Image.fromarray((np.clip(v, 0, 1) * 255 + .5).astype(np.uint8)).save(a.out)
    print("picture:", a.out)
    return back[1] < 0.03 * max(back[0], 1)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", nargs="*")
    ap.add_argument("--out", default="jellies.png")
    ap.add_argument("--size", default="1920x1080")
    ap.add_argument("--moment", default=str(KEPT / "moment-a.npz"))
    ap.add_argument("--world", type=float, metavar="SECONDS")
    ap.add_argument("--screen", default="south-screen")
    ap.add_argument("--page-eye", action="store_true")
    ap.add_argument("--near", type=int, metavar="ANIMAL")
    ap.add_argument("--share", type=float, default=0.6, help="--near: how much of the picture's height the open bell takes")
    ap.add_argument("--level", type=int, default=0, help="which of the mesh's levels of detail")
    ap.add_argument("--fresh", action="store_true", help="the mesh as jellies_export would make it now, not the file")
    ap.add_argument("--tint")
    ap.add_argument("--body", type=float, default=1.0, help="MPC_Jellies.Body: 2.2 is the service's day")
    ap.add_argument("--ss", type=int, default=0, help="drawn this many times larger each way and averaged (default 2, or 1 for a 4K picture)")
    ap.add_argument("--sums", default="", metavar="FILE.npy", help="picture: keep what the sheets add up to before the grade (lit, depth, warm)")
    ap.add_argument("--set", action="append", default=[], metavar="VECTOR=a,b,c,d", help="another value for one of LOOK's vectors")
    a = ap.parse_args()
    what, good = a.what or ["move", "compile"], True
    d = Path(tempfile.gettempdir()) / "sm-jellies-check"
    d.mkdir(exist_ok=True)
    if "move" in what:
        good &= move(d, a)
    if "compile" in what:
        good &= compile_all()
    if "picture" in what:
        good &= picture(d, a)
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
